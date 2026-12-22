import logging
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from itertools import islice
from typing import Any, TypeVar, cast

from pydantic import ValidationError

from ..domain.models import Procurement
from ..domain.ports import ProcurementRepository, Source
from .schemas import ProcurementIn

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass(slots=True)
class PipelineStats:
    """Counters for processing, deduplication, and financial statistics of a pipeline run."""

    read: int = 0
    invalid: int = 0
    duplicates: int = 0
    kept: int = 0
    written: int = 0
    by_source: Counter[str] = field(default_factory=Counter)
    by_category: Counter[str] = field(default_factory=Counter)

    # Financial statistics of procurement amounts
    amount_sum: int | float = 0
    amount_min: int | float | None = None
    amount_max: int | float | None = None
    amount_avg: float = 0.0
    amount_count: int = 0

    @property
    def valid(self) -> int:
        """Returns the number of records read, excluding invalid records."""
        return self.read - self.invalid


class Pipeline:
    """Streaming pipeline for reading, validating, deduplicating, and processing procurements."""

    def __init__(self, sources: list[Source]) -> None:
        """Initializes the pipeline with a list of data sources."""
        self._sources = sources

    def run(self) -> PipelineStats:
        """Main pipeline execution flow for all sources using streaming processing."""
        stats = PipelineStats()
        logger.info("start processing %d source(s)", len(self._sources))

        self.collect(self.stream(stats), stats)

        if stats.amount_count > 0:
            stats.amount_avg = stats.amount_sum / stats.amount_count

        logger.info(
            "done: kept %d, invalid %d, duplicates %d", stats.kept, stats.invalid, stats.duplicates
        )
        if stats.invalid:
            logger.warning("skipped %d invalid rows", stats.invalid)
        return stats

    def run_into(self, repository: ProcurementRepository) -> PipelineStats:
        """Streams procurements directly into storage through the repository and collects statistics."""
        stats = PipelineStats()
        logger.info("start pipeline run_into storage")

        # Obtaining a raw stream (source, object)
        raw_stream = self.stream(stats)

        # A chain that simultaneously collects statistics (via a wrapper) and passes the objects themselves on to the repository.
        def instrumented_stream() -> Iterator[Procurement]:
            for source_name, procurement in raw_stream:
                stats.kept += 1
                stats.by_source[source_name] += 1
                self._process_one(procurement, stats)
                yield procurement

        fast_method = getattr(repository, "add_many_fast", None)

        # Pass the processed stream to the repository (a fast method can be chosen here, if available)
        if callable(fast_method):
            fast_method = cast(Callable[[Iterable[Procurement]], int], fast_method)
            stats.written = fast_method(instrumented_stream())
        else:
            stats.written = repository.add_many(instrumented_stream())

        if stats.amount_count > 0:
            stats.amount_avg = stats.amount_sum / stats.amount_count

        logger.info(
            "done run_into: kept %d, invalid %d, duplicates %d",
            stats.kept,
            stats.invalid,
            stats.duplicates,
        )
        return stats

    def stream(self, stats: PipelineStats) -> Iterator[tuple[str, Procurement]]:
        """Streams and validates data from all sources together with the source name."""
        seen: set[str] = set()
        for source in self._sources:
            source_name = getattr(source, "name", source.__class__.__name__)
            parsed_items = self._parse_all(source.read(), stats)
            for procurement in self._deduplicate(parsed_items, stats, seen):
                yield source_name, procurement

    def collect(self, items: Iterable[tuple[str, Procurement]], stats: PipelineStats) -> None:
        """Collects statistics and processes each item."""
        for source_name, procurement in items:
            stats.kept += 1
            stats.by_source[source_name] += 1
            self._process_one(procurement, stats)

    @staticmethod
    def _parse_all(
        rows: Iterable[dict[str, Any]],
        stats: PipelineStats,
    ) -> Iterator[Procurement]:
        """Parses raw dictionaries into Procurement domain objects."""
        for row in rows:
            stats.read += 1
            try:
                yield ProcurementIn.model_validate(row).to_domain()
            except ValidationError as exc:
                stats.invalid += 1
                logger.debug("skip row: %s errors", exc.error_count())
                continue

    @staticmethod
    def _deduplicate(
        items: Iterable[Procurement],
        stats: PipelineStats,
        seen: set[str],
    ) -> Iterator[Procurement]:
        """Removes duplicate procurements and records them in the statistics."""
        for procurement in items:
            if procurement.key in seen:
                stats.duplicates += 1
                continue
            seen.add(procurement.key)
            yield procurement

    @staticmethod
    def _process_one(procurement: Procurement, stats: PipelineStats) -> None:
        """Updates category and financial statistics for a single procurement."""
        if procurement.category:
            stats.by_category[procurement.category] += 1

        if procurement.amount is not None:
            stats.amount_min = (
                procurement.amount
                if stats.amount_min is None
                else min(stats.amount_min, procurement.amount)
            )
            stats.amount_max = (
                procurement.amount
                if stats.amount_max is None
                else max(stats.amount_max, procurement.amount)
            )
            stats.amount_sum += procurement.amount
            stats.amount_count += 1


def batched(iterable: Iterable[T], n: int) -> Iterator[tuple[T, ...]]:  # noqa: UP047
    """Splits an iterator into batches of a fixed size."""
    if n < 1:
        raise ValueError("n must be at least one")
    it = iter(iterable)
    while batch := tuple(islice(it, n)):
        yield batch
