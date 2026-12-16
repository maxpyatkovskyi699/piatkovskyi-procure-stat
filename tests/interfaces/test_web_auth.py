"""Tests for web authentication routes."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from httpx import Response as HTTPXResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import UserRow
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.app import app
from procure_stat.interfaces.api.deps import get_session
from procure_stat.services.auth_service import AuthService


@pytest.fixture
def auth_client(client: TestClient, db_session: Session) -> TestClient:
    """Creates a client using the isolated test database for authentication."""

    def override_session() -> Session:
        return db_session

    app.dependency_overrides[get_session] = override_session
    return client


def extract_csrf_token(response: HTTPXResponse) -> str:
    """Extracts a CSRF token from an HTML response."""
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)

    if match is None:
        raise AssertionError("CSRF token was not found in the response.")

    return match.group(1)


def create_user(session: Session) -> UserRow:
    """Creates a regular user for authentication tests."""
    service = AuthService(SqlUserRepository(session))
    service.register("test@example.com", "StrongPassword123")
    session.commit()

    user = session.scalar(select(UserRow).where(UserRow.email == "test@example.com"))
    assert user is not None
    return user


def test_register_page_returns_form(auth_client: TestClient) -> None:
    response = auth_client.get("/register")

    assert response.status_code == 200
    assert "Create account" in response.text
    assert 'name="csrf_token"' in response.text
    assert 'name="confirm_password"' in response.text


def test_register_creates_user(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    page = auth_client.get("/register")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/register",
        data={
            "email": "NewUser@example.com",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "csrf_token": csrf_token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"

    user = db_session.scalar(select(UserRow).where(UserRow.email == "newuser@example.com"))
    assert user is not None
    assert user.role == "user"
    assert user.password_hash != "StrongPassword123"


def test_register_rejects_mismatched_passwords(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    page = auth_client.get("/register")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/register",
        data={
            "email": "new@example.com",
            "password": "StrongPassword123",
            "confirm_password": "DifferentPassword123",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 400
    assert "Passwords do not match." in response.text

    user = db_session.scalar(select(UserRow).where(UserRow.email == "new@example.com"))
    assert user is None


def test_register_rejects_duplicate_email(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)

    page = auth_client.get("/register")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/register",
        data={
            "email": "test@example.com",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 400
    assert "already exists" in response.text


def test_register_rejects_short_password(
    auth_client: TestClient,
) -> None:
    page = auth_client.get("/register")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/register",
        data={
            "email": "new@example.com",
            "password": "short",
            "confirm_password": "short",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 400
    assert "at least 8 characters" in response.text


def test_register_rejects_invalid_csrf(
    auth_client: TestClient,
) -> None:
    response = auth_client.post(
        "/register",
        data={
            "email": "new@example.com",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "csrf_token": "invalid-token",
        },
    )

    assert response.status_code == 403


def test_login_page_returns_form(auth_client: TestClient) -> None:
    response = auth_client.get("/login")

    assert response.status_code == 200
    assert "Welcome back" in response.text
    assert 'name="csrf_token"' in response.text


def test_login_with_valid_credentials(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/login",
        data={
            "email": "test@example.com",
            "password": "StrongPassword123",
            "csrf_token": csrf_token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert "procure_stat_session" in response.cookies or (
        "procure_stat_session" in auth_client.cookies
    )


def test_login_rejects_invalid_password(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    create_user(db_session)

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/login",
        data={
            "email": "test@example.com",
            "password": "WrongPassword123",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 401
    assert "Invalid email or password" in response.text


def test_login_rejects_unknown_user(
    auth_client: TestClient,
) -> None:
    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/login",
        data={
            "email": "unknown@example.com",
            "password": "StrongPassword123",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 401


def test_logout_clears_session(auth_client: TestClient) -> None:
    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    response = auth_client.post(
        "/logout",
        data={"csrf_token": csrf_token},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"
