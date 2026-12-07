"""Add scientific_analyses table for Module 08

Revision ID: 0005_scientific_reasoning
Revises: 0004_hypothesis_generation
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_scientific_reasoning"
down_revision: str | None = "0004_hypothesis_generation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scientific_analyses",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "hypothesis_id",
            sa.String(64),
            sa.ForeignKey("hypotheses.id", ondelete="SET NULL"),
            nullable=True,
        ),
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
        sa.Column("analysis_types", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(48), nullable=False),
        sa.Column("variables", sa.JSON(), nullable=False),
        sa.Column("equations", sa.JSON(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("symbolic_results", sa.JSON(), nullable=False),
        sa.Column("numerical_results", sa.JSON(), nullable=False),
        sa.Column("dimensional_checks", sa.JSON(), nullable=False),
        sa.Column("statistical_results", sa.JSON(), nullable=True),
        sa.Column("uncertainty_results", sa.JSON(), nullable=True),
        sa.Column("sensitivity_results", sa.JSON(), nullable=True),
        sa.Column("constraint_checks", sa.JSON(), nullable=False),
        sa.Column("derivation_steps", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("missing_parameters", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scientific_analyses_hypothesis_id", "scientific_analyses", ["hypothesis_id"])
    op.create_index("ix_scientific_analyses_research_id", "scientific_analyses", ["research_id"])
    op.create_index("ix_scientific_analyses_owner_id", "scientific_analyses", ["owner_id"])
    op.create_index("ix_scientific_analyses_status", "scientific_analyses", ["status"])
    op.create_index(
        "ix_sci_analyses_hyp_status", "scientific_analyses", ["hypothesis_id", "status"]
    )
    op.create_index(
        "ix_sci_analyses_research_status", "scientific_analyses", ["research_id", "status"]
    )


def downgrade() -> None:
    op.drop_index("ix_sci_analyses_research_status", table_name="scientific_analyses")
    op.drop_index("ix_sci_analyses_hyp_status", table_name="scientific_analyses")
    op.drop_index("ix_scientific_analyses_status", table_name="scientific_analyses")
    op.drop_index("ix_scientific_analyses_owner_id", table_name="scientific_analyses")
    op.drop_index("ix_scientific_analyses_research_id", table_name="scientific_analyses")
    op.drop_index("ix_scientific_analyses_hypothesis_id", table_name="scientific_analyses")
    op.drop_table("scientific_analyses")
