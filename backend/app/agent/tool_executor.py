"""
Executes tool calls from the agent and persists results to the database.

Each tool maps directly to a DB operation. State is saved after every call
so the agent can be resumed from any point without losing work.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.article_index import extract_section
from app.core.academic_criteria import CRITERIA_BY_NUMBER, VALID_STATUSES
from app.models.analysis_job import AnalysisJob
from app.models.criterion_check import CriterionCheck
from app.models.proposed_change import ProposedChange

logger = logging.getLogger(__name__)


class ToolExecutor:
    """
    Executes agent tool calls and writes results directly to the DB session.

    The caller is responsible for committing the session after each tool call.
    """

    def __init__(
        self,
        session: AsyncSession,
        analysis_job: AnalysisJob,
        markdown_content: str,
    ) -> None:
        self._session = session
        self._job = analysis_job
        self._markdown = markdown_content
        # Cache: criterion_number → CriterionCheck.id (to link proposed_changes)
        self._check_id_cache: dict[int, uuid.UUID] = {}

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> str:
        """
        Dispatch tool call to the appropriate handler.

        Returns a JSON string to send back to the AI as the tool result.
        """
        logger.info("Agent tool call: %s(%s)", tool_name, list(arguments.keys()))

        try:
            if tool_name == "get_pending_criteria":
                return await self._get_pending_criteria()
            elif tool_name == "get_article_section":
                return await self._get_article_section(**arguments)
            elif tool_name == "mark_criterion":
                return await self._mark_criterion(**arguments)
            elif tool_name == "propose_change":
                return await self._propose_change(**arguments)
            elif tool_name == "complete_analysis":
                return await self._complete_analysis(**arguments)
            else:
                return json.dumps({"error": f"Unknown tool: {tool_name}"})
        except Exception as exc:
            logger.exception("Tool execution failed: %s", tool_name)
            return json.dumps({"error": str(exc)})

    # ── Tool handlers ─────────────────────────────────────────────────────────

    async def _get_pending_criteria(self) -> str:
        result = await self._session.execute(
            select(CriterionCheck.criterion_number).where(
                CriterionCheck.analysis_job_id == self._job.id
            )
        )
        checked = {row[0] for row in result.fetchall()}
        all_numbers = set(range(1, 16))
        pending = sorted(all_numbers - checked)

        return json.dumps({
            "pending": pending,
            "checked": sorted(checked),
            "total": 15,
            "remaining": len(pending),
            "message": (
                "All criteria evaluated. Call complete_analysis()."
                if not pending
                else f"Criteria still pending: {pending}"
            ),
        })

    async def _get_article_section(self, section_keyword: str = "") -> str:
        if not section_keyword.strip():
            # Return full article (truncated at 50k chars to avoid context overflow)
            content = self._markdown[:50_000]
            truncated = len(self._markdown) > 50_000
            return json.dumps({
                "section": "full_article",
                "content": content,
                "truncated": truncated,
                "total_chars": len(self._markdown),
            })

        # Find the heading that matches the keyword and extract its section
        section = extract_section(self._markdown, section_keyword)
        if section:
            return json.dumps({
                "section": section_keyword,
                "content": section[:20_000],
                "truncated": len(section) > 20_000,
            })

        return json.dumps({
            "section": section_keyword,
            "content": None,
            "message": (
                f"Section '{section_keyword}' not found. "
                "Try a different keyword or call without section_keyword for the full article."
            ),
        })

    async def _mark_criterion(
        self,
        criterion_number: int,
        status: str,
        findings: str,
        score: float | None = None,
        evidence_quote: str | None = None,
        suggestions: str | None = None,
    ) -> str:
        # Validate
        if criterion_number not in CRITERIA_BY_NUMBER:
            return json.dumps({"error": f"Invalid criterion_number: {criterion_number}. Must be 1-15."})
        if status not in VALID_STATUSES:
            return json.dumps({"error": f"Invalid status '{status}'. Must be one of: {sorted(VALID_STATUSES)}"})
        if status != "not_applicable" and score is None:
            return json.dumps({"error": "score is required when status is not 'not_applicable'."})
        if score is not None and not (1.0 <= score <= 10.0):
            return json.dumps({"error": "score must be between 1.0 and 10.0."})

        # Check for duplicate (idempotent: allow re-evaluation)
        existing_result = await self._session.execute(
            select(CriterionCheck).where(
                CriterionCheck.analysis_job_id == self._job.id,
                CriterionCheck.criterion_number == criterion_number,
            )
        )
        existing = existing_result.scalar_one_or_none()

        criterion_def = CRITERIA_BY_NUMBER[criterion_number]

        if existing:
            # Update existing (agent correcting itself)
            existing.status = status
            existing.score = score
            existing.findings = findings
            existing.evidence_quote = evidence_quote
            existing.suggestions = suggestions
            check = existing
            action = "updated"
        else:
            check = CriterionCheck(
                analysis_job_id=self._job.id,
                criterion_number=criterion_number,
                criterion_name=criterion_def["name"],
                status=status,
                score=score,
                findings=findings,
                evidence_quote=evidence_quote,
                suggestions=suggestions,
            )
            self._session.add(check)
            action = "saved"

        await self._session.flush()
        await self._session.refresh(check)
        self._check_id_cache[criterion_number] = check.id

        # Update progress counter on the job
        result = await self._session.execute(
            select(CriterionCheck.id).where(
                CriterionCheck.analysis_job_id == self._job.id
            )
        )
        self._job.criteria_checked = len(result.fetchall())
        await self._session.flush()
        await self._session.commit()

        return json.dumps({
            "status": action,
            "criterion_number": criterion_number,
            "criterion_name": criterion_def["name"],
            "score": score,
            "criteria_checked": self._job.criteria_checked,
            "remaining": 15 - self._job.criteria_checked,
        })

    async def _propose_change(
        self,
        criterion_number: int,
        original_text: str,
        replacement_text: str,
        rationale: str,
        change_type: str = "rewrite",
    ) -> str:
        # Get or look up the criterion_check_id
        check_id = self._check_id_cache.get(criterion_number)
        if not check_id:
            result = await self._session.execute(
                select(CriterionCheck.id).where(
                    CriterionCheck.analysis_job_id == self._job.id,
                    CriterionCheck.criterion_number == criterion_number,
                )
            )
            row = result.scalar_one_or_none()
            if not row:
                return json.dumps({
                    "error": (
                        f"Criterion {criterion_number} must be marked with mark_criterion() "
                        "before proposing changes for it."
                    )
                })
            check_id = row
            self._check_id_cache[criterion_number] = check_id

        # Validate original_text exists in article (for non-add changes)
        if change_type != "add" and original_text and original_text not in self._markdown:
            logger.warning(
                "propose_change: original_text not found verbatim in article (criterion %d)",
                criterion_number,
            )
            # Don't reject — the AI might have slightly reformatted quotes; warn only
            found_in_article = False
        else:
            found_in_article = True

        change = ProposedChange(
            analysis_job_id=self._job.id,
            criterion_check_id=check_id,
            original_text=original_text,
            replacement_text=replacement_text,
            rationale=rationale,
            change_type=change_type,
        )
        self._session.add(change)
        await self._session.flush()
        await self._session.commit()

        return json.dumps({
            "status": "saved",
            "change_id": str(change.id),
            "criterion_number": criterion_number,
            "change_type": change_type,
            "found_verbatim_in_article": found_in_article,
        })

    async def _complete_analysis(self, summary: str) -> str:
        """Tool handler: requires all 15 criteria (legacy/monolithic path)."""
        return await self.finalize_analysis(summary, allow_partial=False)

    # ── Orchestration helpers (used by the modular AgentLoop) ──────────────────

    async def checked_criterion_numbers(self) -> set[int]:
        """Return the set of criterion numbers already persisted for this job."""
        result = await self._session.execute(
            select(CriterionCheck.criterion_number).where(
                CriterionCheck.analysis_job_id == self._job.id
            )
        )
        return {row[0] for row in result.fetchall()}

    async def finalize_analysis(self, summary: str, *, allow_partial: bool = False) -> str:
        """
        Compute the weighted overall score and finalize the job.

        With ``allow_partial=False`` (legacy tool path) all 15 criteria are
        required. With ``allow_partial=True`` (modular orchestrator) the score
        is computed over whatever criteria were successfully evaluated, so a
        single failed group degrades gracefully instead of aborting everything.
        """
        result = await self._session.execute(
            select(CriterionCheck).where(
                CriterionCheck.analysis_job_id == self._job.id
            )
        )
        checks = result.scalars().all()

        if not allow_partial and len(checks) < 15:
            missing = sorted(set(range(1, 16)) - {c.criterion_number for c in checks})
            return json.dumps({
                "error": (
                    f"Cannot complete analysis: {len(missing)} criteria still pending: {missing}. "
                    "Evaluate all criteria first."
                )
            })

        if not checks:
            return json.dumps({
                "error": "Cannot finalize: no criteria were evaluated."
            })

        # Compute weighted overall score (0-100 scale) over applicable criteria.
        weighted_sum = 0.0
        applicable_weight = 0.0
        for check in checks:
            if check.status == "not_applicable" or check.score is None:
                continue
            criterion = CRITERIA_BY_NUMBER.get(check.criterion_number)
            if criterion:
                weight = criterion["weight"]
                # score is 1-10; normalize to 0-100 then weight it
                weighted_sum += (check.score / 10.0) * 100 * weight
                applicable_weight += weight

        overall_score = (weighted_sum / applicable_weight) if applicable_weight > 0 else 0.0

        # Finalize job
        self._job.overall_score = round(overall_score, 2)
        self._job.summary = summary
        self._job.status = "completed"
        self._job.completed_at = datetime.now(timezone.utc)
        await self._session.flush()
        await self._session.commit()

        return json.dumps({
            "status": "analysis_complete",
            "overall_score": round(overall_score, 2),
            "criteria_evaluated": len(checks),
            "partial": len(checks) < 15,
            "message": "Analysis finalized successfully.",
        })
