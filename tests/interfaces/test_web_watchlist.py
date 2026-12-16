"""Tests for web watchlist routes."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from httpx import Response as HTTPXResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import UserRow
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.adapters.persistence.watchlist_repository import (
    SqlWatchlistRepository,
)
from procure_stat.app import app
from procure_stat.interfaces.api.deps import get_session
from procure_stat.services.auth_service import AuthService


@pytest.fixture
def watchlist_client(
    seeded_client: TestClient,
    db_session: Session,
) -> TestClient:
    """Creates a client using the isolated test database."""

    def override_session() -> Session:
        return db_session

    app.dependency_overrides[get_session] = override_session
    return seeded_client


def extract_csrf_token(response: HTTPXResponse) -> str:
    """Extracts a CSRF token from an HTML response."""
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)

    if match is None:
        raise AssertionError("CSRF token was not found in the response.")

    return match.group(1)


def create_user(
    session: Session,
    email: str = "test@example.com",
) -> UserRow:
    """Creates a regular user for watchlist tests."""
    service = AuthService(SqlUserRepository(session))
    service.register(email, "StrongPassword123")
    session.commit()

    user = session.scalar(select(UserRow).where(UserRow.email == email))
    assert user is not None
    return user


def login_user(
    client: TestClient,
    email: str = "test@example.com",
) -> None:
    """Authenticates a user through the login route."""
    page = client.get("/login")
    csrf_token = extract_csrf_token(page)

    response = client.post(
        "/login",
        data={
            "email": email,
            "password": "StrongPassword123",
            "csrf_token": csrf_token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_watchlist_requires_authentication(
    watchlist_client: TestClient,
) -> None:
    response = watchlist_client.get("/watchlist")

    assert response.status_code == 401


def test_watchlist_page_returns_empty_state(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)
    login_user(watchlist_client)

    response = watchlist_client.get("/watchlist")

    assert response.status_code == 200
    assert "My Watchlist" in response.text
    assert "Your watchlist is empty" in response.text


def test_watchlist_page_displays_saved_procurements(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    repository = SqlWatchlistRepository(db_session)
    repository.add(user.id, "proc-001")
    db_session.commit()

    login_user(watchlist_client)

    response = watchlist_client.get("/watchlist")

    assert response.status_code == 200
    assert "server rack x1" in response.text
    assert "TechSupply" in response.text
    assert "Remove" in response.text


def test_add_procurement_to_watchlist(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    login_user(watchlist_client)

    page = watchlist_client.get("/watchlist")
    csrf_token = extract_csrf_token(page)

    response = watchlist_client.post(
        "/watchlist/proc-001/add",
        data={
            "csrf_token": csrf_token,
            "return_to": "/watchlist",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/watchlist"

    repository = SqlWatchlistRepository(db_session)
    assert repository.contains(user.id, "proc-001")
    assert repository.count_for_user(user.id) == 1


def test_adding_duplicate_procurement_does_not_create_duplicate(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    login_user(watchlist_client)

    page = watchlist_client.get("/watchlist")
    csrf_token = extract_csrf_token(page)

    for _ in range(2):
        response = watchlist_client.post(
            "/watchlist/proc-001/add",
            data={
                "csrf_token": csrf_token,
                "return_to": "/watchlist",
            },
            follow_redirects=False,
        )

        assert response.status_code == 303

    repository = SqlWatchlistRepository(db_session)
    assert repository.count_for_user(user.id) == 1


def test_remove_procurement_from_watchlist(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    repository = SqlWatchlistRepository(db_session)
    repository.add(user.id, "proc-001")
    db_session.commit()

    login_user(watchlist_client)

    page = watchlist_client.get("/watchlist")
    csrf_token = extract_csrf_token(page)

    response = watchlist_client.post(
        "/watchlist/proc-001/remove",
        data={
            "csrf_token": csrf_token,
            "return_to": "/watchlist",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/watchlist"
    assert not repository.contains(user.id, "proc-001")
    assert repository.count_for_user(user.id) == 0


def test_add_procurement_rejects_invalid_csrf(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)
    login_user(watchlist_client)

    response = watchlist_client.post(
        "/watchlist/proc-001/add",
        data={
            "csrf_token": "invalid-token",
            "return_to": "/watchlist",
        },
    )

    assert response.status_code == 403


def test_remove_procurement_rejects_invalid_csrf(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)
    login_user(watchlist_client)

    response = watchlist_client.post(
        "/watchlist/proc-001/remove",
        data={
            "csrf_token": "invalid-token",
            "return_to": "/watchlist",
        },
    )

    assert response.status_code == 403


def test_add_unknown_procurement_returns_404(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)
    login_user(watchlist_client)

    page = watchlist_client.get("/watchlist")
    csrf_token = extract_csrf_token(page)

    response = watchlist_client.post(
        "/watchlist/unknown-procurement/add",
        data={
            "csrf_token": csrf_token,
            "return_to": "/watchlist",
        },
    )

    assert response.status_code == 404


def test_watchlist_is_isolated_between_users(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    first_user = create_user(db_session, "first@example.com")
    second_user = create_user(db_session, "second@example.com")

    repository = SqlWatchlistRepository(db_session)
    repository.add(second_user.id, "proc-001")
    db_session.commit()

    login_user(watchlist_client, "first@example.com")

    response = watchlist_client.get("/watchlist")

    assert response.status_code == 200
    assert "Your watchlist is empty" in response.text
    assert "server rack x1" not in response.text

    page = watchlist_client.get("/watchlist")
    csrf_token = extract_csrf_token(page)

    remove_response = watchlist_client.post(
        "/watchlist/proc-001/remove",
        data={
            "csrf_token": csrf_token,
            "return_to": "/watchlist",
        },
        follow_redirects=False,
    )

    assert remove_response.status_code == 303
    assert repository.contains(second_user.id, "proc-001")
    assert not repository.contains(first_user.id, "proc-001")


def test_add_uses_safe_fallback_for_external_return_url(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)
    login_user(watchlist_client)

    page = watchlist_client.get("/watchlist")
    csrf_token = extract_csrf_token(page)

    response = watchlist_client.post(
        "/watchlist/proc-001/add",
        data={
            "csrf_token": csrf_token,
            "return_to": "//example.com",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/watchlist"


def test_tenders_page_displays_saved_status(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    repository = SqlWatchlistRepository(db_session)
    repository.add(user.id, "proc-001")
    db_session.commit()

    login_user(watchlist_client)

    response = watchlist_client.get("/tenders")

    assert response.status_code == 200
    assert "Remove" in response.text
    assert "Add" in response.text


def test_tender_detail_displays_saved_status(
    watchlist_client: TestClient,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    repository = SqlWatchlistRepository(db_session)
    repository.add(user.id, "proc-001")
    db_session.commit()

    login_user(watchlist_client)

    response = watchlist_client.get("/tenders/proc-001")

    assert response.status_code == 200
    assert "Remove from Watchlist" in response.text
