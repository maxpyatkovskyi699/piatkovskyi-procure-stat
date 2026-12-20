from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    true,
)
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

    __table_args__ = (
        Index("ix_procurements_company", "company"),
        Index("ix_procurements_category", "category"),
        Index(
            "ix_procurements_amount_id",
            amount.desc(),
            id.asc(),
        ),
    )

    @classmethod
    def from_domain(cls, item: Procurement) -> ProcurementRow:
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


class UserRow(Base):
    """ORM model for registered ProcureStat users."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class WatchlistRow(Base):
    """ORM model linking users to their saved procurement records."""

    __tablename__ = "watchlist"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "procurement_id",
            name="uq_watchlist_user_procurement",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    procurement_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("procurements.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LoginAttemptRow(Base):
    """ORM model for tracking failed login attempts."""

    __tablename__ = "login_attempts"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    failed_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
