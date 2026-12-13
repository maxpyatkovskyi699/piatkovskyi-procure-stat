import logging
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import islice
from typing import Any, TypeVar

from pydantic import ValidationError

from ..domain.models import Procurement
from ..domain.ports import ProcurementRepository, Source
from .schemas import ProcurementIn

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass(slots=True)
class PipelineStats:
    """Лічильники обробки, дедуплікації та фінансової статистики проходу конвеєра."""

    read: int = 0
    invalid: int = 0
    duplicates: int = 0
    kept: int = 0
    written: int = 0
    by_source: Counter[str] = field(default_factory=Counter)
    by_category: Counter[str] = field(default_factory=Counter)

    # Фінансова статистика сум закупівель
    amount_sum: int | float = 0
    amount_min: int | float | None = None
    amount_max: int | float | None = None
    amount_avg: float = 0.0
    amount_count: int = 0

    @property
    def valid(self) -> int:
        """Повертає кількість прочитаних записів без урахування невалідних."""
        return self.read - self.invalid


class Pipeline:
    """Потоковий конвеєр читання, валідації, дедуплікації та обробки закупівель."""

    def __init__(self, sources: list[Source]) -> None:
        """Ініціалізує конвеєр переліком джерел даних."""
        self._sources = sources

    def run(self) -> PipelineStats:
        """Головний сценарій запуску конвеєра для всіх джерел з потоковою обробкою."""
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
        """Веде потік вакансій/закупівель одразу у сховище через репозиторій та збирає статистику."""
        stats = PipelineStats()
        logger.info("start pipeline run_into storage")

        # Отримуємо сирий потік (джерело, об'єкт)
        raw_stream = self.stream(stats)

        # Ланцюжок, який одночасно збирає статистику (через обгортку) і віддає далі самі об'єкти для репозиторію
        def instrumented_stream() -> Iterator[Procurement]:
            for source_name, procurement in raw_stream:
                stats.kept += 1
                stats.by_source[source_name] += 1
                self._process_one(procurement, stats)
                yield procurement

        # Передаємо оброблений потік у репозиторій (тут можна обрати швидкий метод, якщо він є)
        if hasattr(repository, "add_many_fast"):
            stats.written = repository.add_many_fast(instrumented_stream())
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
        """Стрімить та валідує дані з усіх джерел разом із назвою джерела."""
        seen: set[str] = set()
        for source in self._sources:
            source_name = getattr(source, "name", source.__class__.__name__)
            parsed_items = self._parse_all(source.read(), stats)
            for procurement in self._deduplicate(parsed_items, stats, seen):
                yield source_name, procurement

    def collect(self, items: Iterable[tuple[str, Procurement]], stats: PipelineStats) -> None:
        """Збирає статистику та обробляє кожен елемент."""
        for source_name, procurement in items:
            stats.kept += 1
            stats.by_source[source_name] += 1
            self._process_one(procurement, stats)

    @staticmethod
    def _parse_all(
        rows: Iterable[dict[str, Any]],
        stats: PipelineStats,
    ) -> Iterator[Procurement]:
        """Парсить сирі словники у доменні об'єкти Procurement."""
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
        """Видаляє дублікати закупівель та фіксує їх у статистиці."""
        for procurement in items:
            if procurement.key in seen:
                stats.duplicates += 1
                continue
            seen.add(procurement.key)
            yield procurement

    @staticmethod
    def _process_one(procurement: Procurement, stats: PipelineStats) -> None:
        """Оновлює статистику за категоріями та фінансовими показниками для однієї закупівлі."""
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
    """Розбиває ітератор на батчі фіксованого розміру."""
    if n < 1:
        raise ValueError("n must be at least one")
    it = iter(iterable)
    while batch := tuple(islice(it, n)):
        yield batch
