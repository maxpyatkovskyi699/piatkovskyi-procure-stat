from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select

from procure_stat.adapters.persistence.db import make_engine, make_session_maker
from procure_stat.adapters.persistence.models import Base, ProcurementRow
from scripts.seed import build_seed_records, main


def create_database(path: Path) -> None:
    engine = make_engine(path)
    try:
        Base.metadata.create_all(engine)
    finally:
        engine.dispose()


def get_record_count(path: Path) -> int:
    engine = make_engine(path)
    try:
        session_maker = make_session_maker(engine)
        with session_maker() as session:
            return session.scalar(select(func.count()).select_from(ProcurementRow)) or 0
    finally:
        engine.dispose()


def test_build_seed_records_returns_requested_count() -> None:
    records = build_seed_records(7)

    assert len(records) == 7
    assert all(record.id is not None for record in records)
    assert len({record.id for record in records}) == 7


def test_seed_main_inserts_records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path / "test.sqlite3"
    create_database(database)

    monkeypatch.setattr(
        sys,
        "argv",
        ["seed.py", "--db", str(database), "--count", "3"],
    )

    assert main() == 0
    assert get_record_count(database) == 3


def test_seed_main_is_idempotent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path / "test.sqlite3"
    create_database(database)

    monkeypatch.setattr(
        sys,
        "argv",
        ["seed.py", "--db", str(database), "--count", "5"],
    )

    assert main() == 0
    assert main() == 0
    assert get_record_count(database) == 5


def test_seed_main_rejects_non_positive_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["seed.py", "--count", "0"],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 2
