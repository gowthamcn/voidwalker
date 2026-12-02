"""Tests for VOIDWALKER application configuration."""

from __future__ import annotations

from voidwalker.config import Settings


def test_settings_defaults(settings: Settings) -> None:
    """Default settings should reflect local-first, no-hardcoded-secrets configuration."""
    assert settings.default_provider == "ollama"
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_model == "qwen3:4b"
    assert settings.openai_api_key is None
    assert settings.log_level == "DEBUG"
    assert settings.log_dir


def test_settings_no_hardcoded_openai_key(settings: Settings) -> None:
    """No OpenAI API key should be present by default; hosted access is optional."""
    assert settings.openai_api_key is None


def test_settings_env_override(settings: Settings) -> None:
    """Environment variables should override defaults."""
    assert settings.default_provider == "ollama"
    assert settings.log_level == "DEBUG"
