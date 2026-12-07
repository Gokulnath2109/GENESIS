"""Add scientific_reviews table for Module 11

Revision ID: 0008_scientific_criticism
Revises: 0007_scientific_simulation
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_scientific_criticism"
down_revision: str | None = "0007_scientific_simulation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scientific_reviews",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("research_id", sa.String(36), sa.ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("target_type", sa.String(48), nullable=False),
        sa.Column("target_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(48), nullable=False),
        sa.Column("readiness", sa.String(64), nullable=True),
        sa.Column("human_review_status", sa.String(48), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scientific_reviews_owner_id", "scientific_reviews", ["owner_id"])
    op.create_index("ix_scientific_reviews_research_id", "scientific_reviews", ["research_id"])
    op.create_index("ix_scientific_reviews_target_type", "scientific_reviews", ["target_type"])
    op.create_index("ix_scientific_reviews_target_id", "scientific_reviews", ["target_id"])
    op.create_index("ix_scientific_reviews_status", "scientific_reviews", ["status"])
    op.create_index("ix_scientific_reviews_readiness", "scientific_reviews", ["readiness"])
    op.create_index("ix_scientific_reviews_human_review_status", "scientific_reviews", ["human_review_status"])
    op.create_index("ix_sci_reviews_target", "scientific_reviews", ["target_type", "target_id"])
    op.create_index("ix_sci_reviews_status_ready", "scientific_reviews", ["status", "readiness"])


def downgrade() -> None:
    op.drop_index("ix_sci_reviews_status_ready", table_name="scientific_reviews")
    op.drop_index("ix_sci_reviews_target", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_human_review_status", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_readiness", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_status", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_target_id", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_target_type", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_research_id", table_name="scientific_reviews")
    op.drop_index("ix_scientific_reviews_owner_id", table_name="scientific_reviews")
    op.drop_table("scientific_reviews")
