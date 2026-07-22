"""Factory for the chat model used by every agent.

All agents (the supervisor and the five specialists) should construct their
LLM via `get_llm()` rather than instantiating `ChatOpenAI` directly, so
model choice, temperature, and token limits stay centralized and consistent.
"""

from langchain_openai import ChatOpenAI

from ea_agent.core.config import get_settings


def get_llm(**overrides: object) -> ChatOpenAI:
    """Return a configured OpenAI chat model.

    Args:
        **overrides: optional kwargs (e.g. `temperature=0.7`) that override
            the defaults from `Settings` for this specific model instance.
    """
    settings = get_settings()
    params: dict[str, object] = {
        "model": settings.openai_model,
        "temperature": settings.openai_temperature,
        "max_tokens": settings.openai_max_tokens,
        "api_key": settings.openai_api_key,
    }
    params.update(overrides)
    return ChatOpenAI(**params)
