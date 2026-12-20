"""Service for limiting failed login attempts."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import LoginAttemptRow


class LoginRateLimiter:
    """Tracks failed login attempts and temporarily blocks further attempts."""

    def __init__(
        self,
        session: Session,
        max_attempts: int = 5,
        lock_duration_minutes: int = 5,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.session = session
        self.max_attempts = max_attempts
        self.lock_duration = timedelta(minutes=lock_duration_minutes)
        self._clock = clock if clock is not None else lambda: datetime.now(UTC)

    def is_locked(self, email: str) -> bool:
        """Checks whether login attempts for the email are currently blocked."""
        normalized_email = self._normalize_email(email)
        attempt = self.session.get(LoginAttemptRow, normalized_email)

        if attempt is None or attempt.locked_until is None:
            return False

        now = self._as_utc(self._clock())
        locked_until = self._as_utc(attempt.locked_until)

        if locked_until > now:
            return True

        attempt.failed_attempts = 0
        attempt.locked_until = None
        attempt.updated_at = now
        self.session.flush()

        return False

    def record_failure(self, email: str) -> datetime | None:
        """Records a failed attempt and returns the lock expiration if triggered."""
        normalized_email = self._normalize_email(email)
        now = self._as_utc(self._clock())

        attempt = self.session.get(LoginAttemptRow, normalized_email)

        if attempt is None:
            attempt = LoginAttemptRow(
                email=normalized_email,
                failed_attempts=1,
            )
            self.session.add(attempt)
        else:
            if attempt.locked_until is not None:
                locked_until = self._as_utc(attempt.locked_until)

                if locked_until > now:
                    return locked_until

                attempt.failed_attempts = 0
                attempt.locked_until = None

            attempt.failed_attempts += 1
            attempt.updated_at = now

        if attempt.failed_attempts >= self.max_attempts:
            attempt.locked_until = now + self.lock_duration

        self.session.flush()

        if attempt.locked_until is not None:
            return self._as_utc(attempt.locked_until)

        return None

    def reset(self, email: str) -> None:
        """Removes the failed-attempt record after successful authentication."""
        normalized_email = self._normalize_email(email)
        attempt = self.session.get(LoginAttemptRow, normalized_email)

        if attempt is not None:
            self.session.delete(attempt)
            self.session.flush()

    @staticmethod
    def _normalize_email(email: str) -> str:
        """Normalizes an email address for consistent attempt tracking."""
        normalized_email = email.strip().lower()

        if len(normalized_email) > 254:
            digest = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
            return f"invalid:{digest}"

        return normalized_email

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        """Converts a database datetime to timezone-aware UTC."""
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)

        return value.astimezone(UTC)
