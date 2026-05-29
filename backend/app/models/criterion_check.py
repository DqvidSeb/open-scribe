import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CriterionCheck(Base):
    """
    Result of the agent evaluating one academic criterion.

    One row per criterion per AnalysisJob.
    The agent persists each check immediately — this is the primary
    mechanism for state persistence across long agentic loops.
    """

    __tablename__ = "criterion_checks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    analysis_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "analysis_jobs.id",
            ondelete="CASCADE",
            name="fk_criterion_checks_analysis_job",
        ),
        nullable=False,
        index=True,
    )
    # Criterion identity
    criterion_number: Mapped[int] = mapped_column(Integer, nullable=False)
    # 1-15 — matches academic_criteria.CRITERIA list index
    criterion_name: Mapped[str] = mapped_column(String(200), nullable=False)

    # Agent evaluation
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    # present | absent | needs_improvement | not_applicable

    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 1.0 – 10.0 — null if not_applicable

    findings: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Detailed explanation of what the agent found

    evidence_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Exact fragment from the article supporting the finding

    suggestions: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Actionable recommendations if status != present

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    analysis_job: Mapped["AnalysisJob"] = relationship(  # type: ignore[name-defined]
        "AnalysisJob", back_populates="criterion_checks"
    )
    proposed_changes: Mapped[list["ProposedChange"]] = relationship(  # type: ignore[name-defined]
        "ProposedChange",
        back_populates="criterion_check",
        cascade="all, delete-orphan",
    )
