import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ProposedChange(Base):
    """
    A specific surgical text change proposed by the agent.

    Each change maps an exact fragment of the original Markdown to a
    suggested replacement. The user can accept or reject each one
    independently before the system applies them.
    """

    __tablename__ = "proposed_changes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    analysis_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "analysis_jobs.id",
            ondelete="CASCADE",
            name="fk_proposed_changes_analysis_job",
        ),
        nullable=False,
        index=True,
    )
    criterion_check_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "criterion_checks.id",
            ondelete="CASCADE",
            name="fk_proposed_changes_criterion_check",
        ),
        nullable=False,
        index=True,
    )

    # The surgical change
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    # Exact text from the article Markdown (used for str.replace)

    replacement_text: Mapped[str] = mapped_column(Text, nullable=False)
    # The improved version

    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    # Why this change improves the article

    change_type: Mapped[str] = mapped_column(String(50), nullable=False, default="rewrite")
    # rewrite | add | remove | restructure

    # Application state
    is_applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    analysis_job: Mapped["AnalysisJob"] = relationship(  # type: ignore[name-defined]
        "AnalysisJob", back_populates="proposed_changes"
    )
    criterion_check: Mapped["CriterionCheck"] = relationship(  # type: ignore[name-defined]
        "CriterionCheck", back_populates="proposed_changes"
    )
