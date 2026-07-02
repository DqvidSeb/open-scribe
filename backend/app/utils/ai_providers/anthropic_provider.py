"""
Anthropic provider adapter.

Uses the Anthropic SDK directly (different from OpenAI format).
Translates to/from the unified BaseAIProvider interface.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import anthropic

from app.utils.ai_providers.base import AIResponse, BaseAIProvider, ToolCall

logger = logging.getLogger(__name__)


class AnthropicProvider(BaseAIProvider):
    """Adapter for Anthropic Claude models."""

    def __init__(
        self,
        api_key: str,
        model_id: str,
        max_tokens: int = 8096,
        timeout: float = 120.0,
    ) -> None:
        self._model_id = model_id
        self._max_tokens = max_tokens
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "auto",
    ) -> AIResponse:
        logger.debug("Anthropic call: model=%s, messages=%d", self._model_id, len(messages))

        # Extract system prompt from messages (Anthropic sends it separately)
        system_content = ""
        anthropic_messages: list[dict[str, Any]] = []
        for msg in messages:
            if msg["role"] == "system":
                system_content = msg["content"] if isinstance(msg["content"], str) else ""
            else:
                anthropic_messages.append(self._convert_message(msg))

        # Convert OpenAI tool format → Anthropic tool format
        anthropic_tools = [self._convert_tool(t) for t in tools]

        # Map tool_choice
        if tool_choice == "required":
            anthropic_tool_choice: dict[str, Any] = {"type": "any"}
        elif tool_choice == "none":
            anthropic_tool_choice = {"type": "none"}  # type: ignore[assignment]
        else:
            anthropic_tool_choice = {"type": "auto"}

        response = await self._client.messages.create(
            model=self._model_id,
            max_tokens=self._max_tokens,
            system=system_content,
            messages=anthropic_messages,
            tools=anthropic_tools,  # type: ignore[arg-type]
            tool_choice=anthropic_tool_choice,  # type: ignore[arg-type]
        )

        # Extract text content
        text_content: str | None = None
        tool_calls: list[ToolCall] = []

        for block in response.content:
            if block.type == "text":
                text_content = block.text
            elif block.type == "tool_use":
                tool_calls.append(
                    ToolCall(
                        id=block.id,
                        name=block.name,
                        arguments=block.input if isinstance(block.input, dict) else {},
                    )
                )

        finish_reason = response.stop_reason or "end_turn"

        return AIResponse(
            content=text_content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

    # ── Format converters ─────────────────────────────────────────────────────

    @staticmethod
    def _convert_message(msg: dict[str, Any]) -> dict[str, Any]:
        """Convert OpenAI message format to Anthropic format."""
        role = msg["role"]
        content = msg["content"]

        # tool result messages
        if role == "tool":
            return {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": msg.get("tool_call_id", ""),
                        "content": content if isinstance(content, str) else json.dumps(content),
                    }
                ],
            }

        # assistant messages already expressed as Anthropic content blocks
        if role == "assistant" and isinstance(content, list):
            anthropic_content = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        anthropic_content.append({"type": "text", "text": block["text"]})
                    elif block.get("type") == "tool_use":
                        anthropic_content.append(block)
            return {"role": "assistant", "content": anthropic_content}

        # assistant messages in OpenAI format (string content + tool_calls field)
        if role == "assistant" and msg.get("tool_calls"):
            anthropic_content = []
            if isinstance(content, str) and content.strip():
                anthropic_content.append({"type": "text", "text": content})
            for tc in msg["tool_calls"]:
                fn = tc.get("function", {})
                raw_args = fn.get("arguments", "{}")
                try:
                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError:
                    parsed_args = {}
                anthropic_content.append({
                    "type": "tool_use",
                    "id": tc.get("id", ""),
                    "name": fn.get("name", ""),
                    "input": parsed_args,
                })
            return {"role": "assistant", "content": anthropic_content}

        return {"role": role, "content": content}

    @staticmethod
    def _convert_tool(tool: dict[str, Any]) -> dict[str, Any]:
        """Convert OpenAI tool format to Anthropic tool format."""
        fn = tool.get("function", tool)
        return {
            "name": fn["name"],
            "description": fn.get("description", ""),
            "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
        }
