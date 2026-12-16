from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from procure_stat.adapters.persistence.models import Base
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.app import app
from procure_stat.domain.models import Procurement
from procure_stat.interfaces.api.deps import get_repository


@pytest.fixture()
def sqlite_engine() -> Generator[Any, None, None]:
    """Creates an isolated in-memory SQLite database with StaticPool for API unit and integration tests."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def db_session(sqlite_engine: Any) -> Generator[Session, None, None]:
    """Creates a session connected to the test database."""
    session_factory = sessionmaker(bind=sqlite_engine, expire_on_commit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Creates a FastAPI TestClient with the repository overridden to use the test session."""
    repo = SqlProcurementRepository(db_session)

    def _override_repo() -> SqlProcurementRepository:
        return repo

    app.dependency_overrides[get_repository] = _override_repo
    try:
        with TestClient(app, base_url="https://testserver") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def seeded_client(client: TestClient, db_session: Session) -> TestClient:
    """Creates a client populated with test procurements for filtering, pagination, and statistics."""
    items = [
        Procurement(
            id="proc-001",
            title="server rack x1",
            company="TechSupply",
            amount=10_000,
            category="IT",
        ),
        Procurement(
            id="proc-002",
            title="network switch pro",
            company="TechSupply",
            amount=25_000,
            category="IT",
        ),
        Procurement(
            id="proc-003",
            title="office chairs set",
            company="OfficePro",
            amount=15_000,
            category="Furniture",
        ),
        Procurement(
            id="proc-004",
            title="conference desk",
            company="OfficePro",
            amount=50_000,
            category="Furniture",
        ),
        Procurement(
            id="proc-005",
            title="diesel generator",
            company="GridPower",
            amount=120_000,
            category="Energy",
        ),
    ]
    repo = SqlProcurementRepository(db_session)
    repo.add_many(items)
    db_session.commit()
    return client


@pytest.fixture()
def real_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    db_path = tmp_path / "real_procure_stat.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    monkeypatch.setattr(
        "procure_stat.interfaces.api.deps.get_session_maker", lambda: session_factory
    )
    try:
        with TestClient(app, base_url="https://testserver") as test_client:
            yield test_client
    finally:
        engine.dispose()
