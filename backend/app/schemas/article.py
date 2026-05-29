import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ArticleBase(BaseModel):
    original_filename: str


class ArticleRead(ArticleBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    markdown_content: str | None
    created_at: datetime
    updated_at: datetime


class ArticleList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    status: str
    created_at: datetime
