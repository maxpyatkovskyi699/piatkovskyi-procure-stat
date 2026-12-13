from sqlalchemy import Float, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from procure_stat.domain.models import Procurement


class Base(DeclarativeBase):
    """Base class for the project's SQLAlchemy declarative models."""


class ProcurementRow(Base):
    """ORM model for the `procurements` table used to store procurement records."""

    __tablename__ = "procurements"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    company: Mapped[str] = mapped_column(String, nullable=False)
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    category: Mapped[str | None] = mapped_column(String, nullable=True)

    @classmethod
    def from_domain(cls, item: Procurement) -> "ProcurementRow":
        """Creates a database row from a domain model."""
        return cls(
            id=item.id,
            title=item.title,
            company=item.company,
            amount=float(item.amount) if item.amount is not None else None,
            category=item.category,
        )

    def to_domain(self) -> Procurement:
        """Converts a database row into a domain model."""
        return Procurement(
            id=self.id,
            title=self.title,
            company=self.company,
            amount=int(self.amount) if self.amount is not None else None,
            category=self.category or "",
        )
