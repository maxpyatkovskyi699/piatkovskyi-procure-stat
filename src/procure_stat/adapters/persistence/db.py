from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, cast

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker


def make_engine(path: Path | str, echo: bool = False) -> Engine:
    """Creates a SQLAlchemy Engine for SQLite with foreign keys enabled and cross-thread access."""
    path_str = str(path)
    url = (
        "sqlite:///:memory:" if path_str == ":memory:" else f"sqlite:///{Path(path_str).as_posix()}"
    )

    engine = create_engine(
        url,
        echo=echo,
        future=True,
        connect_args={"check_same_thread": False},
    )

    def _enable_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    listener = cast(Any, event.listens_for(engine, "connect"))
    listener(_enable_foreign_keys)

    return engine


def make_session_maker(engine: Engine) -> sessionmaker[Session]:
    """Creates a session factory on top of the database engine."""
    return sessionmaker(bind=engine, class_=Session, expire_on_commit=False)


@contextmanager
def session_scope(session_maker: sessionmaker[Session]) -> Iterator[Session]:
    """Context manager for safe session management (commit / rollback)."""
    session = session_maker()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
