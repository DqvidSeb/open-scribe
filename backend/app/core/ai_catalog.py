"""
Static catalog of supported AI providers and their models.

Only models with VERIFIED tool/function calling support are listed here.
The analysis agent depends on tool calling — models without it will fail.

Sources verified on 2026-05-29:
  • OpenAI:    https://platform.openai.com/docs/models
  • Anthropic: https://docs.anthropic.com/en/docs/about-claude/models
  • Groq:      https://console.groq.com/docs/tool-use/overview
  • Gemini:    https://ai.google.dev/gemini-api/docs/models
  • xAI Grok:  https://docs.x.ai/developers/models
  • Qwen:      https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope

To add a new model: append to the models list of the relevant provider.
To add a new provider: add a new key with display_name and models list,
then add the value to the Provider enum in app/models/api_key.py.
"""
from __future__ import annotations

from typing import TypedDict


class ModelEntry(TypedDict):
    id: str
    display_name: str
    context_window: int            # tokens — useful for chunking long articles
    supports_tool_calling: bool    # all entries here are True; explicit for safety checks


class ProviderEntry(TypedDict):
    display_name: str
    base_url: str | None   # None = use SDK default
    models: list[ModelEntry]


CATALOG: dict[str, ProviderEntry] = {
    # ── OpenAI ────────────────────────────────────────────────────────────────
    # Verified 2026-05-29: gpt-5.4 family — all support function calling.
    # gpt-4-turbo / gpt-4o / o-series are no longer the current generation.
    "openai": {
        "display_name": "OpenAI",
        "base_url": None,   # uses AsyncOpenAI default (api.openai.com/v1)
        "models": [
            {
                "id": "gpt-5.4",
                "display_name": "GPT-5.4",
                "context_window": 1_000_000,
                "supports_tool_calling": True,
            },
            {
                "id": "gpt-5.4-mini",
                "display_name": "GPT-5.4 Mini",
                "context_window": 128_000,
                "supports_tool_calling": True,
            },
            {
                "id": "gpt-5.4-nano",
                "display_name": "GPT-5.4 Nano",
                "context_window": 32_000,
                "supports_tool_calling": True,
            },
        ],
    },

    # ── Anthropic ─────────────────────────────────────────────────────────────
    # Verified 2026-05-29: all Claude 4 series support tool use.
    # claude-opus-4 and claude-sonnet-4 (base, no version suffix) are deprecated.
    "anthropic": {
        "display_name": "Anthropic",
        "base_url": None,   # uses Anthropic SDK directly
        "models": [
            {
                "id": "claude-opus-4-6",
                "display_name": "Claude Opus 4.6",
                "context_window": 200_000,
                "supports_tool_calling": True,
            },
            {
                "id": "claude-opus-4-5",
                "display_name": "Claude Opus 4.5",
                "context_window": 200_000,
                "supports_tool_calling": True,
            },
            {
                "id": "claude-sonnet-4-6",
                "display_name": "Claude Sonnet 4.6",
                "context_window": 200_000,
                "supports_tool_calling": True,
            },
            {
                "id": "claude-sonnet-4-5",
                "display_name": "Claude Sonnet 4.5",
                "context_window": 200_000,
                "supports_tool_calling": True,
            },
            {
                "id": "claude-haiku-4-5-20251001",
                "display_name": "Claude Haiku 4.5",
                "context_window": 200_000,
                "supports_tool_calling": True,
            },
        ],
    },

    # ── Groq ──────────────────────────────────────────────────────────────────
    # Verified 2026-05-29 from console.groq.com/docs/tool-use/overview.
    # REMOVED: mixtral-8x7b-32768 and gemma2-9b-it — not listed as tool-calling
    # models in the official Groq tool-use documentation.
    "groq": {
        "display_name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "models": [
            {
                "id": "meta-llama/llama-4-scout-17b-16e-instruct",
                "display_name": "Llama 4 Scout 17B",
                "context_window": 10_000_000,
                "supports_tool_calling": True,
            },
            {
                "id": "llama-3.3-70b-versatile",
                "display_name": "Llama 3.3 70B Versatile",
                "context_window": 128_000,
                "supports_tool_calling": True,
            },
            {
                "id": "llama-3.1-8b-instant",
                "display_name": "Llama 3.1 8B Instant",
                "context_window": 128_000,
                "supports_tool_calling": True,
            },
            {
                "id": "qwen/qwen3-32b",
                "display_name": "Qwen3 32B (via Groq)",
                "context_window": 32_768,
                "supports_tool_calling": True,
            },
            {
                "id": "openai/gpt-oss-120b",
                "display_name": "GPT OSS 120B (via Groq)",
                "context_window": 128_000,
                "supports_tool_calling": True,
            },
            {
                "id": "openai/gpt-oss-20b",
                "display_name": "GPT OSS 20B (via Groq)",
                "context_window": 128_000,
                "supports_tool_calling": True,
            },
        ],
    },

    # ── Google Gemini ─────────────────────────────────────────────────────────
    # Verified 2026-05-29 from ai.google.dev/gemini-api/docs/models.
    # CRITICAL: gemini-2.0-flash is DEPRECATED and shuts down June 1 2026 — removed.
    # gemini-2.0-flash-lite also deprecated. Gemini 3 series is now current.
    # gemini-2.5 series is still active (not deprecated).
    "gemini": {
        "display_name": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "models": [
            {
                "id": "gemini-3.5-flash",
                "display_name": "Gemini 3.5 Flash",
                "context_window": 1_048_576,
                "supports_tool_calling": True,
            },
            {
                "id": "gemini-3.1-pro-preview",
                "display_name": "Gemini 3.1 Pro (Preview)",
                "context_window": 1_048_576,
                "supports_tool_calling": True,
            },
            {
                "id": "gemini-3.1-flash-lite",
                "display_name": "Gemini 3.1 Flash-Lite",
                "context_window": 1_048_576,
                "supports_tool_calling": True,
            },
            {
                "id": "gemini-2.5-pro",
                "display_name": "Gemini 2.5 Pro",
                "context_window": 1_048_576,
                "supports_tool_calling": True,
            },
            {
                "id": "gemini-2.5-flash",
                "display_name": "Gemini 2.5 Flash",
                "context_window": 1_048_576,
                "supports_tool_calling": True,
            },
            {
                "id": "gemini-2.5-flash-lite",
                "display_name": "Gemini 2.5 Flash-Lite",
                "context_window": 1_048_576,
                "supports_tool_calling": True,
            },
        ],
    },

    # ── xAI Grok ──────────────────────────────────────────────────────────────
    # Verified 2026-05-29 from docs.x.ai/developers/models.
    # All previous Grok models (grok-3, grok-3-mini, grok-2) were retired May 15 2026.
    # grok-4.3 is the only current text model; function calling explicitly supported.
    "grok": {
        "display_name": "xAI Grok",
        "base_url": "https://api.x.ai/v1",
        "models": [
            {
                "id": "grok-4.3",
                "display_name": "Grok 4.3",
                "context_window": 1_000_000,
                "supports_tool_calling": True,
            },
        ],
    },

    # ── Alibaba Qwen ──────────────────────────────────────────────────────────
    # Verified 2026-05-29 from Alibaba Cloud Model Studio OpenAI compat docs.
    # Tool calling explicitly documented for qwen-turbo, qwen-plus, qwen-max series.
    # qwen3-max, qwen3.5-plus, qwen3.5-flash are listed in the OpenAI compat model
    # list (international region) and inherit tool-calling support.
    "qwen": {
        "display_name": "Alibaba Qwen",
        "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "models": [
            {
                "id": "qwen3-max",
                "display_name": "Qwen3 Max",
                "context_window": 131_072,
                "supports_tool_calling": True,
            },
            {
                "id": "qwen3.5-plus",
                "display_name": "Qwen3.5 Plus",
                "context_window": 131_072,
                "supports_tool_calling": True,
            },
            {
                "id": "qwen3.5-flash",
                "display_name": "Qwen3.5 Flash",
                "context_window": 131_072,
                "supports_tool_calling": True,
            },
            {
                "id": "qwen-plus",
                "display_name": "Qwen Plus",
                "context_window": 131_072,
                "supports_tool_calling": True,
            },
            {
                "id": "qwen-turbo",
                "display_name": "Qwen Turbo",
                "context_window": 1_000_000,
                "supports_tool_calling": True,
            },
            {
                "id": "qwq-plus",
                "display_name": "QwQ Plus (Reasoning)",
                "context_window": 131_072,
                "supports_tool_calling": True,
            },
        ],
    },
}

