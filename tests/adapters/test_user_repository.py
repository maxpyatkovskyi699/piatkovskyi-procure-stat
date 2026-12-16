"""Tests for the SQL user repository."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.db import make_engine, make_session_maker
from procure_stat.adapters.persistence.models import Base
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.domain.ports import UserRepository


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[SqlUserRepository]:
    """Creates a user repository backed by a temporary SQLite database."""
    database_path = tmp_path / "users.db"
    engine = make_engine(database_path)
    Base.metadata.create_all(engine)

    session_maker = make_session_maker(engine)
    session: Session = session_maker()

    repository = SqlUserRepository(session)

    yield repository

    session.close()
    engine.dispose()


def test_repository_implements_protocol(repo: SqlUserRepository) -> None:
    assert isinstance(repo, UserRepository)


def test_create_user(repo: SqlUserRepository) -> None:
    user = repo.create("user@example.com", "hashed-password")

    assert user.id
    assert user.email == "user@example.com"
    assert user.password_hash == "hashed-password"
    assert user.role == "user"
    assert user.is_active is True
    assert user.created_at is not None


def test_create_normalizes_email(repo: SqlUserRepository) -> None:
    user = repo.create("  USER@Example.COM  ", "hashed-password")

    assert user.email == "user@example.com"


def test_get_by_id(repo: SqlUserRepository) -> None:
    created = repo.create("user@example.com", "hashed-password")

    found = repo.get_by_id(created.id)

    assert found is not None
    assert found == created


def test_get_by_id_returns_none_for_missing_user(
    repo: SqlUserRepository,
) -> None:
    assert repo.get_by_id("missing-id") is None


def test_get_by_email(repo: SqlUserRepository) -> None:
    created = repo.create("user@example.com", "hashed-password")

    found = repo.get_by_email("  USER@EXAMPLE.COM ")

    assert found is not None
    assert found == created


def test_get_by_email_returns_none_for_missing_user(
    repo: SqlUserRepository,
) -> None:
    assert repo.get_by_email("missing@example.com") is None


def test_list_users(repo: SqlUserRepository) -> None:
    first = repo.create("first@example.com", "hash-1")
    second = repo.create("second@example.com", "hash-2")

    users = repo.list_users()

    assert len(users) == 2
    assert {user.id for user in users} == {first.id, second.id}


def test_list_users_supports_pagination(repo: SqlUserRepository) -> None:
    first = repo.create("first@example.com", "hash-1")
    second = repo.create("second@example.com", "hash-2")

    users = repo.list_users(limit=1, offset=0)
    remaining = repo.list_users(limit=1, offset=1)

    assert len(users) == 1
    assert len(remaining) == 1
    assert users[0].id != remaining[0].id
    assert {users[0].id, remaining[0].id} == {first.id, second.id}


@pytest.mark.parametrize(
    ("limit", "offset"),
    [
        (0, 0),
        (-1, 0),
        (10, -1),
    ],
)
def test_list_users_rejects_invalid_pagination(
    repo: SqlUserRepository,
    limit: int,
    offset: int,
) -> None:
    with pytest.raises(ValueError):
        repo.list_users(limit=limit, offset=offset)


def test_count(repo: SqlUserRepository) -> None:
    assert repo.count() == 0

    repo.create("first@example.com", "hash-1")
    repo.create("second@example.com", "hash-2")

    assert repo.count() == 2


def test_create_rejects_duplicate_email(repo: SqlUserRepository) -> None:
    repo.create("user@example.com", "hash-1")

    with pytest.raises(IntegrityError):
        repo.create("USER@example.com", "hash-2")


def test_count_active_admins(repo: SqlUserRepository) -> None:
    first = repo.create("first@example.com", "hash-1")
    second = repo.create("second@example.com", "hash-2")

    assert repo.count_active_admins() == 0

    assert repo.update_role(first.id, "admin") is True
    assert repo.update_role(second.id, "admin") is True

    assert repo.count_active_admins() == 2

    assert repo.set_active(first.id, False) is True

    assert repo.count_active_admins() == 1


def test_update_role(repo: SqlUserRepository) -> None:
    user = repo.create("user@example.com", "hashed-password")

    assert repo.update_role(user.id, "admin") is True

    updated_user = repo.get_by_id(user.id)
    assert updated_user is not None
    assert updated_user.role == "admin"

    assert repo.update_role(user.id, "user") is True

    updated_user = repo.get_by_id(user.id)
    assert updated_user is not None
    assert updated_user.role == "user"


def test_update_role_rejects_invalid_role(repo: SqlUserRepository) -> None:
    user = repo.create("user@example.com", "hashed-password")

    with pytest.raises(ValueError):
        repo.update_role(user.id, "superadmin")


def test_update_role_returns_false_for_missing_user(
    repo: SqlUserRepository,
) -> None:
    assert repo.update_role("missing-id", "admin") is False


def test_set_active(repo: SqlUserRepository) -> None:
    user = repo.create("user@example.com", "hashed-password")

    assert repo.set_active(user.id, False) is True

    updated_user = repo.get_by_id(user.id)
    assert updated_user is not None
    assert updated_user.is_active is False

    assert repo.set_active(user.id, True) is True

    updated_user = repo.get_by_id(user.id)
    assert updated_user is not None
    assert updated_user.is_active is True


def test_set_active_returns_false_for_missing_user(
    repo: SqlUserRepository,
) -> None:
    assert repo.set_active("missing-id", False) is False
