"""Factory — returns the correct provider adapter from a client config dict."""
from __future__ import annotations

from app.utils.ai_providers.base import BaseAIProvider


def build_provider(client_config: dict[str, str]) -> BaseAIProvider:
    """
    Instantiate the right AI provider adapter.

    Args:
        client_config: Dict returned by AIKeyService.get_active_client_config()
                       Keys: provider, api_key, model_id, base_url

    Returns:
        Concrete BaseAIProvider ready to call chat_with_tools().
    """
    provider = client_config["provider"]
    api_key = client_config["api_key"]
    model_id = client_config["model_id"]
    base_url = client_config.get("base_url") or None

    if provider == "anthropic":
        from app.utils.ai_providers.anthropic_provider import AnthropicProvider
        return AnthropicProvider(api_key=api_key, model_id=model_id)

    # All other providers are OpenAI-compatible
    from app.utils.ai_providers.openai_compat import OpenAICompatProvider
    return OpenAICompatProvider(
        api_key=api_key,
        model_id=model_id,
        base_url=base_url,
    )
