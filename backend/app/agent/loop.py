"""
The agentic analysis loop.

Runs the AI in a tool-calling loop until all 15 criteria are evaluated
and complete_analysis() is called. Every tool call persists state to DB
immediately, so the loop is fully resumable after a crash.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.prompts import build_system_prompt
from app.agent.tool_executor import ToolExecutor
from app.agent.tools import ANALYSIS_TOOLS
from app.models.analysis_job import AnalysisJob
from app.utils.ai_providers.base import AIResponse, BaseAIProvider

logger = logging.getLogger(__name__)

# Safety limits
MAX_ITERATIONS = 80      # max AI turns (tool call + response) before aborting
MAX_TOTAL_TOKENS = 400_000  # abort if cumulative token use exceeds this


class AgentLoop:
    """
    Drives the agentic analysis conversation.

    The loop:
    1. Builds the initial message (system prompt + article)
    2. Calls the AI
    3. Executes tool calls via ToolExecutor
    4. Appends tool results to conversation history
    5. Calls the AI again
    6. Repeats until complete_analysis() is called or limits are hit
    """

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

    async def run(self) -> None:
        """Execute the full agentic loop. Raises on unrecoverable error."""
        messages: list[dict[str, Any]] = self._build_initial_messages()
        total_tokens = 0
        iteration = 0
        analysis_complete = False

        logger.info(
            "Agent loop starting: job=%s, article_chars=%d",
            self._job.id,
            len(self._markdown),
        )

        while iteration < MAX_ITERATIONS and not analysis_complete:
            iteration += 1
            logger.info("Agent iteration %d/%d", iteration, MAX_ITERATIONS)

            response: AIResponse = await self._provider.chat_with_tools(
                messages=messages,
                tools=ANALYSIS_TOOLS,
                tool_choice="auto",
            )

            total_tokens += response.input_tokens + response.output_tokens
            logger.info(
                "AI response: finish_reason=%s, tool_calls=%d, tokens=%d (total=%d)",
                response.finish_reason,
                len(response.tool_calls),
                response.input_tokens + response.output_tokens,
                total_tokens,
            )

            if total_tokens > MAX_TOTAL_TOKENS:
                raise RuntimeError(
                    f"Token limit exceeded ({total_tokens} > {MAX_TOTAL_TOKENS}). "
                    "Article may be too long for this model's context window."
                )

            # Append assistant turn to history
            messages.append(self._build_assistant_message(response))

            if not response.has_tool_calls:
                # AI finished without calling complete_analysis — unusual
                if response.finish_reason in ("stop", "end_turn"):
                    logger.warning(
                        "Agent stopped without calling complete_analysis (iteration %d). "
                        "Checked criteria: %d/15",
                        iteration,
                        self._job.criteria_checked,
                    )
                    # If enough criteria are done, try to force completion
                    if self._job.criteria_checked >= 14:
                        await self._force_complete(messages)
                    else:
                        raise RuntimeError(
                            "Agent stopped prematurely with only "
                            f"{self._job.criteria_checked}/15 criteria evaluated."
                        )
                break

            # Execute each tool call
            tool_result_messages: list[dict[str, Any]] = []
            for tool_call in response.tool_calls:
                result_str = await self._executor.execute(
                    tool_call.name, tool_call.arguments
                )
                tool_result_messages.append(
                    self._build_tool_result_message(tool_call.id, tool_call.name, result_str)
                )

                if tool_call.name == "complete_analysis":
                    result_data = json.loads(result_str)
                    if result_data.get("status") == "analysis_complete":
                        analysis_complete = True
                        logger.info(
                            "Analysis complete: score=%.1f, iterations=%d, tokens=%d",
                            result_data.get("overall_score", 0),
                            iteration,
                            total_tokens,
                        )

            messages.extend(tool_result_messages)

            if analysis_complete:
                break

        if not analysis_complete and iteration >= MAX_ITERATIONS:
            raise RuntimeError(
                f"Agent loop exceeded maximum iterations ({MAX_ITERATIONS}) "
                "without completing the analysis."
            )

        logger.info("Agent loop finished in %d iterations", iteration)

    # ── Message builders ──────────────────────────────────────────────────────

    def _build_initial_messages(self) -> list[dict[str, Any]]:
        system_prompt = build_system_prompt(
            article_language="auto",
            rewrite_mode=self._job.rewrite_mode,
        )

        # Truncate article if extremely long (>100k chars) to protect context
        article_content = self._markdown
        if len(article_content) > 100_000:
            article_content = article_content[:100_000]
            logger.warning(
                "Article truncated to 100k chars for initial message. "
                "Agent can retrieve sections with get_article_section()."
            )

        user_message = (
            f"Please analyze the following academic article. "
            f"Start by calling get_pending_criteria() to confirm your starting point, "
            f"then evaluate all 15 criteria systematically.\n\n"
            f"---\n\n{article_content}"
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

    @staticmethod
    def _build_assistant_message(response: AIResponse) -> dict[str, Any]:
        """Build the assistant message to append to history."""
        if response.has_tool_calls:
            # Include both text (if any) and tool calls
            content: Any = []
            if response.content:
                content.append({"type": "text", "text": response.content})
            for tc in response.tool_calls:
                content.append({
                    "type": "tool_use",
                    "id": tc.id,
                    "name": tc.name,
                    "input": tc.arguments,
                })
            # For OpenAI-format providers, use the tool_calls field format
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

    async def _force_complete(self, messages: list[dict[str, Any]]) -> None:
        """
        Nudge the agent to call complete_analysis() if it stopped early
        but has evaluated enough criteria.
        """
        messages.append({
            "role": "user",
            "content": (
                "You have evaluated most criteria. Please call get_pending_criteria() "
                "to check remaining ones, evaluate any missing, then call complete_analysis()."
            ),
        })
        response = await self._provider.chat_with_tools(
            messages=messages,
            tools=ANALYSIS_TOOLS,
            tool_choice="required",
        )
        messages.append(self._build_assistant_message(response))
        for tc in response.tool_calls:
            result_str = await self._executor.execute(tc.name, tc.arguments)
            messages.append(self._build_tool_result_message(tc.id, tc.name, result_str))
