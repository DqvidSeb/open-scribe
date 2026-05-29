"""create analysis_jobs, criterion_checks, proposed_changes tables

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-29

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── analysis_jobs ─────────────────────────────────────────────────────────
    op.create_table(
        "analysis_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "processing_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "processing_jobs.id",
                ondelete="CASCADE",
                name="fk_analysis_jobs_processing_job",
            ),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "article_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "articles.id",
                ondelete="CASCADE",
                name="fk_analysis_jobs_article",
            ),
            nullable=False,
        ),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("model_id", sa.String(150), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("criteria_checked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_criteria", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_analysis_jobs_processing_job_id", "analysis_jobs", ["processing_job_id"])
    op.create_index("ix_analysis_jobs_article_id", "analysis_jobs", ["article_id"])

    # ── criterion_checks ──────────────────────────────────────────────────────
    op.create_table(
        "criterion_checks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "analysis_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "analysis_jobs.id",
                ondelete="CASCADE",
                name="fk_criterion_checks_analysis_job",
            ),
            nullable=False,
        ),
        sa.Column("criterion_number", sa.Integer(), nullable=False),
        sa.Column("criterion_name", sa.String(200), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("findings", sa.Text(), nullable=False, server_default=""),
        sa.Column("evidence_quote", sa.Text(), nullable=True),
        sa.Column("suggestions", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_criterion_checks_analysis_job_id", "criterion_checks", ["analysis_job_id"])

    # ── proposed_changes ──────────────────────────────────────────────────────
    op.create_table(
        "proposed_changes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "analysis_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "analysis_jobs.id",
                ondelete="CASCADE",
                name="fk_proposed_changes_analysis_job",
            ),
            nullable=False,
        ),
        sa.Column(
            "criterion_check_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "criterion_checks.id",
                ondelete="CASCADE",
                name="fk_proposed_changes_criterion_check",
            ),
            nullable=False,
        ),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("replacement_text", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("change_type", sa.String(50), nullable=False, server_default="rewrite"),
        sa.Column("is_applied", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_proposed_changes_analysis_job_id", "proposed_changes", ["analysis_job_id"])
    op.create_index("ix_proposed_changes_criterion_check_id", "proposed_changes", ["criterion_check_id"])


def downgrade() -> None:
    op.drop_table("proposed_changes")
    op.drop_index("ix_criterion_checks_analysis_job_id", "criterion_checks")
    op.drop_table("criterion_checks")
    op.drop_index("ix_analysis_jobs_article_id", "analysis_jobs")
    op.drop_index("ix_analysis_jobs_processing_job_id", "analysis_jobs")
    op.drop_table("analysis_jobs")
