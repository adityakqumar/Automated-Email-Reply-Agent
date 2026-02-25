"""
Application configuration loaded from environment variables.

Uses pydantic-settings to validate and type-check all config values.
The .env file is loaded automatically from the backend directory.
"""

from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """Central configuration for the Email Reply Agent."""

    # ── OpenAI ────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "llama-3.3-70b-versatile"
    OPENAI_BASE_URL: str = "https://api.groq.com/openai/v1"

    # ── LLM Resilience ────────────────────────────────────────────────────
    LLM_MAX_RETRIES: int = 3            # Number of retry attempts
    LLM_RETRY_BACKOFF: float = 2.0      # Exponential backoff base (seconds)
    LLM_TIMEOUT: int = 30               # Request timeout (seconds)

    # ── LLM Temperature per task ──────────────────────────────────────────
    LLM_CLASSIFICATION_TEMP: float = 0.1   # Low temp → deterministic classification
    LLM_REPLY_TEMP: float = 0.7            # Higher temp → natural-sounding replies

    # ── Database ──────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./email_agent.db"

    # ── CORS ──────────────────────────────────────────────────────────────
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # ── General ───────────────────────────────────────────────────────────
    APP_NAME: str = "AI Email Reply Agent"
    DEBUG: bool = True

    # ── Email Integration (IMAP/SMTP) ─────────────────────────────────────
    EMAIL_ADDRESS: str = ""
    EMAIL_PASSWORD: str = ""
    IMAP_SERVER: str = "imap.gmail.com"
    SMTP_SERVER: str = "smtp.gmail.com"
    SMTP_PORT: int = 587

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse the comma-separated CORS origins into a list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Singleton settings instance used across the app
settings = Settings()
