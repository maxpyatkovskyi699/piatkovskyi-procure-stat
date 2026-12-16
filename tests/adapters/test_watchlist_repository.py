"""Tests for the SQLAlchemy watchlist repository."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import (
    ProcurementRow,
    UserRow,
    WatchlistRow,
)
from procure_stat.adapters.persistence.watchlist_repository import (
    SqlWatchlistRepository,
)
from procure_stat.domain.ports import WatchlistRepository


def create_user(session: Session, user_id: str) -> None:
    """Creates a test user."""
    session.add(
        UserRow(
            id=user_id,
            email=f"{user_id}@example.com",
            password_hash="test-password-hash",
            role="user",
        )
    )
    session.flush()


def create_procurement(session: Session, procurement_id: str) -> None:
    """Creates a test procurement."""
    session.add(
        ProcurementRow(
            id=procurement_id,
            title=f"Procurement {procurement_id}",
            company="Test Company",
            amount=1000.0,
            category="IT",
        )
    )
    session.flush()


def test_repository_implements_protocol(session: Session) -> None:
    """Checks that the repository implements its protocol."""
    repository = SqlWatchlistRepository(session)

    assert isinstance(repository, WatchlistRepository)


def test_add_procurement(session: Session) -> None:
    """Checks that a procurement can be added to a watchlist."""
    create_user(session, "user-1")
    create_procurement(session, "proc-1")

    repository = SqlWatchlistRepository(session)

    assert repository.add("user-1", "proc-1") is True
    assert repository.contains("user-1", "proc-1") is True
    assert repository.count_for_user("user-1") == 1


def test_add_duplicate_procurement(session: Session) -> None:
    """Checks that duplicate procurements are ignored."""
    create_user(session, "user-1")
    create_procurement(session, "proc-1")

    repository = SqlWatchlistRepository(session)

    assert repository.add("user-1", "proc-1") is True
    assert repository.add("user-1", "proc-1") is False
    assert repository.count_for_user("user-1") == 1


def test_remove_procurement(session: Session) -> None:
    """Checks that a procurement can be removed from a watchlist."""
    create_user(session, "user-1")
    create_procurement(session, "proc-1")

    repository = SqlWatchlistRepository(session)
    repository.add("user-1", "proc-1")

    assert repository.remove("user-1", "proc-1") is True
    assert repository.remove("user-1", "proc-1") is False
    assert repository.contains("user-1", "proc-1") is False
    assert repository.count_for_user("user-1") == 0


def test_list_procurements_for_user(session: Session) -> None:
    """Checks that only the selected user's procurements are returned."""
    create_user(session, "user-1")
    create_user(session, "user-2")
    create_procurement(session, "proc-1")
    create_procurement(session, "proc-2")
    create_procurement(session, "proc-3")

    repository = SqlWatchlistRepository(session)

    repository.add("user-1", "proc-1")
    repository.add("user-1", "proc-2")
    repository.add("user-2", "proc-3")

    result = repository.list_for_user("user-1")

    assert len(result) == 2
    assert {item.id for item in result} == {"proc-1", "proc-2"}


def test_watchlist_is_user_specific(session: Session) -> None:
    """Checks that users have independent watchlists."""
    create_user(session, "user-1")
    create_user(session, "user-2")
    create_procurement(session, "proc-1")

    repository = SqlWatchlistRepository(session)

    repository.add("user-1", "proc-1")

    assert repository.contains("user-1", "proc-1") is True
    assert repository.contains("user-2", "proc-1") is False
    assert repository.count_for_user("user-1") == 1
    assert repository.count_for_user("user-2") == 0
    assert repository.list_for_user("user-2") == []


def test_count_for_user(session: Session) -> None:
    """Checks that watchlist counts are calculated independently."""
    create_user(session, "user-1")
    create_user(session, "user-2")
    create_procurement(session, "proc-1")
    create_procurement(session, "proc-2")
    create_procurement(session, "proc-3")

    repository = SqlWatchlistRepository(session)

    repository.add("user-1", "proc-1")
    repository.add("user-1", "proc-2")
    repository.add("user-2", "proc-3")

    assert repository.count_for_user("user-1") == 2
    assert repository.count_for_user("user-2") == 1


def test_deleting_user_cascades_watchlist_entries(session: Session) -> None:
    """Checks that deleting a user removes their watchlist entries."""
    create_user(session, "user-1")
    create_procurement(session, "proc-1")

    repository = SqlWatchlistRepository(session)
    repository.add("user-1", "proc-1")

    user = session.get(UserRow, "user-1")
    assert user is not None

    session.delete(user)
    session.flush()

    count = session.scalar(select(func.count()).select_from(WatchlistRow))
    assert count == 0


def test_deleting_procurement_cascades_watchlist_entries(session: Session) -> None:
    """Checks that deleting a procurement removes its watchlist entries."""
    create_user(session, "user-1")
    create_procurement(session, "proc-1")

    repository = SqlWatchlistRepository(session)
    repository.add("user-1", "proc-1")

    procurement = session.get(ProcurementRow, "proc-1")
    assert procurement is not None

    session.delete(procurement)
    session.flush()

    count = session.scalar(select(func.count()).select_from(WatchlistRow))
    assert count == 0
