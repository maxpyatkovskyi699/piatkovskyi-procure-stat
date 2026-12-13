from typing import Any

from .models import Procurement


def normalize_title(raw: str | None) -> str | None:
    """Pure function for normalizing a procurement title."""
    if not raw:
        return None
    normalized = " ".join(raw.strip().lower().split())
    return normalized if normalized else None


def parse_amount(raw: object) -> int | None:
    """Pure function for parsing a procurement amount.

    Returns None if the amount is missing or is not numeric.
    """
    if raw is None:
        return None

    # Narrow the `raw` type before calling `int()`
    if isinstance(raw, (int, float)):
        return int(raw)

    if isinstance(raw, (str, bytes)):
        try:
            return int(raw)
        except ValueError:
            return None

    return None


def to_procurement(row: dict[str, Any]) -> Procurement | None:
    """Converts a raw record dictionary into a `Procurement` instance, or returns `None` if required fields are missing."""
    # Get the ID (if present in the JSON); otherwise, convert any numeric or string value to a string
    tender_id = str(row.get("id") or row.get("tenderID") or "").strip()
    title = str(row.get("title") or "").strip().lower()
    company = str(row.get("company") or "").strip()
    category = str(row.get("category") or "").strip()

    # Mandatory fields for validity
    if not tender_id or not title or not company:
        return None

    amount = parse_amount(row.get("amount"))

    return Procurement(
        id=tender_id,
        title=title,
        company=company,
        amount=amount,
        category=category,
    )
