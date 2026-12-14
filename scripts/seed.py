from __future__ import annotations

import argparse
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from procure_stat.adapters.persistence.db import (
    make_engine,
    make_session_maker,
    session_scope,
)
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.config import settings
from procure_stat.domain.models import Procurement

SAMPLE_DATA = [
    (
        "Office equipment",
        "Example Company A",
        25000,
        "Office equipment",
    ),
    (
        "Road maintenance",
        "Example Company B",
        150000,
        "Construction",
    ),
    (
        "Software licenses",
        "Example Company C",
        45000,
        "IT",
    ),
    (
        "Medical supplies",
        "Example Company D",
        78000,
        "Healthcare",
    ),
    (
        "School furniture",
        "Example Company E",
        32000,
        "Education",
    ),
]


def build_seed_records(count: int) -> list[Procurement]:
    """Build deterministic sample procurement records."""
    records: list[Procurement] = []

    for index in range(count):
        title, company, amount, category = SAMPLE_DATA[index % len(SAMPLE_DATA)]

        records.append(
            Procurement(
                id=f"seed-{index + 1:04d}",
                title=title,
                company=company,
                amount=amount,
                category=category,
            )
        )

    return records


def main() -> int:
    """Insert sample procurement records into the database."""
    parser = argparse.ArgumentParser(
        description="Insert sample procurement records into the database."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=settings.db_path,
        help="Path to the SQLite database.",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=5,
        help="Number of sample records to insert (default: 5).",
    )

    args = parser.parse_args()

    if args.count < 1:
        parser.error("--count must be a positive integer.")

    engine = make_engine(args.db)

    try:
        session_maker = make_session_maker(engine)
        records = build_seed_records(args.count)

        with session_scope(session_maker) as session:
            repository = SqlProcurementRepository(session)
            inserted = repository.add_many_fast(records)

        print(f"Database: {args.db}")
        print(f"Records requested: {len(records)}")
        print(f"New records inserted: {inserted}")

        return 0

    except SQLAlchemyError as exc:
        print(f"Database operation failed: {exc}")
        return 1

    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
