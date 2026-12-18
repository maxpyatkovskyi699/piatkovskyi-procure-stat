"""SQLAlchemy repository for user watchlists."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import ProcurementRow, WatchlistRow
from procure_stat.domain.read_models import ProcurementRecord


class SqlWatchlistRepository:
    """Provides persistence operations for user-specific procurement watchlists."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, user_id: str, procurement_id: str) -> bool:
        """Adds a procurement without creating duplicates."""
        if self.contains(user_id, procurement_id):
            return False

        self.session.add(
            WatchlistRow(
                user_id=user_id,
                procurement_id=procurement_id,
            )
        )

        try:
            self.session.flush()
        except IntegrityError:
            self.session.rollback()
            return False

        return True

    def remove(self, user_id: str, procurement_id: str) -> bool:
        """Removes a procurement from a user's watchlist."""
        statement = (
            delete(WatchlistRow)
            .where(
                WatchlistRow.user_id == user_id,
                WatchlistRow.procurement_id == procurement_id,
            )
            .returning(WatchlistRow.id)
        )

        return self.session.scalar(statement) is not None

    def list_for_user(self, user_id: str) -> list[ProcurementRecord]:
        """Returns saved procurements, newest additions first."""
        statement = (
            select(ProcurementRow)
            .join(
                WatchlistRow,
                WatchlistRow.procurement_id == ProcurementRow.id,
            )
            .where(WatchlistRow.user_id == user_id)
            .order_by(WatchlistRow.created_at.desc(), WatchlistRow.id.desc())
        )

        rows = self.session.scalars(statement).all()

        return [
            ProcurementRecord(
                id=row.id,
                title=row.title,
                company=row.company,
                amount=row.amount,
                category=row.category,
            )
            for row in rows
        ]

    def contains(self, user_id: str, procurement_id: str) -> bool:
        """Checks whether a procurement belongs to a user's watchlist."""
        statement = select(WatchlistRow.id).where(
            WatchlistRow.user_id == user_id,
            WatchlistRow.procurement_id == procurement_id,
        )

        return self.session.scalar(statement) is not None

    def count_for_user(self, user_id: str) -> int:
        """Returns the number of saved procurements for a user."""
        statement = (
            select(func.count()).select_from(WatchlistRow).where(WatchlistRow.user_id == user_id)
        )

        return self.session.scalar(statement) or 0
