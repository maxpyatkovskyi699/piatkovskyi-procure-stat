from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from procure_stat.domain.models import Procurement


def make(**overrides: Any) -> Procurement:
    """Constructs a valid procurement, replacing only the necessary fields."""
    data: dict[str, Any] = {
        "id": "UA-100",
        "title": "Major building renovation",
        "company": "Ukrzaliznytsia JSC",
        "amount": 496530,
        "category": "Construction",
    }
    data.update(overrides)
    return Procurement(**data)


@pytest.mark.parametrize(
    "overrides",
    [
        {"id": " "},
        {"title": " "},
        {"company": ""},
        {"category": "   "},
        {"amount": 0},
        {"amount": -500},
    ],
)
def test_invalid_procurement_rejected(overrides: dict[str, Any]) -> None:
    """Checks that invalid procurement parameters are rejected."""
    with pytest.raises(ValueError):
        make(**overrides)


def test_frozen_model_is_hashable() -> None:
    a = Procurement("UA-1", "Laptops", "Vector LLC", 100, "IT")
    b = Procurement("UA-1", "Laptops", "Vector LLC", 100, "IT")

    # Checks hashability and equality of identical objects in a set
    assert len({a, b}) == 1


def test_valid_procurement_creation() -> None:
    """Checks valid object creation and the behavior of its properties."""
    p = make(id="UA-100")
    assert p.key == "UA-100"


def test_frozen_model_is_immutable() -> None:
    """Checks that the model is immutable (frozen) and modifying a field raises an error."""
    p = make()
    with pytest.raises(FrozenInstanceError):
        p.title = "New title"  # type: ignore[misc]


def test_procurement_set_deduplication() -> None:
    """Checks that two identical procurements are treated as one in a set (deduplication)."""
    a = make()
    b = make()
    assert len({a, b}) == 1


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (None, False),
        (500_000, False),
        (999_999, False),
        (1_000_000, True),
        (5_000_000, True),
    ],
)
def test_is_high_value(amount: int | None, expected: bool) -> None:
    """Checks the business logic for identifying high-value procurements."""
    assert make(amount=amount).is_high_value is expected
