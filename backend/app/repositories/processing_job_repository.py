import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.processing_job import ProcessingJob


class ProcessingJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, article_id: uuid.UUID, job_type: str) -> ProcessingJob:
        job = ProcessingJob(article_id=article_id, job_type=job_type)
        self._session.add(job)
        await self._session.flush()
        await self._session.refresh(job)
        return job

    async def get_by_id(self, job_id: uuid.UUID) -> ProcessingJob | None:
        result = await self._session.execute(
            select(ProcessingJob).where(ProcessingJob.id == job_id)
        )
        return result.scalar_one_or_none()

    async def list_by_article(self, article_id: uuid.UUID) -> Sequence[ProcessingJob]:
        result = await self._session.execute(
            select(ProcessingJob)
            .where(ProcessingJob.article_id == article_id)
            .order_by(ProcessingJob.created_at.desc())
        )
        return result.scalars().all()

    async def mark_running(self, job_id: uuid.UUID) -> None:
        job = await self.get_by_id(job_id)
        if job:
            job.status = "running"
            await self._session.flush()

    async def mark_completed(self, job_id: uuid.UUID, result: str) -> None:
        job = await self.get_by_id(job_id)
        if job:
            job.status = "completed"
            job.result = result
            await self._session.flush()

    async def mark_failed(self, job_id: uuid.UUID, error: str) -> None:
        job = await self.get_by_id(job_id)
        if job:
            job.status = "failed"
            job.error_message = error
            await self._session.flush()
