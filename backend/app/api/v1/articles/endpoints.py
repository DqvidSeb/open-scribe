import uuid

from arq import ArqRedis
from fastapi import APIRouter, Depends, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_arq, get_db
from app.repositories.article_repository import ArticleRepository
from app.repositories.processing_job_repository import ProcessingJobRepository
from app.schemas.article import ArticleList, ArticleRead
from app.schemas.processing_job import ProcessingJobRead
from app.services.article_service import ArticleService

router = APIRouter()


@router.post("", response_model=ArticleRead, status_code=status.HTTP_201_CREATED)
async def upload_article(
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
) -> ArticleRead:
    """
    Upload an article file.

    Supported formats: **PDF**, **DOCX**.
    """
    service = ArticleService(db)
    article = await service.upload_article(file)
    return ArticleRead.model_validate(article)


@router.get("", response_model=list[ArticleList])
async def list_articles(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[ArticleList]:
    """List all uploaded articles, most recent first."""
    repo = ArticleRepository(db)
    articles = await repo.list_all(limit=limit, offset=offset)
    return [ArticleList.model_validate(a) for a in articles]


@router.get("/{article_id}", response_model=ArticleRead)
async def get_article(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ArticleRead:
    """Get article details, including Markdown content if already converted."""
    service = ArticleService(db)
    article = await service.get_article(article_id)
    return ArticleRead.model_validate(article)


@router.post(
    "/{article_id}/convert",
    response_model=ProcessingJobRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def convert_article(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq),
) -> ProcessingJobRead:
    """
    Enqueue a Docling conversion job for the article (PDF/DOCX → Markdown).

    Returns **202 Accepted** immediately. Poll `GET /api/v1/jobs/{job_id}`
    to check conversion status and retrieve results.
    """
    service = ArticleService(db)
    job = await service.enqueue_conversion(article_id, arq)
    return ProcessingJobRead.model_validate(job)


@router.get("/{article_id}/jobs", response_model=list[ProcessingJobRead])
async def list_article_jobs(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[ProcessingJobRead]:
    """List all processing jobs for an article, most recent first."""
    repo = ProcessingJobRepository(db)
    jobs = await repo.list_by_article(article_id)
    return [ProcessingJobRead.model_validate(j) for j in jobs]


