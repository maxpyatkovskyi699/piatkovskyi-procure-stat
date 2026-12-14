from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from procure_stat.config import settings


def check_integrity(connection: sqlite3.Connection) -> bool:
    """Check whether the SQLite database passes its integrity check."""
    result = connection.execute("PRAGMA integrity_check").fetchone()
    return result is not None and result[0] == "ok"


def create_backup(source: Path, destination: Path) -> None:
    """Create and validate an SQLite database backup."""
    if not source.is_file():
        raise FileNotFoundError(f"Source database not found: {source}")

    if source.resolve() == destination.resolve():
        raise ValueError("Source and destination paths must be different.")

    destination.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}_",
        suffix=".tmp",
        dir=destination.parent,
    )
    os.close(file_descriptor)

    temporary_path = Path(temporary_name)

    try:
        source_connection = sqlite3.connect(source)
        backup_connection = sqlite3.connect(temporary_path)

        try:
            source_connection.backup(backup_connection)

            if not check_integrity(backup_connection):
                raise sqlite3.DatabaseError("The backup database failed the integrity check.")
        finally:
            backup_connection.close()
            source_connection.close()

        temporary_path.replace(destination)

    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> int:
    """Run the database backup command."""
    parser = argparse.ArgumentParser(
        description="Create a backup of the ProcureStat SQLite database."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=settings.db_path,
        help="Path to the source SQLite database.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Destination path for the backup.",
    )

    args = parser.parse_args()

    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
    destination = args.output or Path("backups") / (f"procure_stat_{timestamp}.sqlite3")

    try:
        create_backup(args.source, destination)
        print(f"Backup created successfully: {destination}")
        return 0

    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Backup failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
