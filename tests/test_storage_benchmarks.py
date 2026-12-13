import time
from pathlib import Path

from sqlalchemy import text

from procure_stat.adapters.persistence.db import make_engine, make_session_maker, session_scope
from procure_stat.adapters.persistence.models import Base
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.domain.models import Procurement


def test_experiment_1_indexes_and_selectivity(tmp_path: Path) -> None:
    """Experiment 1: Impact of indexes and selectivity (company vs. category)."""
    db_file = tmp_path / "benchmark_index.db"
    engine = make_engine(db_file)
    Base.metadata.create_all(engine)
    factory = make_session_maker(engine)

    # 1. Populate the database with test data (amount > 0 to avoid ValueError).
    with session_scope(factory) as session:
        repo = SqlProcurementRepository(session)
        items = [
            Procurement(
                id=f"proc-{i}",
                title=f"Procurement {i}",
                company=f"Company {i % 50}",  # High selectivity (50 unique values).
                amount=float((i + 1) * 10),  # Amount is guaranteed to be > 0.
                category="Construction"
                if i % 2 == 0
                else "Healthcare",  # Low selectivity (2 values).
            )
            for i in range(5000)
        ]
        repo.add_many(items)

    print("\n--- EXPERIMENT 1: Impact of Indexes ---")

    with factory() as session:
        # A. Test high selectivity (company) WITHOUT an index.
        start = time.perf_counter()
        session.execute(
            text("SELECT * FROM procurements WHERE company = :val"),
            {"val": "Company 10"},
        ).fetchall()
        duration_no_idx = (time.perf_counter() - start) * 1000

        plan_no_idx = session.execute(
            text("EXPLAIN QUERY PLAN SELECT * FROM procurements WHERE company = :val"),
            {"val": "Company 10"},
        ).fetchall()

        print(
            f"[Company WITHOUT index] Time: {duration_no_idx:.3f} ms | "
            f"Plan: {plan_no_idx[0].detail}"
        )

        # Create an index for the high-selectivity column.
        session.execute(text("CREATE INDEX idx_company ON procurements(company);"))
        session.commit()

        # B. Test high selectivity (company) WITH an index.
        start = time.perf_counter()
        session.execute(
            text("SELECT * FROM procurements WHERE company = :val"),
            {"val": "Company 10"},
        ).fetchall()
        duration_idx = (time.perf_counter() - start) * 1000

        plan_idx = session.execute(
            text("EXPLAIN QUERY PLAN SELECT * FROM procurements WHERE company = :val"),
            {"val": "Company 10"},
        ).fetchall()

        print(f"[Company WITH index] Time: {duration_idx:.3f} ms | Plan: {plan_idx[0].detail}")

    engine.dispose()


def test_experiment_2_transaction_boundaries(tmp_path: Path) -> None:
    """Experiment 2: Impact of transaction boundaries (per-row commit vs. a single final commit)."""
    db_file = tmp_path / "benchmark_tx.db"
    engine = make_engine(db_file)
    Base.metadata.create_all(engine)
    factory = make_session_maker(engine)

    items = [
        Procurement(
            id=f"tx-{i}",
            title=f"Transaction Test {i}",
            company="Test Company",
            amount=100.0,
            category="Testing",
        )
        for i in range(1000)
    ]

    print("\n--- EXPERIMENT 2: Impact of Transaction Boundaries (1000 Records) ---")

    # A. Insert each record separately and commit after every insert.
    start = time.perf_counter()
    for item in items:
        with session_scope(factory) as session:
            repo = SqlProcurementRepository(session)
            repo.add_many([item])
    duration_each = time.perf_counter() - start
    print(f"Commit AFTER EACH record: {duration_each:.3f} sec")

    # Clear the table to ensure a clean experiment.
    with factory() as session:
        session.execute(text("DELETE FROM procurements;"))
        session.commit()

    # B. Insert all records within a single transaction (as the repository does).
    start = time.perf_counter()
    with session_scope(factory) as session:
        repo = SqlProcurementRepository(session)
        repo.add_many(items)
    duration_batch = time.perf_counter() - start
    print(f"WITH ONE final commit for the entire batch: {duration_batch:.3f} sec")
    print(f"Performance improvement: {duration_each / duration_batch:.1f}x faster!")

    engine.dispose()
