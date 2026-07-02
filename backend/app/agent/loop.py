"""
The modular agentic analysis orchestrator.

Instead of one giant conversation that holds the whole article and the history
of all 15 criteria, the analysis is split into section-scoped GROUPS. Each group
runs its own short, isolated tool-calling loop fed only with the relevant
section(s) of the article. This keeps per-call token usage bounded and lets the
system handle long (30+ page) articles without truncating content or blowing the
context window.

Flow:
1. For each group, build a focused prompt + the relevant section(s) and run a
   short loop until the group's criteria are all marked.
2. A single retry pass picks up any criteria left pending by a failed group.
3. The weighted score is computed deterministically and a final summary is
   generated from the per-criterion findings in one cheap call.

Every criterion is persisted immediately by the ToolExecutor, so the run is
fully resumable and a single failing group degrades gracefully.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.article_index import build_outline, gather_sections
from app.agent.groups import ANALYSIS_GROUPS, AnalysisGroup
from app.agent.prompts import build_group_system_prompt, build_summary_system_prompt
from app.agent.tool_executor import ToolExecutor
from app.agent.tools import GROUP_TOOLS
from app.core.academic_criteria import CRITERIA_BY_NUMBER
from app.models.analysis_job import AnalysisJob
from app.models.criterion_check import CriterionCheck
from app.utils.ai_providers.base import AIResponse, BaseAIProvider

logger = logging.getLogger(__name__)

# Safety limits
MAX_GROUP_ITERATIONS = 12       # max AI turns within a single group loop
MAX_TOTAL_TOKENS = 400_000      # cumulative safety cap across the whole run
ALL_CRITERIA = frozenset(range(1, 16))

# Context sizing (characters)
_GROUP_SECTION_CHARS = 24_000       # cap per matched section
_GROUP_TOTAL_CHARS = 40_000         # cap per group's combined context
_OUTLINE_TOTAL_CHARS = 14_000       # cap for transversal/fallback outline


class AgentLoop:
    """Drives the modular, group-by-group analysis."""

    def __init__(
        self,
        session: AsyncSession,
        provider: BaseAIProvider,
        analysis_job: AnalysisJob,
        markdown_content: str,
    ) -> None:
        self._session = session
        self._provider = provider
        self._job = analysis_job
        self._markdown = markdown_content
        self._executor = ToolExecutor(session, analysis_job, markdown_content)
        self._total_tokens = 0

    # ── Public entry point ──────────────────────────────────────────────────────

    async def run(self) -> None:
        """Execute the full modular analysis. Raises on unrecoverable error."""
        logger.info(
            "Modular agent loop starting: job=%s, article_chars=%d, groups=%d",
            self._job.id,
            len(self._markdown),
            len(ANALYSIS_GROUPS),
        )

        # 1. Run each group, skipping any whose criteria are already done.
        for group in ANALYSIS_GROUPS:
            checked = await self._executor.checked_criterion_numbers()
            pending = [n for n in group.criteria if n not in checked]
            if not pending:
                logger.info("Group '%s' already complete — skipping.", group.key)
                continue
            try:
                await self._run_group(group, pending)
            except Exception:
                logger.exception(
                    "Group '%s' failed; continuing with remaining groups.", group.key
                )

        # 2. Retry pass for any criteria left pending by a failed group.
        checked = await self._executor.checked_criterion_numbers()
        remaining = sorted(ALL_CRITERIA - checked)
        if remaining:
            logger.warning("Retrying %d pending criteria: %s", len(remaining), remaining)
            cleanup = AnalysisGroup(
                key="cleanup",
                label="Cleanup pass for pending criteria",
                criteria=tuple(remaining),
                transversal=True,
            )
            try:
                await self._run_group(cleanup, remaining)
            except Exception:
                logger.exception("Cleanup pass failed for criteria %s", remaining)

        # 3. Finalize: deterministic score + single summary call.
        checked = await self._executor.checked_criterion_numbers()
        if not checked:
            raise RuntimeError("Analysis produced no criterion evaluations.")

        summary = await self._generate_summary()
        result_str = await self._executor.finalize_analysis(summary, allow_partial=True)
        result = json.loads(result_str)
        if result.get("status") != "analysis_complete":
            raise RuntimeError(f"Finalization failed: {result}")

        logger.info(
            "Modular analysis complete: score=%.1f, criteria=%d/15, tokens=%d",
            result.get("overall_score", 0),
            result.get("criteria_evaluated", 0),
            self._total_tokens,
        )

    # ── Per-group loop ──────────────────────────────────────────────────────────

    async def _run_group(self, group: AnalysisGroup, pending: list[int]) -> None:
        """Run a short, isolated tool-calling loop for one group of criteria."""
        logger.info("Running group '%s' for criteria %s", group.key, pending)

        system_prompt = build_group_system_prompt(
            pending,
            article_language="auto",
            rewrite_mode=self._job.rewrite_mode,
        )
        context = self._build_group_context(group)
        user_message = (
            f"Evaluate criteria {pending} for the following article content. "
            f"Mark each one with mark_criterion(). If a relevant section appears to be "
            f"missing below, call get_article_section() to retrieve it.\n\n"
            f"---\n\n{context}"
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        target = set(pending)
        for iteration in range(1, MAX_GROUP_ITERATIONS + 1):
            response = await self._provider.chat_with_tools(
                messages=messages,
                tools=GROUP_TOOLS,
                tool_choice="auto",
            )
            self._account_tokens(response)

            messages.append(self._build_assistant_message(response))

            if not response.has_tool_calls:
                logger.info(
                    "Group '%s' stopped at iteration %d (no tool calls).",
                    group.key, iteration,
                )
                break

            for tool_call in response.tool_calls:
                result_str = await self._executor.execute(
                    tool_call.name, tool_call.arguments
                )
                messages.append(
                    self._build_tool_result_message(
                        tool_call.id, tool_call.name, result_str
                    )
                )

            checked = await self._executor.checked_criterion_numbers()
            if target.issubset(checked):
                logger.info(
                    "Group '%s' done in %d iterations.", group.key, iteration
                )
                break
        else:
            logger.warning(
                "Group '%s' hit max iterations (%d) without finishing.",
                group.key, MAX_GROUP_ITERATIONS,
            )

    # ── Context building ────────────────────────────────────────────────────────

    def _build_group_context(self, group: AnalysisGroup) -> str:
        """
        Build the minimal article context a group needs.

        Section-scoped groups get their matched sections; transversal groups
        (and any group whose sections can't be located) get a compact outline.
        """
        if not group.transversal and group.keywords:
            sections = gather_sections(
                self._markdown,
                list(group.keywords),
                max_chars_per_section=_GROUP_SECTION_CHARS,
                max_total_chars=_GROUP_TOTAL_CHARS,
            )
            if sections:
                return sections
            logger.info(
                "Group '%s': no section matched keywords; falling back to outline.",
                group.key,
            )

        outline = build_outline(self._markdown, max_total_chars=_OUTLINE_TOTAL_CHARS)
        return (
            "Structured outline of the full article (headings + opening of each section):\n\n"
            f"{outline}"
        )

    # ── Final summary ───────────────────────────────────────────────────────────

    async def _generate_summary(self) -> str:
        """Generate the editorial summary from persisted findings in one call."""
        digest = await self._build_findings_digest()
        messages = [
            {"role": "system", "content": build_summary_system_prompt("auto")},
            {
                "role": "user",
                "content": (
                    "Here are the per-criterion evaluation results. Write the final "
                    "editorial summary (300-500 words).\n\n" + digest
                ),
            },
        ]
        try:
            response = await self._provider.chat_with_tools(
                messages=messages,
                tools=GROUP_TOOLS,
                tool_choice="none",
            )
            self._account_tokens(response)
            if response.content and response.content.strip():
                return response.content.strip()
        except Exception:
            logger.exception("Summary generation failed; using fallback summary.")

        return self._fallback_summary_text()

    async def _build_findings_digest(self) -> str:
        result = await self._session.execute(
            select(CriterionCheck)
            .where(CriterionCheck.analysis_job_id == self._job.id)
            .order_by(CriterionCheck.criterion_number)
        )
        checks = result.scalars().all()
        lines: list[str] = []
        for c in checks:
            name = CRITERIA_BY_NUMBER.get(c.criterion_number, {}).get("name", c.criterion_name)
            score = "N/A" if c.score is None else f"{c.score:.1f}/10"
            findings = (c.findings or "")[:400]
            suggestions = (c.suggestions or "")[:250]
            block = (
                f"Criterion {c.criterion_number} — {name}\n"
                f"  Status: {c.status} | Score: {score}\n"
                f"  Findings: {findings}"
            )
            if suggestions:
                block += f"\n  Suggestions: {suggestions}"
            lines.append(block)
        return "\n\n".join(lines)

    def _fallback_summary_text(self) -> str:
        return (
            "Automated editorial summary could not be generated by the model. "
            "Please review the per-criterion findings for the detailed evaluation."
        )

    # ── Token accounting ────────────────────────────────────────────────────────

    def _account_tokens(self, response: AIResponse) -> None:
        self._total_tokens += response.input_tokens + response.output_tokens
        if self._total_tokens > MAX_TOTAL_TOKENS:
            raise RuntimeError(
                f"Token limit exceeded ({self._total_tokens} > {MAX_TOTAL_TOKENS})."
            )

    # ── Message builders ────────────────────────────────────────────────────────

    @staticmethod
    def _build_assistant_message(response: AIResponse) -> dict[str, Any]:
        if response.has_tool_calls:
            return {
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        },
                    }
                    for tc in response.tool_calls
                ],
            }
        return {"role": "assistant", "content": response.content or ""}

    @staticmethod
    def _build_tool_result_message(
        tool_call_id: str, tool_name: str, result: str
    ) -> dict[str, Any]:
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "name": tool_name,
            "content": result,
        }
