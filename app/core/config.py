"""Application configuration via environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    # App
    APP_NAME: str = "Web Monitor"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./webmonitor.db"

    # Groq LLM
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.1-8b-instant"
    GROQ_TIMEOUT: int = 30
    GROQ_MAX_TOKENS: int = 512

    # Monitoring
    MAX_URLS_PER_PROJECT: int = 8
    MIN_URLS_PER_PROJECT: int = 3
    MAX_CHECK_RUNS_PER_LINK: int = 5
    FETCH_TIMEOUT: int = 30
    SUMMARY_MAX_WORDS: int = 200

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
