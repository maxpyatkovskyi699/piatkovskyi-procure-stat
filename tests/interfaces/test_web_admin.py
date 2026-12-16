"""Tests for web administration routes."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.adapters.persistence.user_repository import SqlUserRepository
from procure_stat.app import app
from procure_stat.domain.exceptions import SourceError
from procure_stat.interfaces.api.deps import get_session
from procure_stat.interfaces.web.admin_routes import get_prozorro_source
from procure_stat.services.auth_service import AuthService


def extract_csrf_token(response: Response) -> str:
    """Extracts a CSRF token from an HTML response."""
    match = re.search(
        r'name="csrf_token" value="([^"]+)"',
        response.text,
    )
    if match is None:
        raise AssertionError("CSRF token was not found.")
    return match.group(1)


def create_authenticated_client(
    client: TestClient,
    session: Session,
    *,
    email: str,
    role: str,
) -> TestClient:
    """Creates and authenticates a user with the requested role."""
    service = AuthService(SqlUserRepository(session))
    service.register(email, "StrongPassword123")

    repository = SqlUserRepository(session)
    user = repository.get_by_email(email)
    assert user is not None

    if role != "user":
        repository.update_role(user.id, role)

    session.commit()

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

    return client


def override_test_session(db_session: Session) -> Callable[[], Session]:
    """Creates a dependency override for the test database."""

    def override_session() -> Session:
        return db_session

    return override_session


def install_session_override(db_session: Session) -> None:
    """Overrides the application session dependency."""
    app.dependency_overrides[get_session] = override_test_session(db_session)


def remove_session_override() -> None:
    """Removes the application session dependency override."""
    app.dependency_overrides.pop(get_session, None)


@pytest.fixture
def admin_client(
    client: TestClient,
    db_session: Session,
) -> Iterator[TestClient]:
    """Provides an authenticated administrator client."""
    install_session_override(db_session)

    try:
        yield create_authenticated_client(
            client,
            db_session,
            email="admin@example.com",
            role="admin",
        )
    finally:
        remove_session_override()


@pytest.fixture
def user_client(
    client: TestClient,
    db_session: Session,
) -> Iterator[TestClient]:
    """Provides an authenticated regular user client."""
    install_session_override(db_session)

    try:
        yield create_authenticated_client(
            client,
            db_session,
            email="user@example.com",
            role="user",
        )
    finally:
        remove_session_override()


@pytest.fixture
def guest_client(
    client: TestClient,
    db_session: Session,
) -> Iterator[TestClient]:
    """Provides an unauthenticated client using the test database."""
    install_session_override(db_session)

    try:
        yield client
    finally:
        remove_session_override()


def test_guest_cannot_access_admin_pages(
    guest_client: TestClient,
) -> None:
    dashboard = guest_client.get("/admin")
    users = guest_client.get("/admin/users")

    assert dashboard.status_code == 401
    assert users.status_code == 401


def test_regular_user_cannot_access_admin_pages(
    user_client: TestClient,
) -> None:
    dashboard = user_client.get("/admin")
    users = user_client.get("/admin/users")

    assert dashboard.status_code == 403
    assert users.status_code == 403


def test_admin_can_access_dashboard(
    admin_client: TestClient,
) -> None:
    response = admin_client.get("/admin")

    assert response.status_code == 200
    assert "Administration" in response.text


def test_admin_can_access_user_management(
    admin_client: TestClient,
) -> None:
    response = admin_client.get("/admin/users")

    assert response.status_code == 200
    assert "User Management" in response.text
    assert "admin@example.com" in response.text


def test_admin_can_promote_user(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    target = AuthService(SqlUserRepository(db_session)).register(
        "target@example.com",
        "StrongPassword123",
    )
    db_session.commit()

    page = admin_client.get("/admin/users")
    csrf_token = extract_csrf_token(page)

    response = admin_client.post(
        f"/admin/users/{target.id}/role",
        data={"role": "admin", "csrf_token": csrf_token},
        follow_redirects=False,
    )

    assert response.status_code == 303

    updated_user = SqlUserRepository(db_session).get_by_id(target.id)
    assert updated_user is not None
    assert updated_user.role == "admin"


def test_admin_can_deactivate_user(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    target = AuthService(SqlUserRepository(db_session)).register(
        "target@example.com",
        "StrongPassword123",
    )
    db_session.commit()

    page = admin_client.get("/admin/users")
    csrf_token = extract_csrf_token(page)

    response = admin_client.post(
        f"/admin/users/{target.id}/status",
        data={"is_active": "false", "csrf_token": csrf_token},
        follow_redirects=False,
    )

    assert response.status_code == 303

    updated_user = SqlUserRepository(db_session).get_by_id(target.id)
    assert updated_user is not None
    assert updated_user.is_active is False


def test_admin_user_update_rejects_invalid_csrf(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    target = AuthService(SqlUserRepository(db_session)).register(
        "target@example.com",
        "StrongPassword123",
    )
    db_session.commit()

    response = admin_client.post(
        f"/admin/users/{target.id}/role",
        data={"role": "admin", "csrf_token": "invalid"},
    )

    assert response.status_code == 403


def test_admin_cannot_demote_self(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    admin = SqlUserRepository(db_session).get_by_email("admin@example.com")
    assert admin is not None

    page = admin_client.get("/admin/users")
    csrf_token = extract_csrf_token(page)

    response = admin_client.post(
        f"/admin/users/{admin.id}/role",
        data={"role": "user", "csrf_token": csrf_token},
    )

    assert response.status_code == 400


class FakeProzorroSource:
    """Provides deterministic Prozorro records for synchronization route tests."""

    name = "prozorro"

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    def read(self) -> Iterator[dict[str, object]]:
        if self.fail:
            raise SourceError("Simulated Prozorro API failure.")

        yield {
            "id": "UA-TEST-0001",
            "title": "Test procurement",
            "company": "Test organization",
            "amount": 125000,
            "category": "IT",
        }


class PartiallyFailingProzorroSource:
    """Yields one procurement and then simulates an API failure."""

    name = "prozorro"

    def read(self) -> Iterator[dict[str, object]]:
        yield {
            "id": "UA-TEST-PARTIAL-0001",
            "title": "Partially imported procurement",
            "company": "Test organization",
            "amount": 125000,
            "category": "IT",
        }
        raise SourceError("Simulated failure after the first record.")


def test_guest_cannot_access_sync_page(guest_client: TestClient) -> None:
    response = guest_client.get("/admin/sync")
    assert response.status_code == 401


def test_regular_user_cannot_access_sync_page(user_client: TestClient) -> None:
    response = user_client.get("/admin/sync")
    assert response.status_code == 403


def test_admin_can_access_sync_page(admin_client: TestClient) -> None:
    response = admin_client.get("/admin/sync")

    assert response.status_code == 200
    assert "Data Synchronization" in response.text
    assert "Start synchronization" in response.text


def test_admin_can_run_prozorro_sync(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    app.dependency_overrides[get_prozorro_source] = lambda: FakeProzorroSource()

    try:
        page = admin_client.get("/admin/sync")
        csrf_token = extract_csrf_token(page)

        response = admin_client.post(
            "/admin/sync",
            data={"csrf_token": csrf_token},
        )

        assert response.status_code == 200
        assert "Synchronization Results" in response.text
        assert "New records" in response.text

        repository = SqlProcurementRepository(db_session)
        assert repository.count() == 1
        assert repository.get("UA-TEST-0001") is not None
    finally:
        app.dependency_overrides.pop(get_prozorro_source, None)


def test_prozorro_sync_is_idempotent(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    app.dependency_overrides[get_prozorro_source] = lambda: FakeProzorroSource()

    try:
        csrf_token = extract_csrf_token(admin_client.get("/admin/sync"))

        first = admin_client.post(
            "/admin/sync",
            data={"csrf_token": csrf_token},
        )
        second = admin_client.post(
            "/admin/sync",
            data={"csrf_token": csrf_token},
        )

        assert first.status_code == 200
        assert second.status_code == 200
        assert SqlProcurementRepository(db_session).count() == 1
    finally:
        app.dependency_overrides.pop(get_prozorro_source, None)


def test_prozorro_sync_rejects_invalid_csrf(
    admin_client: TestClient,
) -> None:
    response = admin_client.post(
        "/admin/sync",
        data={"csrf_token": "invalid"},
    )

    assert response.status_code == 403


def test_prozorro_sync_rolls_back_on_source_error(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    app.dependency_overrides[get_prozorro_source] = lambda: FakeProzorroSource(fail=True)

    try:
        csrf_token = extract_csrf_token(admin_client.get("/admin/sync"))

        response = admin_client.post(
            "/admin/sync",
            data={"csrf_token": csrf_token},
        )

        assert response.status_code == 502
        assert "No changes were saved" in response.text
        assert SqlProcurementRepository(db_session).count() == 0
    finally:
        app.dependency_overrides.pop(get_prozorro_source, None)


def test_prozorro_sync_rolls_back_partial_import(
    admin_client: TestClient,
    db_session: Session,
) -> None:
    """Ensures records yielded before a source failure are not committed."""
    app.dependency_overrides[get_prozorro_source] = lambda: PartiallyFailingProzorroSource()

    try:
        csrf_token = extract_csrf_token(admin_client.get("/admin/sync"))

        response = admin_client.post(
            "/admin/sync",
            data={"csrf_token": csrf_token},
        )

        assert response.status_code == 502
        assert "No changes were saved" in response.text
        assert SqlProcurementRepository(db_session).count() == 0
        assert SqlProcurementRepository(db_session).get("UA-TEST-PARTIAL-0001") is None
    finally:
        app.dependency_overrides.pop(get_prozorro_source, None)
