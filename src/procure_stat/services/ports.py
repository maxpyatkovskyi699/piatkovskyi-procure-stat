from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, Protocol, runtime_checkable

from procure_stat.domain.models import Procurement
from procure_stat.services.read_models import ProcurementRecord


class Source(Protocol):
    """Будь-що, що віддає сирі записи для конвеєра."""

    name: str

    def read(self) -> Iterator[dict[str, Any]]:
        """Повертає ітератор сирих словників записів із джерела."""
        ...


@runtime_checkable
class ProcurementSink(Protocol):
    """Мінімальний інтерфейс приймача: лише запис пакету записів."""

    def add_many(self, records: Iterable[Procurement]) -> int:
        """Зберігає пакет доменних записів і повертає кількість доданих елементів."""
        ...


@runtime_checkable
class ProcurementRepository(ProcurementSink, Protocol):
    """Повне сховище: запис плюс операції читання, пошуку й агрегації для API."""

    def add(self, item: Procurement) -> None:
        """Зберігає один доменний запис закупівлі."""
        ...

    def add_one(self, item: Procurement) -> ProcurementRecord:
        """Зберігає один доменний запис і повертає його збережене представлення."""
        ...

    def count(self) -> int:
        """Повертає загальну кількість записів."""
        ...

    def get(self, record_id: str) -> ProcurementRecord | None:
        """Повертає запис за ідентифікатором або `None`, якщо його не знайдено."""
        ...

    def search(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[ProcurementRecord]:
        """Шукає записи за заданими фільтрами з урахуванням ліміту та зміщення."""
        ...

    def count_matching(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
    ) -> int:
        """Повертає кількість записів, що задовольняють умови фільтрації."""
        ...

    def by_company(self, company: str) -> list[Procurement]:
        """Повертає закупівлі за конкретною компанією-замовником."""
        ...

    def top_companies(self, limit: int = 5) -> list[tuple[str, int]]:
        """Повертає топ компаній за кількістю закупівель."""
        ...

    def average_amount(self) -> float:
        """Повертає середню суму закупівлі."""
        ...
