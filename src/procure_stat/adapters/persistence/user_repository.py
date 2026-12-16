from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import UserRow
from procure_stat.domain.read_models import UserRecord


class SqlUserRepository:
    """SQLAlchemy implementation of the user repository."""

    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _to_record(row: UserRow) -> UserRecord:
        """Converts a database row into an internal user read model."""
        return UserRecord(
            id=row.id,
            email=row.email,
            password_hash=row.password_hash,
            role=row.role,
            is_active=row.is_active,
            created_at=row.created_at,
        )

    def get_by_id(self, user_id: str) -> UserRecord | None:
        """Returns a user by identifier."""
        row = self.session.get(UserRow, user_id)
        return self._to_record(row) if row is not None else None

    def get_by_email(self, email: str) -> UserRecord | None:
        """Returns a user by normalized email address."""
        normalized_email = email.strip().lower()

        statement = select(UserRow).where(UserRow.email == normalized_email)
        row = self.session.scalar(statement)

        return self._to_record(row) if row is not None else None

    def create(self, email: str, password_hash: str) -> UserRecord:
        """Creates a regular active user account."""
        row = UserRow(
            id=str(uuid.uuid4()),
            email=email.strip().lower(),
            password_hash=password_hash,
            role="user",
            is_active=True,
        )

        self.session.add(row)
        self.session.flush()
        self.session.refresh(row)

        return self._to_record(row)

    def list_users(self, limit: int = 50, offset: int = 0) -> list[UserRecord]:
        """Returns users ordered by creation date, newest first."""
        if limit < 1:
            raise ValueError("Limit must be greater than zero.")
        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        statement = (
            select(UserRow)
            .order_by(UserRow.created_at.desc(), UserRow.id.asc())
            .limit(limit)
            .offset(offset)
        )

        rows = self.session.scalars(statement).all()
        return [self._to_record(row) for row in rows]

    def count(self) -> int:
        """Returns the total number of registered users."""
        statement = select(func.count()).select_from(UserRow)
        return self.session.scalar(statement) or 0