# ── Helpers ───────────────────────────────────────────────────────────────────

SUPPORTED_PROVIDERS: frozenset[str] = frozenset(CATALOG.keys())


def get_provider(provider: str) -> ProviderEntry:
    if provider not in CATALOG:
        raise ValueError(f"Unknown provider '{provider}'. Supported: {sorted(SUPPORTED_PROVIDERS)}")
    return CATALOG[provider]


def get_model(provider: str, model_id: str) -> ModelEntry:
    entry = get_provider(provider)
    for model in entry["models"]:
        if model["id"] == model_id:
            return model
    valid = [m["id"] for m in entry["models"]]
    raise ValueError(f"Model '{model_id}' not found for provider '{provider}'. Valid: {valid}")


def validate_provider_model(provider: str, model_id: str) -> None:
    """Raise ValueError if provider or model_id are not in the catalog."""
    get_model(provider, model_id)


def requires_tool_calling(provider: str, model_id: str) -> None:
    """
    Raise ValueError if the model does not support tool/function calling.

    All models currently in the catalog do support tool calling, but this
    guard exists to catch catalog mistakes and future additions that might
    slip in without the flag set correctly.
    """
    model = get_model(provider, model_id)
    if not model.get("supports_tool_calling", False):
        raise ValueError(
            f"Model '{model_id}' from provider '{provider}' does not support "
            "tool calling, which is required for agentic analysis. "
            "Please select a different model."
        )
