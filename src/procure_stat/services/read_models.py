from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class ProcurementRecord:
    """Модель запису закупівлі для читання та відповідей API (з ідентифікатором сховища)."""

    id: int
    title: str
    company: str | None = None
    amount: Decimal | float | None = None
    category: str | None = None
