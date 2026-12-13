from collections.abc import Iterator
from typing import Any

from procure_stat.services.pipeline import Pipeline, PipelineStats

ROW = {
    "title": "Office renovation",
    "company": "Ukrzaliznytsia",
    "amount": "496530",
    "category": "Construction",
}


class FakeSource:
    def __init__(self, rows: list[dict[str, Any]], name: str = "mock") -> None:
        self.name = name
        self._rows = rows

    def read(self) -> Iterator[dict[str, Any]]:
        yield from self._rows


def test_multiple_sources_aggregation() -> None:
    """Checks that records from multiple sources are correctly aggregated and distributed."""
    row1 = dict(ROW, title="Procurement 1")
    row2 = dict(ROW, title="Procurement 2")

    source1 = FakeSource([row1], "jsonl")
    source2 = FakeSource([row2], "csv")

    pipeline = Pipeline([source1, source2])
    stats: PipelineStats = pipeline.run()

    assert stats.read == 2
    assert stats.kept == 2
    assert stats.by_source["jsonl"] == 1
    assert stats.by_source["csv"] == 1


def test_financial_metrics_calculation() -> None:
    """Checks the calculation of minimum, maximum, and total procurement amounts."""
    row_cheap = dict(ROW, title="Procurement A", amount="100")
    row_expensive = dict(ROW, title="Procurement B", amount="300")

    source = FakeSource([row_cheap, row_expensive])
    stats: PipelineStats = Pipeline([source]).run()

    assert stats.amount_min == 100
    assert stats.amount_max == 300
    assert stats.amount_sum == 400
    assert stats.amount_avg == 200.0


def test_categories_counter() -> None:
    """Checks that the number of procurements is correctly counted by category."""
    row_it1 = dict(ROW, title="IT Services 1", category="IT")
    row_build = dict(ROW, title="Construction 1", category="Construction")
    row_it2 = dict(ROW, title="IT Services 2", category="IT")

    source = FakeSource([row_it1, row_build, row_it2])
    stats: PipelineStats = Pipeline([source]).run()

    assert stats.by_category["IT"] == 2
    assert stats.by_category["Construction"] == 1
