"""Service for limiting failed login attempts."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol


@dataclass(slots=True)
class LoginAttempt:
    """Represents failed login attempts for a normalized email address."""

    email: str
    failed_attempts: int
    locked_until: datetime | None
    updated_at: datetime


class LoginAttemptRepository(Protocol):
    """Defines persistence operations required by the login rate limiter."""

    def get(self, email: str) -> LoginAttempt | None:
        """Returns an attempt record by normalized email."""

    def save(self, attempt: LoginAttempt) -> None:
        """Creates or updates an attempt record."""

    def delete(self, email: str) -> None:
        """Deletes an attempt record by normalized email."""


class LoginRateLimiter:
    """Tracks failed login attempts and temporarily blocks further attempts."""

    def __init__(
        self,
        repository: LoginAttemptRepository,
        max_attempts: int = 5,
        lock_duration_minutes: int = 5,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository
        self.max_attempts = max_attempts
        self.lock_duration = timedelta(minutes=lock_duration_minutes)
        self._clock = clock if clock is not None else lambda: datetime.now(UTC)

    def is_locked(self, email: str) -> bool:
        """Checks whether login attempts for the email are currently blocked."""
        normalized_email = self._normalize_email(email)
        attempt = self.repository.get(normalized_email)

        if attempt is None or attempt.locked_until is None:
            return False

        now = self._as_utc(self._clock())
        locked_until = self._as_utc(attempt.locked_until)

        if locked_until > now:
            return True

        attempt.failed_attempts = 0
        attempt.locked_until = None
        attempt.updated_at = now
        self.repository.save(attempt)

        return False

    def record_failure(self, email: str) -> datetime | None:
        """Records a failed attempt and returns the lock expiration if triggered."""
        normalized_email = self._normalize_email(email)
        now = self._as_utc(self._clock())

        attempt = self.repository.get(normalized_email)

        if attempt is None:
            attempt = LoginAttempt(
                email=normalized_email,
                failed_attempts=1,
                locked_until=None,
                updated_at=now,
            )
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

        self.repository.save(attempt)

        if attempt.locked_until is not None:
            return self._as_utc(attempt.locked_until)

        return None

    def reset(self, email: str) -> None:
        """Removes the failed-attempt record after successful authentication."""
        normalized_email = self._normalize_email(email)
        self.repository.delete(normalized_email)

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
