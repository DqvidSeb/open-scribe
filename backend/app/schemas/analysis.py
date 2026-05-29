import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, field_validator


# ── Enums ─────────────────────────────────────────────────────────────────────

class RewriteMode(str, Enum):
    """
    Controls how aggressively the AI generates proposed changes.

    - conservative: Only corrects clear errors — grammar, missing citations,
      formatting issues. Preserves the author's voice and structure entirely.
    - moderate: Improves clarity, academic language, and logical flow.
      Restructures sentences and paragraphs where needed. (default)
    - aggressive: Deep academic rewrite. Strengthens arguments, restructures
      sections, rewrites weak methodology descriptions, elevates overall
      scholarly quality to Scopus Q1 level.
    """
    conservative = "conservative"
    moderate = "moderate"
    aggressive = "aggressive"


class ExportFormat(str, Enum):
    """Supported output formats for document export."""
    md = "md"
    txt = "txt"
    docx = "docx"
    pdf = "pdf"


# ── Proposed changes ──────────────────────────────────────────────────────────

class ProposedChangeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    criterion_check_id: uuid.UUID
    original_text: str
    replacement_text: str
    rationale: str
    change_type: str
    is_applied: bool
    applied_at: datetime | None
    created_at: datetime


# ── Criterion checks ──────────────────────────────────────────────────────────

class CriterionCheckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    criterion_number: int
    criterion_name: str
    status: str
    score: float | None
    findings: str
    evidence_quote: str | None
    suggestions: str | None
    proposed_changes: list[ProposedChangeRead] = []
    created_at: datetime


# ── Analysis jobs ─────────────────────────────────────────────────────────────

class AnalysisJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    processing_job_id: uuid.UUID
    article_id: uuid.UUID
    provider: str
    model_id: str
    rewrite_mode: str
    status: str
    overall_score: float | None
    criteria_checked: int
    total_criteria: int
    summary: str | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class AnalysisJobDetail(AnalysisJobRead):
    """Full report including all criterion checks and their proposed changes."""
    criterion_checks: list[CriterionCheckRead] = []


# ── Requests ──────────────────────────────────────────────────────────────────

class TriggerAnalysisRequest(BaseModel):
    """Body for POST /analysis/articles/{id}/analyze."""
    rewrite_mode: RewriteMode = RewriteMode.moderate


class ApplyChangesRequest(BaseModel):
    """
    Body for POST /analysis/{id}/apply-changes.
    Empty change_ids = apply ALL pending changes.
    """
    change_ids: list[uuid.UUID] = []


# ── Responses ─────────────────────────────────────────────────────────────────

class ApplyChangesResponse(BaseModel):
    applied_count: int
    skipped_count: int   # changes whose original_text was no longer found verbatim
    updated_markdown: str


class CriterionCompare(BaseModel):
    """Score delta for one criterion between two analysis jobs."""
    criterion_number: int
    criterion_name: str
    baseline_score: float | None
    revised_score: float | None
    delta: float | None          # revised - baseline; None if either score is missing
    direction: str               # "improved" | "declined" | "unchanged" | "unavailable"


class CompareResponse(BaseModel):
    """Result of GET /analysis/compare."""
    baseline_id: uuid.UUID
    revised_id: uuid.UUID
    article_id: uuid.UUID
    baseline_score: float | None
    revised_score: float | None
    overall_delta: float | None
    baseline_rewrite_mode: str
    revised_rewrite_mode: str
    criteria: list[CriterionCompare]
