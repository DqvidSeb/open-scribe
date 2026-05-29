"""Factory that returns the configured AI provider client."""
from app.core.config import settings


def get_ai_client():  # type: ignore[return]
    """
    Return the appropriate AI client based on AI_PROVIDER setting.

    TODO: implement OpenAI, Anthropic, and Ollama adapters with a
    common interface: async complete(system: str, user: str) -> str
    """
    provider = settings.AI_PROVIDER.lower()

    if provider == "openai":
        raise NotImplementedError("OpenAI adapter pending")
    elif provider == "anthropic":
        raise NotImplementedError("Anthropic adapter pending")
    elif provider == "ollama":
        raise NotImplementedError("Ollama adapter pending")
    else:
        raise ValueError(f"Unknown AI provider: {provider}")
