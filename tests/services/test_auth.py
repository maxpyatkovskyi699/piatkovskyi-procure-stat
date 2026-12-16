import pytest

from procure_stat.services.auth import (
    hash_password,
    validate_password,
    verify_password,
)


def test_hash_password_does_not_store_plain_text() -> None:
    password = "secure-password-123"

    hashed_password = hash_password(password)

    assert hashed_password != password
    assert verify_password(password, hashed_password)


def test_verify_password_rejects_wrong_password() -> None:
    hashed_password = hash_password("secure-password-123")

    assert not verify_password("another-password", hashed_password)


def test_hash_password_rejects_short_password() -> None:
    with pytest.raises(ValueError, match="at least 8 characters"):
        hash_password("short")


def test_hash_password_rejects_long_password() -> None:
    with pytest.raises(ValueError, match="no more than 128 characters"):
        hash_password("a" * 129)


def test_validate_password_accepts_boundary_lengths() -> None:
    validate_password("a" * 8)
    validate_password("a" * 128)
