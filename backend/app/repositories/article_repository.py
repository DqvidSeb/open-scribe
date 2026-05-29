import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article


class ArticleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, original_filename: str, original_file_path: str) -> Article:
        article = Article(
            original_filename=original_filename,
            original_file_path=original_file_path,
        )
        self._session.add(article)
        await self._session.flush()
        await self._session.refresh(article)
        return article

    async def get_by_id(self, article_id: uuid.UUID) -> Article | None:
        result = await self._session.execute(
            select(Article).where(Article.id == article_id)
        )
        return result.scalar_one_or_none()

    async def list_all(self, limit: int = 50, offset: int = 0) -> Sequence[Article]:
        result = await self._session.execute(
            select(Article).order_by(Article.created_at.desc()).limit(limit).offset(offset)
        )
        return result.scalars().all()

    async def update_status(self, article_id: uuid.UUID, status: str) -> None:
        article = await self.get_by_id(article_id)
        if article:
            article.status = status
            await self._session.flush()

    async def update_markdown(self, article_id: uuid.UUID, markdown: str) -> None:
        article = await self.get_by_id(article_id)
        if article:
            article.markdown_content = markdown
            article.status = "converted"
            await self._session.flush()
