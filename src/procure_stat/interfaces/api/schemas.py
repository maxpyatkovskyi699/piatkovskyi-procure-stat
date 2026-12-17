from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from procure_stat.domain.read_models import ProcurementRecord
from procure_stat.domain.text import normalize_title


def _clean_spaces(value: str) -> str:
    """Removes leading, trailing, and redundant internal whitespace."""
    return " ".join(value.strip().split())


class ProblemDetails(BaseModel):
    """Standardized API error response based on RFC 9457."""

    type: str = Field(
        description="Stable identifier of the error category.",
    )
    title: str = Field(
        description="Short human-readable summary of the error.",
    )
    status: int = Field(
        ge=400,
        le=599,
        description="HTTP status code.",
    )
    detail: str = Field(
        description="Human-readable explanation specific to this occurrence.",
    )
    errors: list[dict[str, Any]] | None = Field(
        default=None,
        description="Additional validation error details.",
    )


class ProcurementOut(BaseModel):
    """Procurement data in an API response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company: str | None = None
    amount: float | None = None
    category: str | None = None

    @classmethod
    def of(cls, record: ProcurementRecord) -> ProcurementOut:
        """Builds an API response schema from a storage read model."""
        return cls.model_validate(record)


class ProcurementListOut(BaseModel):
    """Paginated list of procurements together with the total number of matching records."""

    items: list[ProcurementOut]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class ProcurementCreateIn(BaseModel):
    """Data that a client is allowed to submit when creating a record."""

    title: str = Field(min_length=1, max_length=500)
    company: str = Field(default="Unknown", min_length=1)
    amount: float | None = Field(default=None, gt=0)
    category: str = Field(default="General", min_length=1)

    @field_validator("title")
    @classmethod
    def normalize_title_field(cls, value: str) -> str:
        """Cleans and normalizes the title, rejecting empty values."""
        cleaned = _clean_spaces(value)
        normalized = normalize_title(cleaned).strip()
        if not normalized:
            raise ValueError("Title cannot be empty")
        return normalized

    @field_validator("company", "category")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        """Normalizes whitespace in a required text field and ensures that it is not empty."""
        cleaned = _clean_spaces(value)
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned
