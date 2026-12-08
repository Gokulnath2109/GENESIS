"""Add scientific_reports table for Module 13

Revision ID: 0010_scientific_reporting
Revises: 0009_scientific_validation
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_scientific_reporting"
down_revision: str | None = "0009_scientific_validation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scientific_reports",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("research_id", sa.String(36), sa.ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("status", sa.String(48), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scientific_reports_owner_id", "scientific_reports", ["owner_id"])
    op.create_index("ix_scientific_reports_research_id", "scientific_reports", ["research_id"])
    op.create_index("ix_scientific_reports_category", "scientific_reports", ["category"])
    op.create_index("ix_scientific_reports_domain", "scientific_reports", ["domain"])
    op.create_index("ix_scientific_reports_status", "scientific_reports", ["status"])
    op.create_index("ix_sci_rep_cat_status", "scientific_reports", ["category", "status"])


def downgrade() -> None:
    op.drop_index("ix_sci_rep_cat_status", table_name="scientific_reports")
    op.drop_index("ix_scientific_reports_status", table_name="scientific_reports")
    op.drop_index("ix_scientific_reports_domain", table_name="scientific_reports")
    op.drop_index("ix_scientific_reports_category", table_name="scientific_reports")
    op.drop_index("ix_scientific_reports_research_id", table_name="scientific_reports")
    op.drop_index("ix_scientific_reports_owner_id", table_name="scientific_reports")
    op.drop_table("scientific_reports")
