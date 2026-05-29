import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.analysis_job import AnalysisJob
from app.models.criterion_check import CriterionCheck
from app.models.proposed_change import ProposedChange


class AnalysisRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_job(
        self,
        processing_job_id: uuid.UUID,
        article_id: uuid.UUID,
        provider: str,
        model_id: str,
        rewrite_mode: str = "moderate",
    ) -> AnalysisJob:
        job = AnalysisJob(
            processing_job_id=processing_job_id,
            article_id=article_id,
            provider=provider,
            model_id=model_id,
            rewrite_mode=rewrite_mode,
            status="pending",
        )
        self._session.add(job)
        await self._session.flush()
        await self._session.refresh(job)
        return job

    async def get_active_job_for_article(
        self, article_id: uuid.UUID
    ) -> AnalysisJob | None:
        """Return the first pending/running job for an article, if any."""
        result = await self._session.execute(
            select(AnalysisJob)
            .where(
                AnalysisJob.article_id == article_id,
                AnalysisJob.status.in_(["pending", "running"]),
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_job_by_id(self, job_id: uuid.UUID) -> AnalysisJob | None:
        result = await self._session.execute(
            select(AnalysisJob)
            .options(
                selectinload(AnalysisJob.criterion_checks).selectinload(
                    CriterionCheck.proposed_changes
                ),
                selectinload(AnalysisJob.proposed_changes),
            )
            .where(AnalysisJob.id == job_id)
        )
        return result.scalar_one_or_none()

    async def get_job_by_processing_job_id(
        self, processing_job_id: uuid.UUID
    ) -> AnalysisJob | None:
        result = await self._session.execute(
            select(AnalysisJob).where(
                AnalysisJob.processing_job_id == processing_job_id
            )
        )
        return result.scalar_one_or_none()

    async def list_jobs_by_article(self, article_id: uuid.UUID) -> Sequence[AnalysisJob]:
        result = await self._session.execute(
            select(AnalysisJob)
            .where(AnalysisJob.article_id == article_id)
            .order_by(AnalysisJob.created_at.desc())
        )
        return result.scalars().all()

    async def mark_running(self, job_id: uuid.UUID) -> None:
        job = await self.get_job_by_id(job_id)
        if job:
            job.status = "running"
            await self._session.flush()
            await self._session.commit()

    async def mark_failed(self, job_id: uuid.UUID, error: str) -> None:
        job = await self.get_job_by_id(job_id)
        if job:
            job.status = "failed"
            job.error_message = error
            await self._session.flush()
            await self._session.commit()

    async def get_proposed_changes(
        self, analysis_job_id: uuid.UUID
    ) -> Sequence[ProposedChange]:
        result = await self._session.execute(
            select(ProposedChange)
            .where(ProposedChange.analysis_job_id == analysis_job_id)
            .order_by(ProposedChange.created_at)
        )
        return result.scalars().all()

    async def apply_change(self, change_id: uuid.UUID) -> ProposedChange | None:
        from datetime import datetime, timezone
        result = await self._session.execute(
            select(ProposedChange).where(ProposedChange.id == change_id)
        )
        change = result.scalar_one_or_none()
        if change:
            change.is_applied = True
            change.applied_at = datetime.now(timezone.utc)
            await self._session.flush()
        return change
