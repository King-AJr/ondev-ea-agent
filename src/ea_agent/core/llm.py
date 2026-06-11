"""Factory for the chat model used by every agent.

All agents (the supervisor and the five specialists) should construct their
LLM via `get_llm()` rather than instantiating `ChatAnthropic` directly, so
model choice, temperature, and token limits stay centralized and consistent.
"""

from langchain_anthropic import ChatAnthropic

from ea_agent.core.config import get_settings


def get_llm(**overrides: object) -> ChatAnthropic:
    """Return a configured Anthropic chat model.

    Args:
        **overrides: optional kwargs (e.g. `temperature=0.7`) that override
            the defaults from `Settings` for this specific model instance.
    """
    settings = get_settings()
    params: dict[str, object] = {
        "model": settings.anthropic_model,
        "temperature": settings.anthropic_temperature,
        "max_tokens": settings.anthropic_max_tokens,
        "api_key": settings.anthropic_api_key,
    }
    params.update(overrides)
    return ChatAnthropic(**params)
