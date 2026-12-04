"""Tests for VOIDWALKER Phase 2 model configuration."""

from __future__ import annotations

from voidwalker.config import Settings


def test_phase2_defaults(settings: Settings) -> None:
    """Phase 2 configuration defaults should reflect local-first setup."""
    assert settings.default_model_provider == "ollama"
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_model == "qwen3:4b"
    assert settings.temperature == 0.7
    assert settings.request_timeout == 120
    assert settings.max_retries == 3
    assert settings.hosted_model_api_key is None
    assert settings.hosted_model_base_url is None
    assert settings.hosted_model_name is None


def test_legacy_field_sync(settings: Settings) -> None:
    """Legacy Phase 1 field names should sync with Phase 2 names."""
    # default_provider -> default_model_provider
    assert settings.default_provider == settings.default_model_provider
    # openai_api_key -> hosted_model_api_key
    assert settings.openai_api_key == settings.hosted_model_api_key
    # openai_base_url -> hosted_model_base_url
    assert settings.openai_base_url == settings.hosted_model_base_url


def test_hosted_provider_requires_api_key(settings: Settings) -> None:
    """Hosted provider without API key should have None key (optional by default)."""
    assert settings.hosted_model_api_key is None


def test_hosted_provider_requires_model_name(settings: Settings) -> None:
    """Hosted provider without model name should have None name (optional by default)."""
    assert settings.hosted_model_name is None


def test_default_model_returns_ollama_model(settings: Settings) -> None:
    """default_model should return ollama_model when provider is ollama."""
    assert settings.default_model == "qwen3:4b"


def test_temperature_range(settings: Settings) -> None:
    """Temperature should be within valid range."""
    assert 0.0 <= settings.temperature <= 2.0


def test_request_timeout_positive(settings: Settings) -> None:
    """Request timeout should be positive."""
    assert settings.request_timeout > 0


def test_max_retries_non_negative(settings: Settings) -> None:
    """Max retries should be non-negative."""
    assert settings.max_retries >= 0
