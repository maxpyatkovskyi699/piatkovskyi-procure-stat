from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import ProcurementRow
from procure_stat.domain.models import Procurement
from procure_stat.domain.read_models import ProcurementRecord


def _to_row(procurement: Procurement) -> dict[str, Any]:
    """Конвертує об'єкт закупівлі у словник для бази даних із детермінованим генератором ID."""
    if procurement and procurement.id:
        row_id = str(procurement.id)
    else:
        # Формуємо стабільний унікальний рядок-ключ із наявних полів об'єкта для uuid5
        unique_string = (
            f"{getattr(procurement, 'title', '')}_"
            f"{getattr(procurement, 'company', '')}_"
            f"{getattr(procurement, 'amount', '')}_"
            f"{getattr(procurement, 'category', '')}"
        )
        row_id = str(uuid.uuid5(uuid.NAMESPACE_URL, unique_string))
    return {
        "id": row_id,
        "title": procurement.title,
        "company": procurement.company,
        "amount": float(procurement.amount) if procurement.amount is not None else None,
        "category": procurement.category,
    }


def _to_record(row: ProcurementRow) -> ProcurementRecord:
    """Конвертує ORM-рядок сховища у модель читання з ідентифікатором."""
    return ProcurementRecord(
        id=str(row.id),
        title=row.title,
        company=row.company,
        amount=row.amount,
        category=row.category,
    )


def _filters(
    company: str | None = None,
    category: str | None = None,
    min_amount: float | None = None,
) -> list[ColumnElement[bool]]:
    """Умови відбору, спільні для вибірки та підрахунку."""
    conditions: list[ColumnElement[bool]] = []
    if company is not None:
        conditions.append(ProcurementRow.company == company)
    if category is not None:
        conditions.append(ProcurementRow.category == category)
    if min_amount is not None:
        conditions.append(ProcurementRow.amount >= min_amount)
    return conditions


class SqlProcurementRepository:
    """Репозиторій закупівель на SQLAlchemy для читання, пошуку, агрегації та запису в SQLite."""

    def __init__(self, session: Session, batch_size: int = 1000) -> None:
        """Ініціалізує репозиторій сесією SQLAlchemy та розміром пачки для масового запису."""
        self._session = session
        self._batch_size = batch_size

    def _flush(self, batch: list[dict[str, Any]]) -> int:
        """Ідемпотентно переносить пачку словників рядків у поточну сесію через merge."""
        for row_data in batch:
            stmt = ProcurementRow(**row_data)
            self._session.merge(stmt)
        return len(batch)

    def add(self, item: Procurement) -> None:
        """Додати один запис до бази даних (ідемпотентно через merge)."""
        model = ProcurementRow.from_domain(item)
        self._session.merge(model)

    def add_one(self, item: Procurement) -> ProcurementRecord:
        """Додає один запис ідемпотентно та повертає збережену модель читання."""
        row_data = _to_row(item)
        row = ProcurementRow(**row_data)
        merged = self._session.merge(row)
        self._session.flush()
        return _to_record(merged)

    def get(self, record_id: str) -> ProcurementRecord | None:
        """Повертає запис за ідентифікатором або None, якщо запис не знайдено."""
        row = self._session.get(ProcurementRow, record_id)
        if row is None:
            return None
        return _to_record(row)

    def search(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[ProcurementRecord]:
        """Повертає відфільтровану й детерміновано відсортовану сторінку записів."""
        if limit < 1:
            raise ValueError("limit має бути >= 1")
        if offset < 0:
            raise ValueError("offset має бути >= 0")

        statement = select(ProcurementRow)
        for condition in _filters(
            company=company,
            category=category,
            min_amount=min_amount,
        ):
            statement = statement.where(condition)

        rows = self._session.scalars(
            statement.order_by(ProcurementRow.id).limit(limit).offset(offset)
        ).all()
        return [_to_record(row) for row in rows]

    def count_matching(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
    ) -> int:
        """Підраховує кількість записів за тими самими умовами фільтрації."""
        statement = select(func.count(ProcurementRow.id))
        for condition in _filters(
            company=company,
            category=category,
            min_amount=min_amount,
        ):
            statement = statement.where(condition)

        result: Any = self._session.execute(statement).scalar_one()
        return int(result) if result is not None else 0

    def by_company(self, company: str) -> list[Procurement]:
        """Повертає закупівлі за конкретною компанією-замовником."""
        rows = (
            self._session.execute(select(ProcurementRow).where(ProcurementRow.company == company))
            .scalars()
            .all()
        )
        return [row.to_domain() for row in rows]

    def add_many(self, procurements: Iterable[Procurement]) -> int:
        """Записує пачками; повторний запуск не створює дублікатів (через merge)."""
        written = 0
        batch: list[dict[str, Any]] = []
        for procurement in procurements:
            batch.append(_to_row(procurement))
            if len(batch) >= self._batch_size:
                written += self._flush(batch)
                batch = []
        if batch:
            written += self._flush(batch)
        return written

    def add_many_fast(self, procurements: Iterable[Procurement]) -> int:
        """Швидкий масовий запис пачками без індивідуальних SELECT (швидше у ~20 разів)."""
        written = 0
        batch: list[dict[str, Any]] = []

        for procurement in procurements:
            batch.append(_to_row(procurement))
            if len(batch) >= self._batch_size:
                written += self._flush_fast(batch)
                batch = []
        if batch:
            written += self._flush_fast(batch)
        return written

    def _flush_fast(self, batch: list[dict[str, Any]]) -> int:
        """Масово вставляє пачку рядків у SQLite, ігноруючи конфлікти за `id`."""
        if not batch:
            return 0
        # Використовуємо SQLite upsert (ідемпотентність через конфлікт по id)
        stmt = sqlite_insert(ProcurementRow).values(batch)
        stmt = stmt.on_conflict_do_nothing(index_elements=["id"])

        result = self._session.execute(stmt)
        return getattr(result, "rowcount", len(batch))

    def count(self) -> int:
        """Повертає загальну кількість записів у таблиці закупівель."""
        result: Any = self._session.execute(select(func.count(ProcurementRow.id))).scalar_one()
        return int(result) if result is not None else 0

    def by_category(self, category: str) -> list[Procurement]:
        """Повертає закупівлі за заданою категорією."""
        rows = (
            self._session.execute(select(ProcurementRow).where(ProcurementRow.category == category))
            .scalars()
            .all()
        )
        return [row.to_domain() for row in rows]

    def top_companies(self, limit: int = 5) -> list[tuple[str, int]]:
        """Повертає топ компаній за кількістю закупівель."""
        rows = list(
            self._session.execute(
                select(ProcurementRow.company, func.count().label("n"))
                .group_by(ProcurementRow.company)
                .order_by(func.count().desc())
                .limit(limit)
            ).all()
        )
        return [
            (str(company), int(n)) for company, n in rows if company is not None and n is not None
        ]

    def average_amount(self) -> float:
        """Повертає середню суму закупівлі або `0.0`, якщо сум немає."""
        result: Any = self._session.execute(select(func.avg(ProcurementRow.amount))).scalar_one()
        return float(result) if result is not None else 0.0
