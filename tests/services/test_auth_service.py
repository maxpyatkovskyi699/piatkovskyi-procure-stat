from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.db import make_engine, make_session_maker
from procure_stat.adapters.persistence.models import Base, UserRow
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.services.auth_service import AuthService


@pytest.fixture
def database_session(tmp_path: Path) -> Iterator[Session]:
    """Creates a session backed by a temporary database."""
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
    """Creates an authentication service."""
    return AuthService(SqlUserRepository(database_session))


def test_register_user(auth_service: AuthService) -> None:
    user = auth_service.register(" USER@example.com ", "StrongPass123")

    assert user.email == "user@example.com"
    assert user.password_hash != "StrongPass123"
    assert user.role == "user"
    assert user.is_active is True


def test_register_rejects_duplicate_email(auth_service: AuthService) -> None:
    auth_service.register("user@example.com", "StrongPass123")

    with pytest.raises(ValueError, match="already exists"):
        auth_service.register("USER@example.com", "AnotherPass123")


@pytest.mark.parametrize(
    "email",
    ["invalid", "user@", "@example.com", "user@example", "user@@example.com"],
)
def test_register_rejects_invalid_email(
    auth_service: AuthService,
    email: str,
) -> None:
    with pytest.raises(ValueError, match="Invalid email"):
        auth_service.register(email, "StrongPass123")


def test_register_rejects_short_password(auth_service: AuthService) -> None:
    with pytest.raises(ValueError, match="at least"):
        auth_service.register("user@example.com", "short")


def test_authenticate_success(auth_service: AuthService) -> None:
    registered = auth_service.register("user@example.com", "StrongPass123")

    authenticated = auth_service.authenticate("USER@example.com", "StrongPass123")

    assert authenticated is not None
    assert authenticated.id == registered.id


def test_authenticate_rejects_wrong_password(auth_service: AuthService) -> None:
    auth_service.register("user@example.com", "StrongPass123")

    assert auth_service.authenticate("user@example.com", "WrongPassword") is None


def test_authenticate_rejects_unknown_user(auth_service: AuthService) -> None:
    assert auth_service.authenticate("missing@example.com", "StrongPass123") is None


def test_authenticate_rejects_invalid_email(auth_service: AuthService) -> None:
    assert auth_service.authenticate("invalid-email", "StrongPass123") is None


def test_authenticate_rejects_inactive_user(
    auth_service: AuthService,
    database_session: Session,
) -> None:
    user = auth_service.register("user@example.com", "StrongPass123")

    row = database_session.get(UserRow, user.id)
    assert row is not None

    row.is_active = False
    database_session.flush()

    assert auth_service.authenticate("user@example.com", "StrongPass123") is None
