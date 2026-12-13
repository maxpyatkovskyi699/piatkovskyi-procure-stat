from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from fastapi import Depends
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from procure_stat.adapters.persistence.db import make_engine, make_session_maker
from procure_stat.adapters.persistence.models import Base
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.config import Settings
from procure_stat.domain.ports import ProcurementRepository


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Returns the cached application settings."""
    return Settings()


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """A single database engine is used per process and maintains the connection pool."""
    engine = make_engine(get_settings().db_path)
    Base.metadata.create_all(engine)
    return engine


@lru_cache(maxsize=1)
def get_session_maker() -> sessionmaker[Session]:
    """Creates a session factory using the cached engine."""
    return make_session_maker(get_engine())


def get_session() -> Generator[Session, None, None]:
    """Provides a database session for a request and closes it when the request is complete."""
    session = get_session_maker()()
    try:
        yield session
    finally:
        session.close()


SessionDep = Depends(get_session)


def get_repository(session: Session = SessionDep) -> ProcurementRepository:
    """Returns the procurement repository for the current request."""
    return SqlProcurementRepository(session)
