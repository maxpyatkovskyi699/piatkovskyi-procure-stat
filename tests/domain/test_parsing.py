from typing import Any

import pytest

from procure_stat.domain.parsing import normalize_title, parse_amount, to_procurement


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("  Gasoline   Procurement  ", "gasoline procurement"),
        ("Test Title", "test title"),
        ("", None),
        (None, None),
        ("   ", None),
    ],
)
def test_normalize_title(raw: str | None, expected: str | None) -> None:
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        (100, 100),
        (100.5, 100),
        ("1500", 1500),
        (b"200", 200),
        ("invalid", None),
        (None, None),
        ([1, 2], None),  # Unsupported type.
    ],
)
def test_parse_amount(raw: object, expected: int | None) -> None:
    assert parse_amount(raw) == expected


def test_to_procurement_valid() -> None:
    row = {
        "id": "12345",
        "title": "  Test Procurement  ",
        "company": "Acme Corporation",
        "amount": "5000",
        "category": "Equipment",
    }
    proc = to_procurement(row)
    assert proc is not None
    assert proc.id == "12345"
    assert proc.title == "test procurement"
    assert proc.company == "Acme Corporation"
    assert proc.amount == 5000
    assert proc.category == "Equipment"


def test_to_procurement_with_tender_id_alias() -> None:
    # Validate the alternative tenderID key.
    row = {
        "tenderID": "UA-2026-01",
        "title": "Paper Procurement",
        "company": "John Smith",
        "category": "Office Supplies",
    }
    proc = to_procurement(row)
    assert proc is not None
    assert proc.id == "UA-2026-01"


@pytest.mark.parametrize(
    "row",
    [
        {},  # Empty dictionary.
        {"title": "Test", "company": "Company"},  # Missing ID.
        {"id": "1", "company": "Company"},  # Missing title.
        {"id": "1", "title": "Test"},  # Missing company.
    ],
)
def test_to_procurement_missing_required_fields(
    row: dict[str, Any] | dict[str, str],
) -> None:
    assert to_procurement(row) is None
