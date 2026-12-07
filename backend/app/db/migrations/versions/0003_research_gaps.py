"""Add research_gaps table for Module 06

Revision ID: 0003_research_gaps
Revises: 0002_document_intelligence
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_research_gaps"
down_revision: str | None = "0002_document_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_gaps",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "research_id",
            sa.String(36),
            sa.ForeignKey("research_projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "owner_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("scientific_concepts", sa.JSON(), nullable=False),
        sa.Column("entity_ids", sa.JSON(), nullable=False),
        sa.Column("paper_ids", sa.JSON(), nullable=False),
        sa.Column("document_ids", sa.JSON(), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=False),
        sa.Column("contradictory_evidence", sa.JSON(), nullable=False),
        sa.Column("detection_method", sa.String(100), nullable=False),
        sa.Column("detection_rationale", sa.Text(), nullable=False),
        sa.Column("is_explicit", sa.Boolean(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("confidence_level", sa.String(20), nullable=False),
        sa.Column("importance_score", sa.Float(), nullable=False),
        sa.Column("novelty_estimate", sa.Float(), nullable=False),
        sa.Column("evidence_coverage_estimate", sa.Float(), nullable=False),
        sa.Column("score_breakdown", sa.JSON(), nullable=False),
        sa.Column("validation_status", sa.String(40), nullable=False),
        sa.Column("validation_explanation", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.String(255), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opportunities", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gaps_research_category", "research_gaps", ["research_id", "category"])
    op.create_index("ix_gaps_domain_status", "research_gaps", ["domain", "validation_status"])


def downgrade() -> None:
    op.drop_table("research_gaps")
