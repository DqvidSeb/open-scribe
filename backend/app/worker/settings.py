"""ARQ WorkerSettings — entry point for `python -m arq app.worker.settings.WorkerSettings`."""
from __future__ import annotations

import logging
from typing import Any

from arq.connections import RedisSettings
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.worker.tasks.analysis import run_analysis
from app.worker.tasks.conversion import convert_article

logger = logging.getLogger(__name__)


async def startup(ctx: dict[str, Any]) -> None:
    """Create a SQLAlchemy async session factory and attach it to the ARQ context."""
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )
    ctx["engine"] = engine
    ctx["session_factory"] = async_sessionmaker(engine, expire_on_commit=False)
    logger.info("ARQ worker started — DB pool ready")


async def shutdown(ctx: dict[str, Any]) -> None:
    """Dispose the DB engine on worker shutdown."""
    await ctx["engine"].dispose()
    logger.info("ARQ worker shut down — DB pool disposed")


class WorkerSettings:
    """ARQ worker configuration."""

    functions = [convert_article, run_analysis]

    on_startup = startup
    on_shutdown = shutdown

    # Redis connection — reads REDIS_URL from env (set via docker-compose)
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)

    # Retry settings
    max_tries = 3
    retry_delay = 5  # seconds between retries

    # How long a job can run before ARQ considers it stuck
    # Analysis can take 10-30 min depending on article length and model speed
    job_timeout = 1800  # 30 minutes

    # Keep completed job results in Redis for 24 hours
    keep_result = 86_400

    # Worker concurrency — Docling is CPU-bound; 1–2 is usually optimal
    max_jobs = 2
