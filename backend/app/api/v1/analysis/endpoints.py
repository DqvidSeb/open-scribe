import uuid
from pathlib import Path

from arq import ArqRedis
from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_arq, get_db
from app.schemas.analysis import (
    AnalysisJobDetail,
    AnalysisJobRead,
    ApplyChangesRequest,
    ApplyChangesResponse,
    CompareResponse,
    ExportFormat,
    ProposedChangeRead,
    TriggerAnalysisRequest,
)
from app.services.analysis_service import AnalysisService

router = APIRouter()

# ─────────────────────────────────────────────────────────────────────────────
# IMPORTANT: route ordering matters in FastAPI.
#
# Routes with literal path segments (e.g. /compare, /articles/...) MUST be
# registered BEFORE parameterised routes (e.g. /{analysis_job_id}) to avoid
# FastAPI trying to parse the literal as a UUID and returning 422.
#
# Order:
#   1. POST  /articles/{article_id}/analyze   (literal: "articles")
#   2. GET   /articles/{article_id}/analyses  (literal: "articles")
#   3. GET   /compare                         (literal: "compare")
#   4. GET   /{analysis_job_id}               (UUID param)
#   5. GET   /{analysis_job_id}/changes       (UUID param)
#   6. GET   /{analysis_job_id}/export        (UUID param)
#   7. POST  /{analysis_job_id}/apply-changes (UUID param)
# ─────────────────────────────────────────────────────────────────────────────


@router.post(
    "/articles/{article_id}/analyze",
    response_model=AnalysisJobRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger agentic analysis",
)
async def trigger_analysis(
    article_id: uuid.UUID,
    body: TriggerAnalysisRequest = TriggerAnalysisRequest(),  # noqa: B008
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq),
) -> AnalysisJobRead:
    """
    Enqueue an agentic AI analysis of the article.

    **Prerequisites:**
    - Article must be converted to Markdown (`POST /articles/{id}/convert`)
    - An API key with a selected model must be configured (`POST /ai-keys`)

    **`rewrite_mode`** controls how aggressively the AI generates proposed changes:
    - `conservative` — only clear errors (grammar, missing citations, broken labels)
    - `moderate` — improved clarity, academic language and logical flow *(default)*
    - `aggressive` — deep rewrite targeting Scopus Q1 publication standard

    Returns **202 Accepted** immediately. Poll `GET /analysis/{id}` to track progress.
    The analysis is fully resumable — already-evaluated criteria survive a worker restart.
    """
    service = AnalysisService(db)
    return await service.enqueue_analysis(
        article_id, arq, rewrite_mode=body.rewrite_mode.value
    )


@router.get(
    "/articles/{article_id}/analyses",
    response_model=list[AnalysisJobRead],
    summary="List analyses for an article",
)
async def list_analyses(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[AnalysisJobRead]:
    """List all analysis jobs for an article, most recent first."""
    service = AnalysisService(db)
    return await service.list_analysis_jobs(article_id)


@router.get(
    "/compare",
    response_model=CompareResponse,
    summary="Compare two analysis jobs",
)
async def compare_analyses(
    baseline: uuid.UUID = Query(..., description="UUID of the earlier/baseline analysis job"),
    revised: uuid.UUID = Query(..., description="UUID of the newer/revised analysis job"),
    db: AsyncSession = Depends(get_db),
) -> CompareResponse:
    """
    Compare two completed analysis jobs for the same article.

    Returns the overall score delta and a per-criterion breakdown showing
    which criteria improved, declined or stayed the same between the two runs.

    Both jobs must be **completed** and belong to the **same article**.

    Typical usage: run a first analysis, apply changes, re-analyze, then call
    this endpoint with `baseline=<first_job_id>&revised=<second_job_id>` to
    measure the improvement.
    """
    service = AnalysisService(db)
    return await service.compare_analyses(baseline, revised)


@router.get(
    "/{analysis_job_id}",
    response_model=AnalysisJobDetail,
    summary="Get full analysis report",
)
async def get_analysis(
    analysis_job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> AnalysisJobDetail:
    """
    Retrieve the full analysis report including:

    - Overall weighted score (0–100)
    - All 15 criterion evaluations with scores, findings, evidence quotes, and suggestions
    - All proposed surgical text changes (nested under each criterion)
    - Job status (`pending` | `running` | `completed` | `failed`)

    During a running analysis, already-completed criteria are visible in real time.
    """
    service = AnalysisService(db)
    return await service.get_analysis_job(analysis_job_id)


@router.get(
    "/{analysis_job_id}/changes",
    response_model=list[ProposedChangeRead],
    summary="List all proposed changes (flat)",
)
async def list_proposed_changes(
    analysis_job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[ProposedChangeRead]:
    """
    Return a flat list of every proposed change for this analysis job across
    all criteria — useful for building review UIs without having to traverse
    the nested `criterion_checks` structure.
    """
    service = AnalysisService(db)
    return await service.list_proposed_changes(analysis_job_id)


@router.get(
    "/{analysis_job_id}/export",
    summary="Export improved document",
    responses={
        200: {"description": "Document file in the requested format"},
        404: {"description": "Analysis job or article not found"},
        422: {"description": "Unsupported format or conversion error"},
    },
)
async def export_document(
    analysis_job_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    fmt: ExportFormat = Query(
        ExportFormat.md,
        description="Output format: md | txt | docx | pdf",
    ),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """
    Export the article's current Markdown content (post apply-changes) as a file.

    | Format | Description |
    |--------|-------------|
    | `md`   | Raw Markdown — smallest, lossless |
    | `txt`  | Plain text with Markdown syntax stripped |
    | `docx` | Word document via pandoc (requires pandoc on server) |
    | `pdf`  | PDF via WeasyPrint — no LaTeX required |

    **Note:** This endpoint exports whatever is currently stored as the article's
    Markdown. Call `POST /{id}/apply-changes` first if you want the AI's proposed
    changes reflected in the export.

    Temporary files are cleaned up automatically after the response is sent.
    """
    service = AnalysisService(db)
    file_path, media_type = await service.export_document(analysis_job_id, fmt.value)

    # Schedule deletion of the temp file after the response is streamed
    background_tasks.add_task(_delete_file, file_path)

    filename = file_path.name
    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/{analysis_job_id}/apply-changes",
    response_model=ApplyChangesResponse,
    summary="Apply proposed changes to article Markdown",
)
async def apply_changes(
    analysis_job_id: uuid.UUID,
    body: ApplyChangesRequest,
    db: AsyncSession = Depends(get_db),
) -> ApplyChangesResponse:
    """
    Apply selected proposed changes to the article's Markdown content.

    - If `change_ids` is an **empty list**, **all** pending (not yet applied) changes are applied.
    - If `change_ids` contains specific UUIDs, only those changes are applied.

    Changes are applied surgically (exact string replacement). If the original
    text of a change is no longer found verbatim (e.g., another change already
    modified it), that change is **skipped** and counted in `skipped_count`.

    Returns the updated Markdown and applied/skipped counts.
    After applying, call `GET /{id}/export` to download the improved document.
    """
    service = AnalysisService(db)
    return await service.apply_changes(analysis_job_id, body.change_ids)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _delete_file(path: Path) -> None:
    """BackgroundTask: delete a temporary export file after it has been served."""
    try:
        path.unlink(missing_ok=True)
    except Exception:
        pass  # Non-critical — temp files are cleaned by OS eventually
