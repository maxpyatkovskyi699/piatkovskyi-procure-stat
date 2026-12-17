"""add procurement query indexes

Revision ID: 871d0380a092
Revises: fde05e224337
"""

from collections.abc import Sequence

from alembic import op

revision: str = "871d0380a092"
down_revision: str | Sequence[str] | None = "fde05e224337"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create indexes for frequently used procurement queries."""
    op.create_index(
        "ix_procurements_company",
        "procurements",
        ["company"],
    )
    op.create_index(
        "ix_procurements_category",
        "procurements",
        ["category"],
    )
    op.execute(
        """
        CREATE INDEX ix_procurements_amount_id
        ON procurements (amount DESC, id ASC)
        """
    )


def downgrade() -> None:
    """Remove procurement query indexes."""
    op.drop_index("ix_procurements_amount_id", table_name="procurements")
    op.drop_index("ix_procurements_category", table_name="procurements")
    op.drop_index("ix_procurements_company", table_name="procurements")
