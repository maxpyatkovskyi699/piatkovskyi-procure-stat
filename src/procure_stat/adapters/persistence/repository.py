from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any, Literal, cast

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import ProcurementRow
from procure_stat.domain.models import Procurement
from procure_stat.domain.read_models import ProcurementRecord


def _to_row(procurement: Procurement) -> dict[str, Any]:
    """Converts a procurement object into a database dictionary using a deterministic ID generator."""
    if procurement and procurement.id:
        row_id = str(procurement.id)
    else:
        # Construct a stable, unique key string from the object's available fields for uuid5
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
        "amount": (float(procurement.amount) if procurement.amount is not None else None),
        "category": procurement.category,
    }


def _to_record(row: ProcurementRow) -> ProcurementRecord:
    """Converts a repository ORM row into a read model with an identifier."""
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
    max_amount: float | None = None,
) -> list[ColumnElement[bool]]:
    """Builds shared filter conditions for procurement retrieval and counting."""
    conditions: list[ColumnElement[bool]] = []

    if company is not None:
        conditions.append(ProcurementRow.company == company)

    if category is not None:
        conditions.append(ProcurementRow.category == category)

    if min_amount is not None:
        conditions.append(ProcurementRow.amount >= min_amount)

    if max_amount is not None:
        conditions.append(ProcurementRow.amount <= max_amount)

    return conditions


