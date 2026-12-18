from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
from typing import Annotated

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
    return Settings()


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    settings = get_settings()
    database = settings.database_url or settings.db_path
    engine = make_engine(database)
    Base.metadata.create_all(engine)
    return engine


@lru_cache(maxsize=1)
def get_session_maker() -> sessionmaker[Session]:
    return make_session_maker(get_engine())


def get_session() -> Generator[Session, None, None]:
    session = get_session_maker()()

    try:
        yield session
    finally:
        session.close()


def get_repository(
    session: Annotated[Session, Depends(get_session)],
) -> ProcurementRepository:
    return SqlProcurementRepository(session)


SessionDep = Annotated[Session, Depends(get_session)]
RepositoryDep = Annotated[ProcurementRepository, Depends(get_repository)]
