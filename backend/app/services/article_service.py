"""Orchestrates the article upload and processing workflow."""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

from arq import ArqRedis
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import FileTooLargeError, NotFoundError, UnsupportedFileTypeError
from app.models.article import Article
from app.models.processing_job import ProcessingJob
from app.repositories.article_repository import ArticleRepository
from app.repositories.processing_job_repository import ProcessingJobRepository

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".docx"})


class ArticleService:
    def __init__(self, session: AsyncSession) -> None:
        self._article_repo = ArticleRepository(session)
        self._job_repo = ProcessingJobRepository(session)
        self._session = session

    # ── Upload ────────────────────────────────────────────────────────────────

    async def upload_article(self, file: UploadFile) -> Article:
        """Validate, save the file, and create the Article record."""
        self._validate_extension(file.filename or "")

        content = await file.read()
        if len(content) > settings.max_upload_bytes:
            raise FileTooLargeError(settings.MAX_UPLOAD_SIZE_MB)

        upload_path = self._persist_file(file.filename or "upload", content)
        article = await self._article_repo.create(
            original_filename=file.filename or "upload",
            original_file_path=str(upload_path),
        )
        logger.info("Article %s uploaded: %s", article.id, file.filename)
        return article

    # ── Fetch ─────────────────────────────────────────────────────────────────

    async def get_article(self, article_id: uuid.UUID) -> Article:
        article = await self._article_repo.get_by_id(article_id)
        if not article:
            raise NotFoundError(f"Article {article_id} not found")
        return article

    # ── Enqueue conversion ────────────────────────────────────────────────────

    async def enqueue_conversion(
        self, article_id: uuid.UUID, arq: ArqRedis
    ) -> ProcessingJob:
        """
        Create a ProcessingJob record and enqueue the Docling conversion task.

        The endpoint returns immediately (HTTP 202); the ARQ worker picks up
        the job asynchronously.
        """
        await self.get_article(article_id)  # raises NotFoundError if missing

        job = await self._job_repo.create(article_id=article_id, job_type="convert")
        await self._session.commit()

        await arq.enqueue_job(
            "convert_article",
            article_id=str(article_id),
            job_id=str(job.id),
        )
        logger.info("Enqueued conversion job %s for article %s", job.id, article_id)
        return job

    # ── Private helpers ───────────────────────────────────────────────────────

    def _validate_extension(self, filename: str) -> None:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedFileTypeError(sorted(ALLOWED_EXTENSIONS))

    def _persist_file(self, filename: str, content: bytes) -> Path:
        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"{uuid.uuid4()}_{Path(filename).name}"
        dest = upload_dir / safe_name
        dest.write_bytes(content)
        return dest
