from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, Protocol, runtime_checkable

from procure_stat.domain.models import Procurement
from procure_stat.services.read_models import ProcurementRecord


class Source(Protocol):
    """Будь-що, що віддає сирі записи для конвеєра."""

    name: str

    def read(self) -> Iterator[dict[str, Any]]: ...


@runtime_checkable
class ProcurementSink(Protocol):
    """Мінімальний інтерфейс приймача: лише запис пакету записів."""

    def add_many(self, records: Iterable[Procurement]) -> int: ...


@runtime_checkable
class ProcurementRepository(ProcurementSink, Protocol):
    """Повне сховище: запис плюс операції читання, пошуку й агрегації для API."""

    def add(self, item: Procurement) -> None: ...

    def add_one(self, item: Procurement) -> ProcurementRecord: ...

    def count(self) -> int:
        """Повертає загальну кількість записів."""
        ...

    def get(self, record_id: str) -> ProcurementRecord | None: ...

    def search(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[ProcurementRecord]: ...

    def count_matching(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
    ) -> int: ...

    def by_company(self, company: str) -> list[Procurement]:
        """Повертає закупівлі за конкретною компанією-замовником."""
        ...

    def top_companies(self, limit: int = 5) -> list[tuple[str, int]]:
        """Повертає топ компаній за кількістю закупівель."""
        ...

    def average_amount(self) -> float:
        """Повертає середню суму закупівлі."""
        ...
