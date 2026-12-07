from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from procure_stat.services.read_models import ProcurementRecord


class ProcurementOut(BaseModel):
    """Закупівля у відповіді API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company: str | None = None
    amount: float | None = None
    category: str | None = None

    @classmethod
    def of(cls, record: ProcurementRecord) -> ProcurementOut:
        """Будує схему відповіді з моделі читання сховища."""
        return cls.model_validate(record)


class ProcurementListOut(BaseModel):
    """Пагінований список закупівель разом із загальною кількістю збігів."""

    items: list[ProcurementOut]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class ProcurementCreateIn(BaseModel):
    """Дані, які клієнт має право надіслати для створення запису."""

    title: str = Field(min_length=1)
    company: str | None = None
    amount: float | None = Field(default=None, ge=0)
    category: str | None = None
