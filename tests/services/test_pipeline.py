from collections.abc import Iterator
from itertools import islice
from typing import Any

from procure_stat.services.pipeline import Pipeline, PipelineStats
from tests.conftest import FakeSource

ROW = {
    "title": "Office renovation",
    "company": "Ukrzaliznytsia",
    "amount": "496530",
    "category": "Construction",
}


def test_invalid_row_is_skipped_not_raised() -> None:
    """Checks that an invalid row (with a missing required field) is skipped without raising an error."""
    invalid_row = {
        "title": "",
        "company": "Ukrzaliznytsia",
        "amount": "1000",
        "category": "Construction",
    }
    stats = Pipeline([FakeSource([ROW, invalid_row])]).run()
    assert stats.invalid == 1 and stats.kept == 1


def test_duplicates_across_sources() -> None:
    """Checks that duplicates from multiple sources are counted correctly."""
    stats = Pipeline([FakeSource([ROW], "a"), FakeSource([ROW], "b")]).run()
    assert stats.duplicates == 1
    assert stats.by_source == {"a": 1}


def test_invalid_amount_is_handled() -> None:
    """Checks that a non-numeric amount does not cause a record to be rejected."""
    row = dict(ROW, amount="invalid_amount")
    stats = Pipeline([FakeSource([row])]).run()
    assert stats.kept == 1 and stats.invalid == 0


def test_pipeline_stream_is_lazy(row: dict[str, Any]) -> None:
    """Checks that the streaming pipeline is lazy and does not read unnecessary records."""
    consumed = 0

    class InfiniteSource:
        name = "infinite"

        def read(self) -> Iterator[dict[str, Any]]:
            nonlocal consumed
            while consumed < 10:
                consumed += 1
                unique_row = dict(row, id=str(consumed))
                yield unique_row

    pipeline = Pipeline([InfiniteSource()])
    stats = PipelineStats()

    taken = list(islice(pipeline.stream(stats), 2))

    assert len(taken) == 2
    assert consumed == 2
