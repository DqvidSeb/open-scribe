"""ARQ task: run the full agentic analysis loop for an article."""
from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.article_repository import ArticleRepository
from app.repositories.processing_job_repository import ProcessingJobRepository

logger = logging.getLogger(__name__)


async def run_analysis(
    ctx: dict[str, Any],
    *,
    analysis_job_id: str,
    processing_job_id: str,
    article_id: str,
) -> dict[str, Any]:
    """
    ARQ task — runs inside the worker process.

    Orchestrates:
    1. Fetch article Markdown from DB
    2. Resolve active AI key + model
    3. Build provider adapter
    4. Run AgentLoop
    5. Update ProcessingJob status on completion

    All intermediate state is persisted by AgentLoop/ToolExecutor inside
    the loop — this task only manages the outer lifecycle.
    """
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    analysis_uuid = uuid.UUID(analysis_job_id)
    processing_uuid = uuid.UUID(processing_job_id)
    article_uuid = uuid.UUID(article_id)

    # ── Fetch prerequisites ───────────────────────────────────────────────────
    async with session_factory() as session:
        analysis_repo = AnalysisRepository(session)
        article_repo = ArticleRepository(session)
        job_repo = ProcessingJobRepository(session)

        analysis_job = await analysis_repo.get_job_by_id(analysis_uuid)
        if not analysis_job:
            logger.error("AnalysisJob %s not found", analysis_job_id)
            return {"status": "failed", "reason": "analysis_job_not_found"}

        article = await article_repo.get_by_id(article_uuid)
        if not article or not article.markdown_content:
            await analysis_repo.mark_failed(analysis_uuid, "Article Markdown not found")
            await job_repo.mark_failed(processing_uuid, "Article Markdown not found")
            return {"status": "failed", "reason": "markdown_not_found"}

        markdown_content = article.markdown_content
        provider_name = analysis_job.provider
        model_id = analysis_job.model_id

    # ── Resolve AI credentials ────────────────────────────────────────────────
    async with session_factory() as session:
        from app.services.ai_key_service import AIKeyService
        try:
            client_config = await AIKeyService(session).get_active_client_config()
        except Exception as exc:
            async with session_factory() as s2:
                await AnalysisRepository(s2).mark_failed(analysis_uuid, str(exc))
                await ProcessingJobRepository(s2).mark_failed(processing_uuid, str(exc))
            raise

    # ── Build provider adapter ────────────────────────────────────────────────
    from app.utils.ai_providers.factory import build_provider
    provider = build_provider(client_config)

    # ── Mark as running ───────────────────────────────────────────────────────
    async with session_factory() as session:
        await AnalysisRepository(session).mark_running(analysis_uuid)
        await ProcessingJobRepository(session).mark_running(processing_uuid)

    # ── Run the agent loop ────────────────────────────────────────────────────
    logger.info(
        "Starting agent loop: analysis=%s, provider=%s, model=%s",
        analysis_job_id,
        provider_name,
        model_id,
    )

    try:
        overall_score: float | None = None

        async with session_factory() as session:
            # Re-fetch the AnalysisJob bound to this session for the loop
            analysis_job_live = await AnalysisRepository(session).get_job_by_id(analysis_uuid)

            from app.agent.loop import AgentLoop
            loop = AgentLoop(
                session=session,
                provider=provider,
                analysis_job=analysis_job_live,  # type: ignore[arg-type]
                markdown_content=markdown_content,
            )
            await loop.run()

            # Read scalar values while the session is still open
            overall_score = analysis_job_live.overall_score  # type: ignore[union-attr]

        # Mark ProcessingJob as completed
        async with session_factory() as session:
            await ProcessingJobRepository(session).mark_completed(
                processing_uuid,
                f"Analysis completed. Score: {overall_score}",
            )
            await session.commit()

        logger.info(
            "Analysis task done: analysis=%s, score=%.1f",
            analysis_job_id,
            overall_score or 0,
        )
        return {
            "status": "completed",
            "overall_score": overall_score,
        }

    except Exception as exc:
        error_msg = str(exc)
        logger.exception("Analysis task failed: analysis=%s", analysis_job_id)
        async with session_factory() as session:
            await AnalysisRepository(session).mark_failed(analysis_uuid, error_msg)
            await ProcessingJobRepository(session).mark_failed(processing_uuid, error_msg)
        raise
