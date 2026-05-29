"""ARQ task: convert an uploaded article to Markdown using Docling."""
from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.repositories.article_repository import ArticleRepository
from app.repositories.processing_job_repository import ProcessingJobRepository
from app.services.conversion_service import ConversionService

logger = logging.getLogger(__name__)


async def convert_article(
    ctx: dict[str, Any],
    *,
    article_id: str,
    job_id: str,
) -> dict[str, str]:
    """
    ARQ task — runs inside the worker process.

    Pulls the article from the DB, runs synchronous Docling conversion,
    then persists the resulting Markdown and updates job status.

    Args:
        ctx:        ARQ context dict (contains the db session factory).
        article_id: UUID of the Article record.
        job_id:     UUID of the ProcessingJob record to update.

    Returns:
        Dict with status and character count for ARQ's job result.
    """
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    article_uuid = uuid.UUID(article_id)
    job_uuid = uuid.UUID(job_id)

    async with session_factory() as session:
        article_repo = ArticleRepository(session)
        job_repo = ProcessingJobRepository(session)

        # Mark job as running
        await job_repo.mark_running(job_uuid)
        await article_repo.update_status(article_uuid, "converting")
        await session.commit()

        article = await article_repo.get_by_id(article_uuid)
        if not article:
            error = f"Article {article_id} not found"
            await job_repo.mark_failed(job_uuid, error)
            await session.commit()
            raise ValueError(error)

        file_path = article.original_file_path

    # ── Conversion runs outside the session (it's synchronous and slow) ──────
    service = ConversionService()
    try:
        markdown = service.convert_to_markdown(file_path)
    except Exception as exc:
        async with session_factory() as session:
            job_repo = ProcessingJobRepository(session)
            article_repo = ArticleRepository(session)
            await job_repo.mark_failed(job_uuid, str(exc))
            await article_repo.update_status(article_uuid, "error")
            await session.commit()
        logger.exception("Conversion task failed for article %s", article_id)
        raise

    # ── Persist results ───────────────────────────────────────────────────────
    async with session_factory() as session:
        article_repo = ArticleRepository(session)
        job_repo = ProcessingJobRepository(session)
        await article_repo.update_markdown(article_uuid, markdown)
        await job_repo.mark_completed(
            job_uuid, f"Converted successfully — {len(markdown)} characters"
        )
        await session.commit()

    logger.info("Article %s converted: %d chars", article_id, len(markdown))
    return {"status": "completed", "chars": str(len(markdown))}
