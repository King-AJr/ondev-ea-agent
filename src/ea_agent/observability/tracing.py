"""Langfuse tracing integration for LangGraph/LangChain runs.

Langfuse is an open-source LLM observability platform.  When configured,
every supervisor agent run produces a trace in the Langfuse dashboard showing
the full chain: supervisor → specialist tool → LLM call → result.

Configuration (add to .env):
    LANGFUSE_PUBLIC_KEY=pk-lf-...
    LANGFUSE_SECRET_KEY=sk-lf-...
    LANGFUSE_HOST=https://cloud.langfuse.com   # default; change for self-hosted

When these vars are absent the function returns None and all callers skip
tracing silently — the app works identically without Langfuse.
"""

import logging

logger = logging.getLogger(__name__)


def get_langfuse_handler():
    """Return a LangChain-compatible Langfuse callback handler, or None.

    The handler is injected into the LangGraph runnable config so every LLM
    call inside the agent automatically records its prompt, completion, token
    counts, and latency to the Langfuse project.
    """
    from ea_agent.core.config import get_settings

    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None

    try:
        from langfuse.langchain import CallbackHandler

        return CallbackHandler(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    except Exception:
        logger.warning("Langfuse handler could not be created; tracing disabled", exc_info=True)
        return None
