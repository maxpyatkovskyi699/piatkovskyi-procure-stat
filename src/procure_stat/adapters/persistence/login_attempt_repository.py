"""SQLAlchemy implementation of the login attempt repository."""

from __future__ import annotations

from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import LoginAttemptRow
from procure_stat.services.login_rate_limiter import LoginAttempt


class SqlLoginAttemptRepository:
    """SQLAlchemy implementation of login attempt persistence."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, email: str) -> LoginAttempt | None:
        """Returns an attempt record by normalized email."""
        row = self.session.get(LoginAttemptRow, email)

        if row is None:
            return None

        return LoginAttempt(
            email=row.email,
            failed_attempts=row.failed_attempts,
            locked_until=row.locked_until,
            updated_at=row.updated_at,
        )

    def save(self, attempt: LoginAttempt) -> None:
        """Creates or updates an attempt record."""
        row = self.session.get(LoginAttemptRow, attempt.email)

        if row is None:
            row = LoginAttemptRow(
                email=attempt.email,
                failed_attempts=attempt.failed_attempts,
                locked_until=attempt.locked_until,
                updated_at=attempt.updated_at,
            )
            self.session.add(row)
        else:
            row.failed_attempts = attempt.failed_attempts
            row.locked_until = attempt.locked_until
            row.updated_at = attempt.updated_at

        self.session.flush()

    def delete(self, email: str) -> None:
        """Deletes an attempt record by normalized email."""
        row = self.session.get(LoginAttemptRow, email)

        if row is not None:
            self.session.delete(row)
            self.session.flush()
