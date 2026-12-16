from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class ProcurementRecord:
    """Read model for procurement records and API responses, including the storage identifier."""

    id: str
    title: str
    company: str | None = None
    amount: Decimal | float | None = None
    category: str | None = None


@dataclass(frozen=True, slots=True)
class UserRecord:
    """Internal read model for a registered user account."""

    id: str
    email: str
    password_hash: str
    role: str
    is_active: bool
    created_at: datetime
