from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.db import make_engine, make_session_maker
from procure_stat.adapters.persistence.models import Base, UserRow
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.services.auth import verify_password
from procure_stat.services.auth_service import AuthService


@pytest.fixture
def database_session(tmp_path: Path) -> Iterator[Session]:
    engine = make_engine(tmp_path / "auth.db")
    Base.metadata.create_all(engine)
    session_maker = make_session_maker(engine)
    session = session_maker()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def auth_service(database_session: Session) -> AuthService:
    return AuthService(SqlUserRepository(database_session))


def test_register_user(
    auth_service: AuthService,
    database_session: Session,
) -> None:
    user = auth_service.register(" USER@example.com ", "StrongPass123")

    assert user.email == "user@example.com"
    assert user.password_hash != "StrongPass123"
    assert verify_password("StrongPass123", user.password_hash)
    assert user.role == "user"
    assert user.is_active is True

    row = database_session.scalar(select(UserRow).where(UserRow.email == "user@example.com"))

    assert row is not None
    assert row.email == user.email
    assert row.password_hash == user.password_hash
    assert row.role == "user"
    assert row.is_active is True


def test_register_rejects_duplicate_email(
    auth_service: AuthService,
    database_session: Session,
) -> None:
    first_user = auth_service.register("user@example.com", "StrongPass123")

    with pytest.raises(ValueError, match="already exists"):
        auth_service.register("USER@example.com", "AnotherPass123")

    users = database_session.scalars(select(UserRow)).all()

    assert len(users) == 1
    assert users[0].id == first_user.id


@pytest.mark.parametrize(
    "email",
    [
        "invalid",
        "user@",
        "@example.com",
        "user@example",
        "user@@example.com",
        "user name@example.com",
        "user..name@example.com",
        ".user@example.com",
        "user.@example.com",
        "user,name@example.com",
        "user;name@example.com",
        "user:name@example.com",
        "user(name)@example.com",
        "user[name]@example.com",
        r"user\name@example.com",
        "максим@example.com",
        "user@-example.com",
        "user@example-.com",
        "user@exam..ple.com",
        "user@example.com.",
        "user@example..com",
        "user@example.com" + "a" * 250,
        "a" * 65 + "@example.com",
    ],
)
def test_register_rejects_invalid_email(
    auth_service: AuthService,
    email: str,
) -> None:
    with pytest.raises(ValueError, match=r"(?i)(invalid|valid).*email"):
        auth_service.register(email, "StrongPass123")


@pytest.mark.parametrize(
    ("email", "expected_email"),
    [
        (" USER@example.com ", "user@example.com"),
        ("\nUSER@example.com\n", "user@example.com"),
        ("user+tag@example.com", "user+tag@example.com"),
    ],
)
def test_register_normalizes_valid_email(
    auth_service: AuthService,
    email: str,
    expected_email: str,
) -> None:
    user = auth_service.register(email, "StrongPass123")

    assert user.email == expected_email
    assert user.is_active is True


def test_register_rejects_short_password(
    auth_service: AuthService,
) -> None:
    with pytest.raises(ValueError, match="at least"):
        auth_service.register("user@example.com", "short")


def test_register_rejects_password_over_128_characters(
    auth_service: AuthService,
) -> None:
    password = "A" * 129

    with pytest.raises(ValueError, match="no more than 128"):
        auth_service.register("user@example.com", password)


def test_register_accepts_password_with_128_characters(
    auth_service: AuthService,
) -> None:
    password = "A" * 128
    user = auth_service.register("user@example.com", password)

    assert user.email == "user@example.com"
    assert user.password_hash != password
    assert verify_password(password, user.password_hash)


def test_authenticate_success(
    auth_service: AuthService,
) -> None:
    registered = auth_service.register("user@example.com", "StrongPass123")

    authenticated = auth_service.authenticate(
        "USER@example.com",
        "StrongPass123",
    )

    assert authenticated is not None
    assert authenticated.id == registered.id
    assert authenticated.email == registered.email
    assert authenticated.is_active is True


def test_authenticate_rejects_wrong_password(
    auth_service: AuthService,
) -> None:
    auth_service.register("user@example.com", "StrongPass123")

    authenticated = auth_service.authenticate(
        "user@example.com",
        "WrongPassword",
    )

    assert authenticated is None


def test_authenticate_rejects_unknown_user(
    auth_service: AuthService,
) -> None:
    authenticated = auth_service.authenticate(
        "missing@example.com",
        "StrongPass123",
    )

    assert authenticated is None


def test_authenticate_rejects_invalid_email(
    auth_service: AuthService,
) -> None:
    authenticated = auth_service.authenticate(
        "invalid-email",
        "StrongPass123",
    )

    assert authenticated is None


def test_authenticate_rejects_inactive_user(
    auth_service: AuthService,
    database_session: Session,
) -> None:
    user = auth_service.register("user@example.com", "StrongPass123")

    row = database_session.get(UserRow, user.id)

    assert row is not None
    assert row.is_active is True

    row.is_active = False
    database_session.flush()

    authenticated = auth_service.authenticate(
        "user@example.com",
        "StrongPass123",
    )

    assert authenticated is None
