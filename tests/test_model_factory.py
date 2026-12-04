"""Unit tests for VOIDWALKER model factory using mocks.

All tests are independent of external services.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from voidwalker.config import Settings
from voidwalker.errors import (
    MissingCredentialError,
    ProviderInitializationError,
    UnsupportedProviderError,
)
from voidwalker.model_factory import create_model, is_provider_supported
from voidwalker.models import ModelProvider
from voidwalker.providers.hosted import HostedProvider
from voidwalker.providers.ollama import OllamaProvider


def test_create_ollama_provider(settings: Settings) -> None:
    """Factory should create an OllamaProvider for the ollama provider."""
    provider = create_model(settings)
    assert isinstance(provider, OllamaProvider)
    assert provider.provider_name == ModelProvider.OLLAMA
    assert provider.model_name == "qwen3:4b"


def test_create_hosted_provider_missing_credentials(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Factory should raise MissingCredentialError for hosted without credentials."""
    monkeypatch.setenv("DEFAULT_MODEL_PROVIDER", "hosted")
    monkeypatch.delenv("HOSTED_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("HOSTED_MODEL_NAME", raising=False)

    # Re-create settings to pick up env changes
    new_settings = Settings()

    with pytest.raises(MissingCredentialError):
        create_model(new_settings)


def test_create_hosted_provider_with_credentials(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Factory should create a HostedProvider when credentials are present."""
    monkeypatch.setenv("DEFAULT_MODEL_PROVIDER", "hosted")
    monkeypatch.setenv("HOSTED_MODEL_API_KEY", "test-key-123")
    monkeypatch.setenv("HOSTED_MODEL_NAME", "test-model")

    new_settings = Settings()
    provider = create_model(new_settings)
    assert isinstance(provider, HostedProvider)
    assert provider.provider_name == ModelProvider.HOSTED
    assert provider.model_name == "test-model"


def test_create_unsupported_provider(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Factory should raise UnsupportedProviderError for unknown providers."""
    monkeypatch.setenv("DEFAULT_MODEL_PROVIDER", "unknown-provider")

    new_settings = Settings()

    with pytest.raises(UnsupportedProviderError):
        create_model(new_settings)


def test_is_provider_supported() -> None:
    """is_provider_supported should recognize valid and invalid providers."""
    assert is_provider_supported("ollama") is True
    assert is_provider_supported("hosted") is True
    assert is_provider_supported("unknown") is False
    assert is_provider_supported("") is False


def test_provider_initialization_failure_is_not_silent(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Factory should not silently fall back when provider init fails."""
    monkeypatch.setenv("DEFAULT_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://invalid:1")

    # Patch ChatOllama to raise during initialization
    with patch("voidwalker.providers.ollama.ChatOllama") as mock_ollama:
        mock_ollama.side_effect = RuntimeError("Connection refused")

        new_settings = Settings()
        with pytest.raises(ProviderInitializationError):
            create_model(new_settings)


def test_ollama_provider_is_initialized(settings: Settings) -> None:
    """OllamaProvider.is_initialized() should return True after successful creation."""
    provider = OllamaProvider.from_settings(settings)
    assert provider.is_initialized() is True


def test_hosted_provider_missing_api_key_raises() -> None:
    """HostedProvider should raise MissingCredentialError for empty API key."""
    with pytest.raises(MissingCredentialError):
        HostedProvider(api_key="", model="test-model")

    with pytest.raises(MissingCredentialError):
        HostedProvider(api_key="test-key", model="")


def test_hosted_provider_initialization_failure_wraps_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HostedProvider should wrap initialization failures in ProviderInitializationError."""
    with patch("voidwalker.providers.hosted.ChatOpenAI") as mock_openai:
        mock_openai.side_effect = RuntimeError("API unavailable")

        with pytest.raises(ProviderInitializationError):
            HostedProvider(api_key="test-key", model="test-model")


def test_provider_interface_supports_invoke_and_ainvoke(settings: Settings) -> None:
    """Provider wrappers should support invoke() and ainvoke() methods."""
    provider = OllamaProvider.from_settings(settings)
    assert hasattr(provider, "invoke")
    assert hasattr(provider, "ainvoke")
    assert callable(provider.invoke)
    assert callable(provider.ainvoke)


def test_api_key_not_in_error_message(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Error messages should never contain the API key."""
    monkeypatch.setenv("DEFAULT_MODEL_PROVIDER", "hosted")
    monkeypatch.setenv("HOSTED_MODEL_API_KEY", "super-secret-key-12345")
    monkeypatch.setenv("HOSTED_MODEL_NAME", "test-model")

    new_settings = Settings()

    with patch("voidwalker.providers.hosted.ChatOpenAI") as mock_openai:
        mock_openai.side_effect = RuntimeError("boom")

        try:
            create_model(new_settings)
        except ProviderInitializationError as exc:
            assert "super-secret-key-12345" not in str(exc)
            assert "sk-" not in str(exc)
