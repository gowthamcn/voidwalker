"""Application configuration using Pydantic Settings.

Settings are loaded from environment variables and an optional ``.env`` file.
No credentials are hardcoded; hosted API access is never assumed.

Phase 1 fields are preserved for backward compatibility. Phase 2 fields use
the new naming convention; compatibility properties map old names to new ones.
"""

from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """VOIDWALKER application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── AI provider configuration (Phase 1 fields preserved) ──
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

    # ── AI provider configuration (Phase 2 fields) ──
    default_model_provider: str = Field(
        default="ollama",
        description="Default inference provider: ollama or hosted",
    )
    hosted_model_base_url: str | None = Field(
        default=None,
        description="Hosted OpenAI-compatible API base URL (optional)",
    )
    hosted_model_name: str | None = Field(
        default=None,
        description="Hosted model name (required when hosted provider is selected)",
    )
    hosted_model_api_key: str | None = Field(
        default=None,
        description="Hosted model API key (required when hosted provider is selected; never hardcoded)",
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature",
    )
    request_timeout: int = Field(
        default=120,
        gt=0,
        description="Request timeout in seconds",
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        description="Maximum number of retry attempts for model provider calls",
    )
    orchestrator_max_retries: int = Field(
        default=3,
        ge=0,
        description="Maximum number of retry attempts for graph execution",
    )

    # ── Logging ──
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

    # ── Data ──
    data_dir: str = Field(
        default="data",
        description="Application data directory",
    )

    @model_validator(mode="after")
    def _sync_legacy_fields(self) -> Settings:
        """Sync legacy Phase 1 field names with Phase 2 names.

        Phase 2 names are the source of truth. If a Phase 1 field is set
        but its Phase 2 counterpart is not, the value is copied over.
        If both are set, the Phase 2 value wins.
        """
        # Sync default_provider <-> default_model_provider
        if self.default_provider != "ollama" and self.default_model_provider == "ollama":
            self.default_model_provider = self.default_provider
        elif self.default_model_provider != "ollama" and self.default_provider == "ollama":
            self.default_provider = self.default_model_provider

        # Sync openai_api_key <-> hosted_model_api_key
        if self.openai_api_key and not self.hosted_model_api_key:
            self.hosted_model_api_key = self.openai_api_key
        elif self.hosted_model_api_key and not self.openai_api_key:
            self.openai_api_key = self.hosted_model_api_key

        # Sync openai_base_url <-> hosted_model_base_url
        if self.openai_base_url and not self.hosted_model_base_url:
            self.hosted_model_base_url = self.openai_base_url
        elif self.hosted_model_base_url and not self.openai_base_url:
            self.openai_base_url = self.hosted_model_base_url

        return self

    @property
    def default_model(self) -> str:
        """Return the default model name for the configured provider.

        For Ollama: returns ``ollama_model``.
        For hosted: returns ``hosted_model_name`` if set.
        """
        provider = self.default_model_provider.strip().lower()
        if provider == "hosted":
            return self.hosted_model_name or ""
        return self.ollama_model


def get_settings() -> Settings:
    """Return a Settings instance.

    Called once at application startup. Tests construct ``Settings()``
    directly to avoid shared-state issues.
    """
    return Settings()
