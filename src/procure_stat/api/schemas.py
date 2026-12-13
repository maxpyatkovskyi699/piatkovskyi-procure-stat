from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from procure_stat.domain.text import normalize_title
from procure_stat.services.read_models import ProcurementRecord


def _clean_spaces(value: str) -> str:
    """Прибирає зайві пробіли по краях та всередині рядка."""
    return " ".join(value.strip().split())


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

    title: str = Field(min_length=1, max_length=500)
    company: str = Field(default="Невідомо", min_length=1)
    amount: float | None = Field(default=None, gt=0)
    category: str = Field(default="Загальне", min_length=1)

    @field_validator("title")
    @classmethod
    def normalize_title_field(cls, value: str) -> str:
        """Очищає, нормалізує заголовок і відхиляє порожнє значення."""
        cleaned = _clean_spaces(value)
        normalized = normalize_title(cleaned).strip()
        if not normalized:
            raise ValueError("Title cannot be empty")
        return normalized

    @field_validator("company", "category")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        """Очищає пробіли в обов'язковому текстовому полі й перевіряє, що воно не порожнє."""
        cleaned = _clean_spaces(value)
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned
