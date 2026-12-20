"""Tests for web authentication routes."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from httpx import Response as HTTPXResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.models import LoginAttemptRow, UserRow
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


def test_four_failed_attempts_do_not_lock_login(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Allows login requests until the fifth failed attempt."""
    create_user(db_session)

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    for _ in range(4):
        response = auth_client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "WrongPassword123",
                "csrf_token": csrf_token,
            },
        )
        assert response.status_code == 401

    attempt = db_session.get(LoginAttemptRow, "test@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 4
    assert attempt.locked_until is None


def test_fifth_failed_attempt_returns_429(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Returns HTTP 429 after the fifth failed login attempt."""
    create_user(db_session)

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    response: HTTPXResponse | None = None

    for _ in range(5):
        response = auth_client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "WrongPassword123",
                "csrf_token": csrf_token,
            },
        )

    assert response is not None
    assert response.status_code == 429
    assert "Too many failed login attempts" in response.text

    attempt = db_session.get(LoginAttemptRow, "test@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 5
    assert attempt.locked_until is not None


def test_correct_password_is_rejected_while_locked(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Rejects correct credentials while the email is locked."""
    create_user(db_session)

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    for _ in range(5):
        auth_client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "WrongPassword123",
                "csrf_token": csrf_token,
            },
        )

    response = auth_client.post(
        "/login",
        data={
            "email": "test@example.com",
            "password": "StrongPassword123",
            "csrf_token": csrf_token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 429
    assert "Too many failed login attempts" in response.text


def test_different_email_can_login_while_another_is_locked(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Keeps login restrictions independent between email addresses."""
    create_user(db_session)

    service = AuthService(SqlUserRepository(db_session))
    service.register("other@example.com", "OtherStrongPassword123")
    db_session.commit()

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    for _ in range(5):
        auth_client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "WrongPassword123",
                "csrf_token": csrf_token,
            },
        )

    response = auth_client.post(
        "/login",
        data={
            "email": "other@example.com",
            "password": "OtherStrongPassword123",
            "csrf_token": csrf_token,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303

    first_attempt = db_session.get(LoginAttemptRow, "test@example.com")
    second_attempt = db_session.get(LoginAttemptRow, "other@example.com")

    assert first_attempt is not None
    assert first_attempt.failed_attempts == 5
    assert second_attempt is None


def test_successful_login_resets_failed_attempts(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Resets the failed-attempt counter after successful authentication."""
    create_user(db_session)

    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    for _ in range(3):
        response = auth_client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "WrongPassword123",
                "csrf_token": csrf_token,
            },
        )
        assert response.status_code == 401

    attempt = db_session.get(LoginAttemptRow, "test@example.com")
    assert attempt is not None
    assert attempt.failed_attempts == 3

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
    assert db_session.get(LoginAttemptRow, "test@example.com") is None


def test_unknown_email_attempts_are_counted(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Counts failed attempts even when the email is not registered."""
    page = auth_client.get("/login")
    csrf_token = extract_csrf_token(page)

    response: HTTPXResponse | None = None

    for _ in range(5):
        response = auth_client.post(
            "/login",
            data={
                "email": "unknown@example.com",
                "password": "WrongPassword123",
                "csrf_token": csrf_token,
            },
        )

    assert response is not None
    assert response.status_code == 429

    attempt = db_session.get(LoginAttemptRow, "unknown@example.com")

    assert attempt is not None
    assert attempt.failed_attempts == 5
    assert attempt.locked_until is not None


def test_registration_is_not_affected_by_login_lock(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Keeps registration available when an email is locked for login."""
    create_user(db_session)

    login_page = auth_client.get("/login")
    login_csrf = extract_csrf_token(login_page)

    for _ in range(5):
        auth_client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "WrongPassword123",
                "csrf_token": login_csrf,
            },
        )

    register_page = auth_client.get("/register")
    register_csrf = extract_csrf_token(register_page)

    response = auth_client.post(
        "/register",
        data={
            "email": "new@example.com",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "csrf_token": register_csrf,
        },
        follow_redirects=False,
    )

    assert response.status_code == 303

    user = db_session.scalar(select(UserRow).where(UserRow.email == "new@example.com"))
    assert user is not None
