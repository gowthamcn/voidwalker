"""Application configuration using Pydantic Settings.

Settings are loaded from environment variables and an optional ``.env`` file.
No credentials are hardcoded; hosted API access is never assumed.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """VOIDWALKER application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI provider configuration
    default_provider: str = Field(
        default="ollama",
        description="Default inference provider: ollama or openai-compatible",
    )
    openai_api_key: str | None = Field(
        default=None,
        description="OpenAI-compatible API key (optional; never hardcoded)",
    )
    openai_base_url: str | None = Field(
        default=None,
        description="OpenAI-compatible API base URL (optional)",
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Ollama base URL",
    )
    ollama_model: str = Field(
        default="qwen3:4b",
        description="Ollama model name",
    )

    # Logging
    log_level: str = Field(
        default="INFO",
        description="Logging level",
    )
    log_dir: str = Field(
        default="logs",
        description="Log directory",
    )
    log_file: str = Field(
        default="voidwalker.log",
        description="Log file name",
    )

    # Data
    data_dir: str = Field(
        default="data",
        description="Application data directory",
    )


def get_settings() -> Settings:
    """Return a Settings instance.

    Called once at application startup. Tests construct ``Settings()``
    directly to avoid shared-state issues.
    """
    return Settings()
