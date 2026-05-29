import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProcessingJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    article_id: uuid.UUID
    job_type: str
    status: str
    result: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class AnalysisRequest(BaseModel):
    """Body sent to trigger an AI analysis."""
    apply_changes: bool = False
    instructions: str | None = None