class SqlProcurementRepository:
    """SQLAlchemy procurement repository for reading, searching, aggregation, and writing to SQLite."""

    def __init__(self, session: Session, batch_size: int = 1000) -> None:
        """Initializes the repository with a SQLAlchemy session and batch size for bulk writes."""
        self._session = session
        self._batch_size = batch_size

    def _flush(self, batch: list[dict[str, Any]]) -> int:
        """Idempotently merges a batch of row dictionaries into the current session."""
        for row_data in batch:
            stmt = ProcurementRow(**row_data)
            self._session.merge(stmt)

        return len(batch)

    def add(self, item: Procurement) -> None:
        """Adds a single record to the database (idempotently using merge)."""
        model = ProcurementRow.from_domain(item)
        self._session.merge(model)

    def add_one(self, item: Procurement) -> ProcurementRecord:
        """Idempotently adds a single record and returns the persisted read model."""
        row_data = _to_row(item)
        row = ProcurementRow(**row_data)
        merged = self._session.merge(row)
        self._session.flush()

        return _to_record(merged)

    def get(self, record_id: str) -> ProcurementRecord | None:
        """Returns a record by ID, or None if the record is not found."""
        row = self._session.get(ProcurementRow, record_id)

        if row is None:
            return None

        return _to_record(row)

    def search(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
        sort_by: Literal["id", "amount"] = "id",
        sort_order: Literal["asc", "desc"] = "asc",
        limit: int = 20,
        offset: int = 0,
    ) -> list[ProcurementRecord]:
        """Returns a filtered, sorted, and paginated page of records."""
        if limit < 1:
            raise ValueError("limit has to be >= 1")

        if offset < 0:
            raise ValueError("offset has to be >= 0")

        if sort_by not in {"id", "amount"}:
            raise ValueError("sort_by must be 'id' or 'amount'")

        if sort_order not in {"asc", "desc"}:
            raise ValueError("sort_order must be 'asc' or 'desc'")

        if min_amount is not None and max_amount is not None and min_amount > max_amount:
            raise ValueError("min_amount cannot exceed max_amount")

        statement = select(ProcurementRow)

        for condition in _filters(
            company=company,
            category=category,
            min_amount=min_amount,
            max_amount=max_amount,
        ):
            statement = statement.where(condition)

        column = ProcurementRow.amount if sort_by == "amount" else ProcurementRow.id

        ordering = column.asc() if sort_order == "asc" else column.desc()

        if sort_by == "amount":
            statement = statement.order_by(
                ordering.nulls_last(),
                ProcurementRow.id.asc(),
            )
        else:
            statement = statement.order_by(ordering)

        rows = self._session.scalars(statement.limit(limit).offset(offset)).all()

        return [_to_record(row) for row in rows]

    def count_matching(
        self,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
    ) -> int:
        """Counts records using the same filtering conditions."""
        if min_amount is not None and max_amount is not None and min_amount > max_amount:
            raise ValueError("min_amount cannot exceed max_amount")

        statement = select(func.count(ProcurementRow.id))

        for condition in _filters(
            company=company,
            category=category,
            min_amount=min_amount,
            max_amount=max_amount,
        ):
            statement = statement.where(condition)

        result: Any = self._session.execute(statement).scalar_one()

        return int(result) if result is not None else 0

    def by_company(self, company: str) -> list[Procurement]:
        """Returns procurements for a specific contracting company."""
        rows = (
            self._session.execute(select(ProcurementRow).where(ProcurementRow.company == company))
            .scalars()
            .all()
        )

        return [row.to_domain() for row in rows]

    def add_many(self, records: Iterable[Procurement]) -> int:
        """Writes records in batches; repeated execution does not create duplicates (using merge)."""
        written = 0
        batch: list[dict[str, Any]] = []

        for procurement in records:
            batch.append(_to_row(procurement))

            if len(batch) >= self._batch_size:
                written += self._flush(batch)
                batch = []

        if batch:
            written += self._flush(batch)

        return written

    def add_many_fast(self, records: Iterable[Procurement]) -> int:
        """Fast bulk batch insertion without individual SELECT queries (approximately 20 times faster)."""
        written = 0
        batch: list[dict[str, Any]] = []

        for procurement in records:
            batch.append(_to_row(procurement))

            if len(batch) >= self._batch_size:
                written += self._flush_fast(batch)
                batch = []

        if batch:
            written += self._flush_fast(batch)

        return written

    def _flush_fast(self, batch: list[dict[str, Any]]) -> int:
        """Bulk-inserts a batch of rows, ignoring ID conflicts."""
        if not batch:
            return 0

        dialect_name = self._session.get_bind().dialect.name

        if dialect_name == "sqlite":
            stmt: Any = sqlite_insert(ProcurementRow).values(batch)
        elif dialect_name == "postgresql":
            stmt = postgresql_insert(ProcurementRow).values(batch)
        else:
            return self._flush(batch)

        stmt = stmt.on_conflict_do_nothing(
            index_elements=[ProcurementRow.id],
        )

        result = cast(CursorResult[Any], self._session.execute(stmt))
        rowcount = result.rowcount

        return len(batch) if rowcount is None or rowcount < 0 else rowcount

    def count(self) -> int:
        """Returns the total number of records in the procurements table."""
        result: Any = self._session.execute(select(func.count(ProcurementRow.id))).scalar_one()

        return int(result) if result is not None else 0

    def total_amount(self) -> float:
        """Returns the sum of all non-null procurement amounts."""
        result: Any = self._session.execute(
            select(func.coalesce(func.sum(ProcurementRow.amount), 0.0))
        ).scalar_one()

        return float(result)

    def count_companies(self) -> int:
        """Returns the number of unique companies."""
        result: Any = self._session.execute(
            select(func.count(func.distinct(ProcurementRow.company)))
        ).scalar_one()

        return int(result)

    def count_categories(self) -> int:
        """Returns the number of unique non-null categories."""
        result: Any = self._session.execute(
            select(func.count(func.distinct(ProcurementRow.category)))
        ).scalar_one()

        return int(result)

    def by_category(self, category: str) -> list[Procurement]:
        """Returns procurements for the specified category."""
        rows = (
            self._session.execute(select(ProcurementRow).where(ProcurementRow.category == category))
            .scalars()
            .all()
        )

        return [row.to_domain() for row in rows]

    def top_categories(self, limit: int = 10) -> list[tuple[str, int]]:
        """Returns the top categories ranked by the number of procurements."""
        rows = list(
            self._session.execute(
                select(
                    ProcurementRow.category,
                    func.count().label("n"),
                )
                .where(ProcurementRow.category.is_not(None))
                .group_by(ProcurementRow.category)
                .order_by(
                    func.count().desc(),
                    ProcurementRow.category.asc(),
                )
                .limit(limit)
            ).all()
        )

        return [
            (str(category), int(n))
            for category, n in rows
            if category is not None and n is not None
        ]

    def top_companies(self, limit: int = 10) -> list[tuple[str, int]]:
        """Returns the top companies ranked by the number of procurements."""
        rows = list(
            self._session.execute(
                select(
                    ProcurementRow.company,
                    func.count().label("n"),
                )
                .where(ProcurementRow.company.is_not(None))
                .group_by(ProcurementRow.company)
                .order_by(
                    func.count().desc(),
                    ProcurementRow.company.asc(),
                )
                .limit(limit)
            ).all()
        )

        return [
            (str(company), int(n)) for company, n in rows if company is not None and n is not None
        ]

    def average_amount(self) -> float:
        """Returns the average procurement amount, or `0.0` if no amounts are available."""
        result: Any = self._session.execute(select(func.avg(ProcurementRow.amount))).scalar_one()

        return float(result) if result is not None else 0.0
