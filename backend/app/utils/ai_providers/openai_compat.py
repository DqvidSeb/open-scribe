"""
OpenAI-compatible provider adapter.

Works for: OpenAI, Groq, Gemini (via OpenAI-compat endpoint),
           xAI Grok, and Alibaba Qwen — all expose the OpenAI chat API.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from openai import AsyncOpenAI

from app.utils.ai_providers.base import AIResponse, BaseAIProvider, ToolCall

logger = logging.getLogger(__name__)


class OpenAICompatProvider(BaseAIProvider):
    """Adapter for any provider that speaks the OpenAI chat completions API."""

    def __init__(
        self,
        api_key: str,
        model_id: str,
        base_url: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self._model_id = model_id
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url or None,
            timeout=timeout,
        )

    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "auto",
    ) -> AIResponse:
        logger.debug("OpenAI-compat call: model=%s, messages=%d", self._model_id, len(messages))

        response = await self._client.chat.completions.create(
            model=self._model_id,
            messages=messages,  # type: ignore[arg-type]
            tools=tools,        # type: ignore[arg-type]
            tool_choice=tool_choice,  # type: ignore[arg-type]
        )

        choice = response.choices[0]
        message = choice.message

        tool_calls: list[ToolCall] = []
        if message.tool_calls:
            for tc in message.tool_calls:
                try:
                    arguments = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    logger.warning("Could not parse tool call arguments: %s", tc.function.arguments)
                    arguments = {}
                tool_calls.append(
                    ToolCall(id=tc.id, name=tc.function.name, arguments=arguments)
                )

        usage = response.usage
        return AIResponse(
            content=message.content,
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason or "stop",
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        )
