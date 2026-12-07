"""Add experiment_designs table for Module 09

Revision ID: 0006_experiment_design
Revises: 0005_scientific_reasoning
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_experiment_design"
down_revision: str | None = "0005_scientific_reasoning"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "experiment_designs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "research_id",
            sa.String(36),
            sa.ForeignKey("research_projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "hypothesis_id",
            sa.String(64),
            sa.ForeignKey("hypotheses.id", ondelete="SET NULL"),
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
        sa.Column("status", sa.String(48), nullable=False),
        sa.Column("feasibility_status", sa.String(48), nullable=False),
        sa.Column("safety_status", sa.String(48), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("execution_status", sa.String(48), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_experiment_designs_research_id", "experiment_designs", ["research_id"])
    op.create_index("ix_experiment_designs_hypothesis_id", "experiment_designs", ["hypothesis_id"])
    op.create_index("ix_experiment_designs_owner_id", "experiment_designs", ["owner_id"])
    op.create_index("ix_experiment_designs_category", "experiment_designs", ["category"])
    op.create_index("ix_experiment_designs_status", "experiment_designs", ["status"])
    op.create_index(
        "ix_experiment_designs_feasibility_status", "experiment_designs", ["feasibility_status"]
    )
    op.create_index("ix_experiment_designs_safety_status", "experiment_designs", ["safety_status"])
    op.create_index(
        "ix_exp_designs_hyp_cat", "experiment_designs", ["hypothesis_id", "category"]
    )
    op.create_index(
        "ix_exp_designs_status_safety", "experiment_designs", ["status", "safety_status"]
    )


def downgrade() -> None:
    op.drop_index("ix_exp_designs_status_safety", table_name="experiment_designs")
    op.drop_index("ix_exp_designs_hyp_cat", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_safety_status", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_feasibility_status", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_status", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_category", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_owner_id", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_hypothesis_id", table_name="experiment_designs")
    op.drop_index("ix_experiment_designs_research_id", table_name="experiment_designs")
    op.drop_table("experiment_designs")
