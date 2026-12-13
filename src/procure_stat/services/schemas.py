from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from ..domain.models import Procurement
from ..domain.text import normalize_title


class ProcurementIn(BaseModel):
    """Input validation model for procurement records with field normalization and aliases."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
    )

    id: str | None = Field(
        default=None,
        min_length=1,
        validation_alias=AliasChoices("procurement_id", "id"),
    )
    title: str = Field(min_length=1, max_length=500)
    company: str = Field(
        min_length=1,
        validation_alias=AliasChoices("company", "procuring_entity"),
    )
    amount: int | None = Field(
        default=None,
        gt=0,
        validation_alias=AliasChoices("amount", "expected_value"),
    )
    category: str = Field(default="General", min_length=1)

    @field_validator("amount", mode="before")
    @classmethod
    def unknown_amount(cls, value: object) -> object:
        """Converts the amount to a positive integer, or returns `None` if the value is missing or invalid."""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return int(value) if value > 0 else None
        if isinstance(value, str):
            cleaned = value.replace(" ", "").replace(",", ".").strip()
            try:
                val = float(cleaned)
                return int(val) if val > 0 else None
            except ValueError:
                return None  # "by agreement" / invalid rows
        return None

    @field_validator("company", "category")
    @classmethod
    def strip_spaces(cls, value: str) -> str:
        """Collapses extra whitespace in a company or category name."""
        return " ".join(value.split())

    @field_validator("title")
    @classmethod
    def process_title(cls, value: str) -> str:
        """Normalizes the title's casing and whitespace and rejects empty values."""
        cleaned = " ".join(value.split()).lower()
        if not cleaned:
            raise ValueError("Title cannot be empty after stripping")
        return cleaned

    @field_validator("title")
    @classmethod
    def normalize(cls, value: str) -> str:
        """Applies domain-level title normalization."""
        return normalize_title(value)

    def to_domain(self) -> Procurement:
        """Converts a validated input schema into an immutable `Procurement` domain model."""
        return Procurement(
            id=self.id,
            title=self.title,
            company=self.company,
            amount=self.amount,
            category=self.category,
        )
