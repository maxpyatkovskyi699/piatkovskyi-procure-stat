from __future__ import annotations

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from procure_stat.adapters.persistence.models import Base
from procure_stat.adapters.persistence.repository import SqlProcurementRepository
from procure_stat.domain.models import Procurement


@pytest.fixture()
def repo() -> Generator[SqlProcurementRepository, None, None]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    session: Session = session_factory()
    try:
        yield SqlProcurementRepository(session, batch_size=2)
    finally:
        session.close()
        engine.dispose()


def _make_item(
    *,
    item_id: str | None,
    title: str,
    company: str,
    amount: float | None,
    category: str,
) -> Procurement:
    return Procurement(
        id=item_id,
        title=title,
        company=company,
        amount=amount,
        category=category,
    )


def test_repository_add_many_and_queries(repo: SqlProcurementRepository) -> None:
    items = [
        _make_item(item_id="p-1", title="T1", company="Alpha", amount=100.0, category="IT"),
        _make_item(item_id="p-2", title="T2", company="Alpha", amount=300.0, category="IT"),
        _make_item(item_id="p-3", title="T3", company="Beta", amount=200.0, category="Goods"),
        _make_item(item_id="p-2", title="T2-dup", company="Alpha", amount=300.0, category="IT"),
    ]

    written = repo.add_many(items)
    assert written == 4
    assert repo.count() == 3
    assert len(repo.by_company("Alpha")) == 2
    assert len(repo.by_category("Goods")) == 1
    assert repo.top_companies(limit=2)[0] == ("Alpha", 2)
    assert repo.average_amount() == pytest.approx(200.0)


def test_repository_add_many_fast_and_deterministic_id(
    repo: SqlProcurementRepository,
) -> None:
    without_id_1 = _make_item(
        item_id=None, title="Server", company="Omega", amount=500.0, category="IT"
    )
    without_id_2 = _make_item(
        item_id=None, title="Server", company="Omega", amount=500.0, category="IT"
    )
    other = _make_item(
        item_id="p-10", title="Paper", company="Omega", amount=100.0, category="Office"
    )

    repo.add_many_fast([without_id_1, without_id_2, other])
    assert repo.count() == 2


def test_search_procurement_title_case_insensitive_and_partial(
    repo: SqlProcurementRepository,
) -> None:
    repo.add_many(
        [
            _make_item(
                item_id="p-1",
                title="Repair of the School Building",
                company="Alpha",
                amount=100.0,
                category="Construction",
            ),
            _make_item(
                item_id="p-2",
                title="Purchase of Office Equipment",
                company="Beta",
                amount=200.0,
                category="Goods",
            ),
        ]
    )

    results = repo.search(procurement="school repair")

    assert len(results) == 1
    assert results[0].id == "p-1"


def test_search_company_and_category_partial_case_insensitive(
    repo: SqlProcurementRepository,
) -> None:
    repo.add_many(
        [
            _make_item(
                item_id="p-1",
                title="Procurement One",
                company="Odesa City Council",
                amount=100.0,
                category="Software Development",
            ),
            _make_item(
                item_id="p-2",
                title="Procurement Two",
                company="Kyiv City Council",
                amount=200.0,
                category="Construction",
            ),
        ]
    )

    company_results = repo.search(company="ODESA council")
    category_results = repo.search(category="soft")

    assert [item.id for item in company_results] == ["p-1"]
    assert [item.id for item in category_results] == ["p-1"]


def test_search_combines_text_filters_and_count(
    repo: SqlProcurementRepository,
) -> None:
    repo.add_many(
        [
            _make_item(
                item_id="p-1",
                title="School Building Repair",
                company="Odesa City Council",
                amount=100.0,
                category="Construction",
            ),
            _make_item(
                item_id="p-2",
                title="School Building Repair",
                company="Kyiv City Council",
                amount=100.0,
                category="Construction",
            ),
            _make_item(
                item_id="p-3",
                title="School Building Repair",
                company="Odesa City Council",
                amount=100.0,
                category="Education",
            ),
        ]
    )

    results = repo.search(
        procurement="school repair",
        company="odesa",
        category="construct",
    )

    assert [item.id for item in results] == ["p-1"]
    assert (
        repo.count_matching(
            procurement="school repair",
            company="odesa",
            category="construct",
        )
        == 1
    )


def test_search_sorts_by_title_ascending_and_descending(
    repo: SqlProcurementRepository,
) -> None:
    repo.add_many(
        [
            _make_item(
                item_id="p-1",
                title="Zebra procurement",
                company="Alpha",
                amount=100.0,
                category="IT",
            ),
            _make_item(
                item_id="p-2",
                title="Apple procurement",
                company="Beta",
                amount=200.0,
                category="IT",
            ),
            _make_item(
                item_id="p-3",
                title="Middle procurement",
                company="Gamma",
                amount=300.0,
                category="IT",
            ),
        ]
    )

    ascending = repo.search(sort_by="title", sort_order="asc")
    descending = repo.search(sort_by="title", sort_order="desc")

    assert [item.title for item in ascending] == [
        "Apple procurement",
        "Middle procurement",
        "Zebra procurement",
    ]
    assert [item.title for item in descending] == [
        "Zebra procurement",
        "Middle procurement",
        "Apple procurement",
    ]
