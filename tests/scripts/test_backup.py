from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import insert

from procure_stat.adapters.persistence.db import make_engine
from procure_stat.adapters.persistence.models import Base, ProcurementRow
from scripts.backup import check_integrity, create_backup


@pytest.fixture
def source_database(tmp_path: Path) -> Path:
    database = tmp_path / "source.sqlite3"
    engine = make_engine(database)

    try:
        Base.metadata.create_all(engine)

        with engine.begin() as connection:
            connection.execute(
                insert(ProcurementRow),
                [
                    {
                        "id": "test-001",
                        "title": "Test procurement",
                        "company": "Test company",
                        "amount": 1000,
                        "category": "IT",
                    }
                ],
            )
    finally:
        engine.dispose()

    return database


def test_create_backup_copies_database(
    source_database: Path,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "backups" / "backup.sqlite3"

    create_backup(source_database, destination)

    assert destination.is_file()

    with sqlite3.connect(destination) as connection:
        assert check_integrity(connection)

        count = connection.execute("SELECT COUNT(*) FROM procurements").fetchone()

    assert count is not None
    assert count[0] == 1


def test_create_backup_rejects_missing_source(
    tmp_path: Path,
) -> None:
    source = tmp_path / "missing.sqlite3"
    destination = tmp_path / "backup.sqlite3"

    with pytest.raises(FileNotFoundError):
        create_backup(source, destination)


def test_create_backup_rejects_same_paths(
    source_database: Path,
) -> None:
    with pytest.raises(ValueError, match="different"):
        create_backup(source_database, source_database)
