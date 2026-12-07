"""Add research_documents table for Module 04

Revision ID: 0002_document_intelligence
Revises: 0001_initial_schema
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_document_intelligence"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(36),
            sa.ForeignKey("research_projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_paper_id", sa.String(128), nullable=True),
        sa.Column("uploaded_by", sa.String(255), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("file_type", sa.String(128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(255), nullable=False),
        sa.Column("extraction_key", sa.String(255), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("processing_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_documents_project_hash", "research_documents", ["project_id", "file_hash"])


def downgrade() -> None:
    op.drop_table("research_documents")
