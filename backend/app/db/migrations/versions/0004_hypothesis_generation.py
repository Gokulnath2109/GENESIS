"""Add hypotheses table for Module 07

Revision ID: 0004_hypothesis_generation
Revises: 0003_research_gaps
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_hypothesis_generation"
down_revision: str | None = "0003_research_gaps"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "hypotheses",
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
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("research_question", sa.Text(), nullable=False),
        sa.Column("source_gap_ids", sa.JSON(), nullable=False),
        sa.Column("problem_description", sa.Text(), nullable=False),
        sa.Column("scientific_concepts", sa.JSON(), nullable=False),
        sa.Column("entity_ids", sa.JSON(), nullable=False),
        sa.Column("paper_ids", sa.JSON(), nullable=False),
        sa.Column("document_ids", sa.JSON(), nullable=False),
        sa.Column("proposed_relationship", sa.Text(), nullable=False),
        sa.Column("proposed_mechanism", sa.Text(), nullable=True),
        sa.Column("mechanism_is_speculative", sa.Boolean(), nullable=False),
        sa.Column("variables", sa.JSON(), nullable=False),
        sa.Column("system_scope", sa.Text(), nullable=False),
        sa.Column("boundary_conditions", sa.JSON(), nullable=False),
        sa.Column("null_alternative", sa.JSON(), nullable=True),
        sa.Column("expected_observations", sa.JSON(), nullable=False),
        sa.Column("expected_direction", sa.String(100), nullable=True),
        sa.Column("applicable_conditions", sa.JSON(), nullable=False),
        sa.Column("falsification_criteria", sa.JSON(), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=False),
        sa.Column("contradictory_evidence", sa.JSON(), nullable=False),
        sa.Column("mechanistic_rationale", sa.Text(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("alternative_explanations", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("uncertainties", sa.JSON(), nullable=False),
        sa.Column("score_breakdown", sa.JSON(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("evaluation_explanation", sa.Text(), nullable=False),
        sa.Column("quality_passed", sa.Boolean(), nullable=False),
        sa.Column("quality_issues", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(40), nullable=False),
        sa.Column("reviewed_by", sa.String(255), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("version_history", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_hypotheses_research_cat", "hypotheses", ["research_id", "category"])
    op.create_index("ix_hypotheses_domain_status", "hypotheses", ["domain", "review_status"])


def downgrade() -> None:
    op.drop_table("hypotheses")
