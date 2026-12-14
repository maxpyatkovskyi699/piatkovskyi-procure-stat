from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from pathlib import Path

from procure_stat.config import settings


def check_integrity(connection: sqlite3.Connection) -> bool:
    """Check whether the SQLite database passes its integrity check."""
    result = connection.execute("PRAGMA integrity_check").fetchone()
    return result is not None and result[0] == "ok"


def restore_backup(
    backup_path: Path,
    target_path: Path,
    force: bool = False,
) -> None:
    """Restore a database from a validated SQLite backup."""
    if not backup_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    if backup_path.resolve() == target_path.resolve():
        raise ValueError("Backup and target paths must be different.")

    if target_path.exists() and not force:
        raise FileExistsError(
            f"Target database already exists: {target_path}. Use --force to overwrite it."
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target_path.stem}_",
        suffix=".tmp",
        dir=target_path.parent,
    )
    os.close(file_descriptor)

    temporary_path = Path(temporary_name)

    try:
        backup_connection = sqlite3.connect(backup_path)
        restored_connection = sqlite3.connect(temporary_path)

        try:
            if not check_integrity(backup_connection):
                raise sqlite3.DatabaseError("The source backup failed the integrity check.")

            backup_connection.backup(restored_connection)

            if not check_integrity(restored_connection):
                raise sqlite3.DatabaseError("The restored database failed the integrity check.")
        finally:
            restored_connection.close()
            backup_connection.close()

        temporary_path.replace(target_path)

    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> int:
    """Run the database restore command."""
    parser = argparse.ArgumentParser(
        description="Restore the ProcureStat database from a SQLite backup."
    )
    parser.add_argument(
        "--backup",
        type=Path,
        required=True,
        help="Path to the SQLite backup file.",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=settings.db_path,
        help="Path to the target SQLite database.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting an existing target database.",
    )

    args = parser.parse_args()

    try:
        restore_backup(
            backup_path=args.backup,
            target_path=args.target,
            force=args.force,
        )
        print(f"Database restored successfully: {args.target}")
        return 0

    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Restore failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
