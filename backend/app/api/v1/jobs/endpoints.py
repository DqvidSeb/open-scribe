import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db
from app.core.exceptions import NotFoundError
from app.repositories.processing_job_repository import ProcessingJobRepository
from app.schemas.processing_job import ProcessingJobRead

router = APIRouter()


@router.get("/{job_id}", response_model=ProcessingJobRead)
async def get_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ProcessingJobRead:
    """Get the status and result of a processing job."""
    repo = ProcessingJobRepository(db)
    job = await repo.get_by_id(job_id)
    if not job:
        raise NotFoundError(f"Job {job_id} not found")
    return ProcessingJobRead.model_validate(job)
