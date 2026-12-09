from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from fastapi import Depends
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from procure_stat.config import Settings
from procure_stat.services.ports import ProcurementRepository
from procure_stat.storage.db import make_engine, make_session_maker
from procure_stat.storage.models import Base
from procure_stat.storage.repository import SqlProcurementRepository


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Повертає закешовані налаштування застосунку."""
    return Settings()


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Двигун бази – один на процес: він тримає пул зʼєднань."""
    engine = make_engine(get_settings().db_path)
    Base.metadata.create_all(engine)
    return engine


@lru_cache(maxsize=1)
def get_session_maker() -> sessionmaker[Session]:
    """Фабрика сесій поверх закешованого рушія."""
    return make_session_maker(get_engine())


def get_session() -> Generator[Session, None, None]:
    """Віддає сесію на запит і закриває її після завершення."""
    session = get_session_maker()()
    try:
        yield session
    finally:
        session.close()


SessionDep = Depends(get_session)


def get_repository(session: Session = SessionDep) -> ProcurementRepository:
    """Повертає репозиторій закупівель для поточного запиту."""
    return SqlProcurementRepository(session)
