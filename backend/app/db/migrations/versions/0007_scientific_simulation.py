"""Add simulation_models and simulation_jobs tables for Module 10

Revision ID: 0007_scientific_simulation
Revises: 0006_experiment_design
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_scientific_simulation"
down_revision: str | None = "0006_experiment_design"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "simulation_models",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("domain", sa.String(100), nullable=False),
        sa.Column("hypothesis_id", sa.String(64), sa.ForeignKey("hypotheses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("experiment_design_id", sa.String(64), sa.ForeignKey("experiment_designs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_simulation_models_owner_id", "simulation_models", ["owner_id"])
    op.create_index("ix_simulation_models_category", "simulation_models", ["category"])
    op.create_index("ix_simulation_models_domain", "simulation_models", ["domain"])
    op.create_index("ix_simulation_models_hypothesis_id", "simulation_models", ["hypothesis_id"])
    op.create_index("ix_simulation_models_experiment_design_id", "simulation_models", ["experiment_design_id"])

    op.create_table(
        "simulation_jobs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("model_id", sa.String(64), sa.ForeignKey("simulation_models.id", ondelete="SET NULL"), nullable=True),
        sa.Column("hypothesis_id", sa.String(64), sa.ForeignKey("hypotheses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("experiment_design_id", sa.String(64), sa.ForeignKey("experiment_designs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("research_id", sa.String(36), sa.ForeignKey("research_projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_name", sa.String(300), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("status", sa.String(48), nullable=False),
        sa.Column("storage_ref", sa.String(255), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_simulation_jobs_model_id", "simulation_jobs", ["model_id"])
    op.create_index("ix_simulation_jobs_hypothesis_id", "simulation_jobs", ["hypothesis_id"])
    op.create_index("ix_simulation_jobs_experiment_design_id", "simulation_jobs", ["experiment_design_id"])
    op.create_index("ix_simulation_jobs_research_id", "simulation_jobs", ["research_id"])
    op.create_index("ix_simulation_jobs_owner_id", "simulation_jobs", ["owner_id"])
    op.create_index("ix_simulation_jobs_category", "simulation_jobs", ["category"])
    op.create_index("ix_simulation_jobs_status", "simulation_jobs", ["status"])
    op.create_index("ix_sim_jobs_hyp_status", "simulation_jobs", ["hypothesis_id", "status"])
    op.create_index("ix_sim_jobs_exp_status", "simulation_jobs", ["experiment_design_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_sim_jobs_exp_status", table_name="simulation_jobs")
    op.drop_index("ix_sim_jobs_hyp_status", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_status", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_category", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_owner_id", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_research_id", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_experiment_design_id", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_hypothesis_id", table_name="simulation_jobs")
    op.drop_index("ix_simulation_jobs_model_id", table_name="simulation_jobs")
    op.drop_table("simulation_jobs")

    op.drop_index("ix_simulation_models_experiment_design_id", table_name="simulation_models")
    op.drop_index("ix_simulation_models_hypothesis_id", table_name="simulation_models")
    op.drop_index("ix_simulation_models_domain", table_name="simulation_models")
    op.drop_index("ix_simulation_models_category", table_name="simulation_models")
    op.drop_index("ix_simulation_models_owner_id", table_name="simulation_models")
    op.drop_table("simulation_models")
