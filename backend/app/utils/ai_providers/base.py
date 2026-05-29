"""Abstract interface all AI provider adapters must implement."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Message:
    """Unified message format across providers."""

    def __init__(self, role: str, content: str | list[dict[str, Any]]) -> None:
        self.role = role
        self.content = content


class ToolCall:
    """Represents a tool call requested by the AI."""

    def __init__(self, id: str, name: str, arguments: dict[str, Any]) -> None:
        self.id = id
        self.name = name
        self.arguments = arguments


class AIResponse:
    """Unified response from any provider."""

    def __init__(
        self,
        content: str | None,
        tool_calls: list[ToolCall],
        finish_reason: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
    ) -> None:
        self.content = content
        self.tool_calls = tool_calls
        self.finish_reason = finish_reason
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class BaseAIProvider(ABC):
    """
    Abstract base for all AI provider adapters.

    All adapters expose a single async method: chat_with_tools().
    The agent loop talks only to this interface — it is unaware of
    which provider is being used.
    """

    @abstractmethod
    async def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str = "auto",
    ) -> AIResponse:
        """
        Send messages + tool definitions to the AI and return its response.

        Args:
            messages:    Conversation history in OpenAI message format.
            tools:       Tool definitions in OpenAI tool format.
            tool_choice: 'auto' | 'required' | 'none'

        Returns:
            AIResponse with content and/or tool_calls.
        """
        ...
