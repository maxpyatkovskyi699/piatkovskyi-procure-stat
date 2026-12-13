from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from procure_stat.adapters.persistence.db import (
    make_engine,
    make_session_maker,
    session_scope,
)
from procure_stat.adapters.persistence.models import Base
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.domain.models import Procurement


def test_empty_repository(session: Session) -> None:
    """Checks a newly created repository: it is empty and contains zero records."""
    repo = SqlProcurementRepository(session)
    assert repo.count() == 0
    assert repo.average_amount() == 0.0
    assert repo.top_companies() == []


def test_add_and_idempotency(session: Session) -> None:
    """Inserts procurements and repeats the insertion (idempotency: no additional rows)."""
    repo = SqlProcurementRepository(session)

    item = Procurement(
        id="proc-1",
        title="Paper procurement",
        company="Office Service LLC",
        amount=1500.0,
        category="Office supplies",
    )

    # First insertion
    written_first = repo.add_many([item])
    assert written_first == 1
    assert repo.count() == 1

    # Reinsert the same item (using merge in the repository)
    written_second = repo.add_many([item])
    assert written_second == 1
    assert repo.count() == 1  # No new rows were created because the IDs matched


def test_duplicate_within_same_batch(session: Session) -> None:
    """Duplicate identifier within a single batch."""
    repo = SqlProcurementRepository(session)

    items = [
        Procurement(id="proc-1", title="First", company="Company A", amount=100.0, category="X"),
        Procurement(
            id="proc-1", title="Duplicate", company="Company A", amount=100.0, category="X"
        ),
    ]

    repo.add_many(items)
    # The merge method processes them sequentially within a single transaction without failing
    assert repo.count() == 1


def test_same_title_different_company(session: Session) -> None:
    """The same procurement title from another company represents a separate unique record."""
    repo = SqlProcurementRepository(session)

    items = [
        Procurement(
            id="proc-1",
            title="Road repairs",
            company="Company A",
            amount=50000.0,
            category="Construction",
        ),
        Procurement(
            id="proc-2",
            title="Road repairs",
            company="Company B",
            amount=70000.0,
            category="Construction",
        ),
    ]

    repo.add_many(items)
    assert repo.count() == 2


def test_aggregates_with_null_amounts(session: Session) -> None:
    """Calculates the average amount while accounting for possible NULL (None) values."""
    repo = SqlProcurementRepository(session)

    items = [
        Procurement(
            id="proc-1",
            title="Procurement A",
            company="Company A",
            amount=100.0,
            category="X",
        ),
        Procurement(
            id="proc-2",
            title="Procurement B",
            company="Company B",
            amount=None,
            category="X",
        ),  # amount is None
        Procurement(
            id="proc-3",
            title="Procurement C",
            company="Company A",
            amount=300.0,
            category="X",
        ),
    ]

    repo.add_many(items)
    assert repo.count() == 3

    # The average is calculated only from records where amount is not NULL: (100 + 300) / 2 = 200.0
    assert repo.average_amount() == 200.0


def test_failed_transaction_rolls_everything_back(tmp_path: Path) -> None:
    """An error during a transaction must not leave partially inserted records (rollback)."""
    db_file = tmp_path / "rollback.db"
    engine = make_engine(db_file)
    Base.metadata.create_all(engine)
    factory = make_session_maker(engine)

    item = Procurement(
        id="proc-rollback",
        title="Test",
        company="Test",
        amount=500.0,
        category="Test",
    )

    # Simulate an error during the transaction
    with (
        pytest.raises(RuntimeError, match="something went wrong"),
        session_scope(factory) as session,
    ):
        repo = SqlProcurementRepository(session)
        repo.add_many([item])
        raise RuntimeError("something went wrong already after recording")

    # Verify that the database remains completely empty after the transaction rollback
    with session_scope(factory) as session:
        repo = SqlProcurementRepository(session)
        assert repo.count() == 0

    engine.dispose()
