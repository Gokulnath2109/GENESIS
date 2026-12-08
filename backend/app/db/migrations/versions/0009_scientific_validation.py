"""Add scientific_validations table for Module 12

Revision ID: 0009_scientific_validation
Revises: 0008_scientific_criticism
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_scientific_validation"
down_revision: str | None = "0008_scientific_criticism"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scientific_validations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("research_id", sa.String(36), sa.ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target_type", sa.String(48), nullable=False),
        sa.Column("target_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(48), nullable=False),
        sa.Column("recommendation", sa.String(64), nullable=True),
        sa.Column("human_review_status", sa.String(48), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("previous_validation_id", sa.String(64), nullable=True),
        sa.Column("superseded_by", sa.String(64), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scientific_validations_owner_id", "scientific_validations", ["owner_id"])
    op.create_index("ix_scientific_validations_research_id", "scientific_validations", ["research_id"])
    op.create_index("ix_scientific_validations_target_type", "scientific_validations", ["target_type"])
    op.create_index("ix_scientific_validations_target_id", "scientific_validations", ["target_id"])
    op.create_index("ix_scientific_validations_status", "scientific_validations", ["status"])
    op.create_index("ix_scientific_validations_recommendation", "scientific_validations", ["recommendation"])
    op.create_index("ix_scientific_validations_human_review_status", "scientific_validations", ["human_review_status"])
    op.create_index("ix_sci_val_target", "scientific_validations", ["target_type", "target_id"])
    op.create_index("ix_sci_val_status_rec", "scientific_validations", ["status", "recommendation"])


def downgrade() -> None:
    op.drop_index("ix_sci_val_status_rec", table_name="scientific_validations")
    op.drop_index("ix_sci_val_target", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_human_review_status", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_recommendation", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_status", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_target_id", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_target_type", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_research_id", table_name="scientific_validations")
    op.drop_index("ix_scientific_validations_owner_id", table_name="scientific_validations")
    op.drop_table("scientific_validations")
