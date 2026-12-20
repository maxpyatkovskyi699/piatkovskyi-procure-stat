"""Tests for the login rate limiter service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.login_attempt_repository import (
    SqlLoginAttemptRepository,
)
from procure_stat.adapters.persistence.models import LoginAttemptRow
from procure_stat.services.login_rate_limiter import LoginRateLimiter


@pytest.fixture
def clock() -> list[datetime]:
    """Provides a controllable UTC clock for deterministic tests."""
    return [datetime(2026, 12, 20, 12, 0, tzinfo=UTC)]


@pytest.fixture
def limiter(session: Session, clock: list[datetime]) -> LoginRateLimiter:
    """Creates a login rate limiter using the test database and clock."""
    return LoginRateLimiter(
        repository=SqlLoginAttemptRepository(session),
        max_attempts=5,
        lock_duration_minutes=5,
        clock=lambda: clock[0],
    )


def test_first_failed_attempt_is_recorded(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Records the first failed login attempt."""
    result = limiter.record_failure("User@example.com")

    attempt = session.get(LoginAttemptRow, "user@example.com")

    assert result is None
    assert attempt is not None
    assert attempt.failed_attempts == 1
    assert attempt.locked_until is None


def test_four_failed_attempts_do_not_lock_account(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Does not lock the account before the fifth failed attempt."""
    for _ in range(4):
        result = limiter.record_failure("user@example.com")
        assert result is None

    attempt = session.get(LoginAttemptRow, "user@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 4
    assert attempt.locked_until is None


def test_fifth_failed_attempt_locks_account_for_five_minutes(
    session: Session,
    limiter: LoginRateLimiter,
    clock: list[datetime],
) -> None:
    """Locks the account after the fifth failed attempt."""
    locked_until = None

    for _ in range(5):
        locked_until = limiter.record_failure("user@example.com")

    attempt = session.get(LoginAttemptRow, "user@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 5
    assert locked_until == clock[0] + timedelta(minutes=5)
    assert attempt.locked_until is not None
    assert limiter._as_utc(attempt.locked_until) == locked_until
    assert limiter.is_locked("user@example.com") is True


def test_attempt_during_lock_does_not_increase_counter(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Does not change the counter while the account is locked."""
    for _ in range(5):
        limiter.record_failure("user@example.com")

    attempt = session.get(LoginAttemptRow, "user@example.com")

    assert attempt is not None
    assert attempt.locked_until is not None

    locked_until = limiter._as_utc(attempt.locked_until)
    result = limiter.record_failure("user@example.com")

    assert result == locked_until
    assert attempt.failed_attempts == 5
    assert limiter._as_utc(attempt.locked_until) == locked_until


def test_lock_expires_after_five_minutes(
    session: Session,
    limiter: LoginRateLimiter,
    clock: list[datetime],
) -> None:
    """Allows new attempts after the lock duration expires."""
    for _ in range(5):
        limiter.record_failure("user@example.com")

    clock[0] += timedelta(minutes=5)

    assert limiter.is_locked("user@example.com") is False

    attempt = session.get(LoginAttemptRow, "user@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 0
    assert attempt.locked_until is None

    result = limiter.record_failure("user@example.com")

    assert result is None
    assert attempt.failed_attempts == 1


def test_lock_remains_active_before_expiration(
    limiter: LoginRateLimiter,
    clock: list[datetime],
) -> None:
    """Keeps the account locked until the exact expiration time."""
    for _ in range(5):
        limiter.record_failure("user@example.com")

    clock[0] += timedelta(minutes=4, seconds=59)

    assert limiter.is_locked("user@example.com") is True


def test_reset_removes_failed_attempt_record(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Removes the failed-attempt record after successful authentication."""
    for _ in range(3):
        limiter.record_failure("user@example.com")

    limiter.reset("user@example.com")

    assert session.get(LoginAttemptRow, "user@example.com") is None


def test_reset_does_nothing_for_unknown_email(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Does not fail when no record exists for the email."""
    limiter.reset("unknown@example.com")

    assert session.get(LoginAttemptRow, "unknown@example.com") is None


def test_different_emails_have_independent_counters(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Tracks failed login attempts independently for each email."""
    for _ in range(4):
        limiter.record_failure("first@example.com")

    limiter.record_failure("second@example.com")

    first = session.get(LoginAttemptRow, "first@example.com")
    second = session.get(LoginAttemptRow, "second@example.com")

    assert first is not None
    assert second is not None
    assert first.failed_attempts == 4
    assert second.failed_attempts == 1
    assert first.locked_until is None
    assert second.locked_until is None


def test_email_is_normalized_before_tracking(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Treats differently formatted versions of the same email identically."""
    limiter.record_failure("  User@Example.com  ")
    limiter.record_failure("user@example.com")

    attempt = session.get(LoginAttemptRow, "user@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 2


def test_long_email_does_not_exceed_database_column_length(
    session: Session,
    limiter: LoginRateLimiter,
) -> None:
    """Hashes oversized email values before storing them."""
    email = f"{'a' * 300}@example.com"

    limiter.record_failure(email)

    attempts = session.query(LoginAttemptRow).all()

    assert len(attempts) == 1
    assert len(attempts[0].email) <= 254
    assert attempts[0].failed_attempts == 1
