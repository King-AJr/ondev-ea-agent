"""Application settings, loaded from environment variables / .env.

Every module that needs configuration (API keys, model names, etc.) should
read it from a `Settings` instance rather than calling `os.environ` directly,
so all config is declared and validated in one place.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized app configuration.

    Values are read from environment variables (or a local `.env` file, see
    `.env.example`). Fields are grouped by the module that introduces them.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Module 4: LLM ---
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"
    anthropic_temperature: float = 0.0
    anthropic_max_tokens: int = 1024

    # --- Module 5: Google (Gmail + Calendar) ---
    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""

    # --- Module 5: Tavily ---
    tavily_api_key: str = ""

    # --- Module 5: Telegram ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # --- Module 6: Pinecone RAG ---
    pinecone_api_key: str = ""
    pinecone_index_name: str = "ea-agent-knowledge"
    openai_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (env vars are read once per process)."""
    return Settings()
