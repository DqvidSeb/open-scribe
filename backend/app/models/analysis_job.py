import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AnalysisJob(Base):
    """
    Tracks one full agentic analysis run over an article.

    One AnalysisJob is created per analysis request and linked to a
    ProcessingJob for queue/status tracking.
    """

    __tablename__ = "analysis_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    processing_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "processing_jobs.id",
            ondelete="CASCADE",
            name="fk_analysis_jobs_processing_job",
        ),
        nullable=False,
        unique=True,
        index=True,
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "articles.id",
            ondelete="CASCADE",
            name="fk_analysis_jobs_article",
        ),
        nullable=False,
        index=True,
    )
    # Provider + model actually used (snapshot at analysis time)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_id: Mapped[str] = mapped_column(String(150), nullable=False)

    # Rewrite intensity: conservative | moderate | aggressive
    rewrite_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default="moderate"
    )

    # Agent state
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="pending"
    )
    # status: pending | running | completed | failed

    # Aggregated results (populated on completion)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Weighted average of criterion scores (0-100)
    criteria_checked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_criteria: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    criterion_checks: Mapped[list["CriterionCheck"]] = relationship(
        "CriterionCheck",
        back_populates="analysis_job",
        cascade="all, delete-orphan",
        order_by="CriterionCheck.criterion_number",
    )
    proposed_changes: Mapped[list["ProposedChange"]] = relationship(
        "ProposedChange",
        back_populates="analysis_job",
        cascade="all, delete-orphan",
    )
