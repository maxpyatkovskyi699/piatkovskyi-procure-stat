from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import insert

from procure_stat.adapters.persistence.db import make_engine
from procure_stat.adapters.persistence.models import Base, ProcurementRow
from scripts.backup import create_backup
from scripts.restore import restore_backup


@pytest.fixture
def backup_database(tmp_path: Path) -> Path:
    source = tmp_path / "source.sqlite3"
    backup = tmp_path / "backup.sqlite3"

    engine = make_engine(source)
    try:
        Base.metadata.create_all(engine)

        with engine.begin() as connection:
            connection.execute(
                insert(ProcurementRow),
                [
                    {
                        "id": "restore-001",
                        "title": "Restored procurement",
                        "company": "Example company",
                        "amount": 5000,
                        "category": "IT",
                    }
                ],
            )
    finally:
        engine.dispose()

    create_backup(source, backup)
    return backup


def get_record_count(database: Path) -> int:
    connection = sqlite3.connect(database)
    try:
        result = connection.execute("SELECT COUNT(*) FROM procurements").fetchone()
    finally:
        connection.close()

    assert result is not None
    return int(result[0])


def test_restore_backup_restores_database(
    backup_database: Path,
    tmp_path: Path,
) -> None:
    target = tmp_path / "restored.sqlite3"

    restore_backup(backup_database, target)

    assert target.is_file()
    assert get_record_count(target) == 1


def test_restore_backup_refuses_to_overwrite_existing_file(
    backup_database: Path,
    tmp_path: Path,
) -> None:
    target = tmp_path / "existing.sqlite3"
    target.write_bytes(b"existing data")

    with pytest.raises(FileExistsError):
        restore_backup(backup_database, target)

    assert target.read_bytes() == b"existing data"


def test_restore_backup_overwrites_with_force(
    backup_database: Path,
    tmp_path: Path,
) -> None:
    target = tmp_path / "existing.sqlite3"
    target.write_bytes(b"old data")

    restore_backup(backup_database, target, force=True)

    assert get_record_count(target) == 1


def test_restore_backup_rejects_missing_backup(
    tmp_path: Path,
) -> None:
    backup = tmp_path / "missing.sqlite3"
    target = tmp_path / "restored.sqlite3"

    with pytest.raises(FileNotFoundError):
        restore_backup(backup, target)


def test_restore_backup_rejects_corrupted_backup(
    tmp_path: Path,
) -> None:
    backup = tmp_path / "corrupted.sqlite3"
    target = tmp_path / "restored.sqlite3"
    backup.write_bytes(b"this is not a SQLite database")

    with pytest.raises(sqlite3.DatabaseError):
        restore_backup(backup, target)

    assert not target.exists()
