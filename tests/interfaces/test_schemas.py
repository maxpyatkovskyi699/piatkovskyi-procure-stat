import pytest

from procure_stat.services.schemas import ProcurementIn


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("496530", 496530),
        (496530, 496530),
        ("not specified", None),
        (None, None),
    ],
)
def test_amount_is_parsed(raw: float | str | None, expected: int | None) -> None:
    """Checks that the procurement amount is correctly parsed from different data types."""
    schema = ProcurementIn.model_validate(
        {
            "id": "UA-1",
            "title": "Repair",
            "company": "Ukrzaliznytsia",
            "amount": raw,
            "category": "Construction",
        }
    )
    assert schema.amount == expected
