from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any, Literal, cast

from sqlalchemy import ColumnElement, and_, case, func, select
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


def _normalize_query(value: str | None) -> str | None:
    """Normalizes a search query by removing redundant whitespace."""
    if value is None:
        return None

    normalized = " ".join(value.split())

    return normalized or None


def _search_condition(
    column: Any,
    query: str | None,
) -> ColumnElement[bool] | None:
    """Builds a case-insensitive partial-match condition for every query token."""
    normalized = _normalize_query(query)

    if normalized is None:
        return None

    tokens = normalized.split()

    conditions: list[ColumnElement[bool]] = []

    for token in tokens:
        escaped_token = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

        conditions.append(column.ilike(f"%{escaped_token}%", escape="\\"))

    return and_(*conditions)


def _relevance_score(
    column: Any,
    query: str | None,
) -> ColumnElement[int]:
    """Calculates a relevance score for matching records."""
    normalized = _normalize_query(query)

    if normalized is None:
        return case((column.is_not(None), 0), else_=0)

    phrase = normalized.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    return case(
        (func.lower(column) == normalized.lower(), 3),
        (func.lower(column).like(f"{phrase.lower()}%", escape="\\"), 2),
        else_=1,
    )


def _filters(
    procurement: str | None = None,
    company: str | None = None,
    category: str | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
) -> list[ColumnElement[bool]]:
    """Builds shared filter conditions for procurement retrieval and counting."""
    conditions: list[ColumnElement[bool]] = []

    procurement_condition = _search_condition(
        ProcurementRow.title,
        procurement,
    )
    if procurement_condition is not None:
        conditions.append(procurement_condition)

    company_condition = _search_condition(
        ProcurementRow.company,
        company,
    )
    if company_condition is not None:
        conditions.append(company_condition)

    category_condition = _search_condition(
        ProcurementRow.category,
        category,
    )
    if category_condition is not None:
        conditions.append(category_condition)

    if min_amount is not None:
        conditions.append(ProcurementRow.amount >= min_amount)

    if max_amount is not None:
        conditions.append(ProcurementRow.amount <= max_amount)

    return conditions


class SqlProcurementRepository:
    """SQLAlchemy procurement repository for reading, searching, aggregation, and writing."""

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
        procurement: str | None = None,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
        sort_by: Literal["id", "amount", "title"] = "id",
        sort_order: Literal["asc", "desc"] = "asc",
        limit: int = 20,
        offset: int = 0,
    ) -> list[ProcurementRecord]:
        """Returns a filtered, relevance-ranked, sorted, and paginated page of records."""
        if limit < 1:
            raise ValueError("limit has to be >= 1")

        if offset < 0:
            raise ValueError("offset has to be >= 0")

        if sort_by not in {"id", "amount", "title"}:
            raise ValueError("sort_by must be 'id', 'amount', or 'title'")

        if sort_order not in {"asc", "desc"}:
            raise ValueError("sort_order must be 'asc' or 'desc'")

        if min_amount is not None and max_amount is not None and min_amount > max_amount:
            raise ValueError("min_amount cannot exceed max_amount")

        statement = select(ProcurementRow)

        for condition in _filters(
            procurement=procurement,
            company=company,
            category=category,
            min_amount=min_amount,
            max_amount=max_amount,
        ):
            statement = statement.where(condition)

        ordering_direction = (
            ProcurementRow.title.asc() if sort_order == "asc" else ProcurementRow.title.desc()
        )

        if sort_by == "title":
            statement = statement.order_by(
                ordering_direction,
                ProcurementRow.id.asc(),
            )

        elif sort_by == "amount":
            amount_ordering = (
                ProcurementRow.amount.asc() if sort_order == "asc" else ProcurementRow.amount.desc()
            )

            statement = statement.order_by(
                amount_ordering.nulls_last(),
                ProcurementRow.id.asc(),
            )

        else:
            relevance = (
                _relevance_score(ProcurementRow.title, procurement)
                + _relevance_score(ProcurementRow.company, company)
                + _relevance_score(ProcurementRow.category, category)
            )

            has_text_search = any(
                _normalize_query(value) is not None for value in (procurement, company, category)
            )

            if has_text_search:
                statement = statement.order_by(
                    relevance.desc(),
                    ProcurementRow.id.asc(),
                )
            else:
                statement = statement.order_by(
                    ProcurementRow.id.asc() if sort_order == "asc" else ProcurementRow.id.desc()
                )

        rows = self._session.scalars(statement.limit(limit).offset(offset)).all()

        return [_to_record(row) for row in rows]

    def count_matching(
        self,
        procurement: str | None = None,
        company: str | None = None,
        category: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
    ) -> int:
        """Counts records using the same filtering conditions as search."""
        if min_amount is not None and max_amount is not None and min_amount > max_amount:
            raise ValueError("min_amount cannot exceed max_amount")

        statement = select(func.count(ProcurementRow.id))

        for condition in _filters(
            procurement=procurement,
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
        """Writes records in batches; repeated execution does not create duplicates."""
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
        """Fast bulk batch insertion without individual SELECT queries."""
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
