"""Integration tests for VOIDWALKER model providers.

These tests attempt to connect to real provider services. They are
skipped when the provider is unavailable or credentials are missing.
Results are reported as passed, failed, or skipped — never fabricated.
"""

from __future__ import annotations

import urllib.request

import pytest

from voidwalker.config import Settings
from voidwalker.errors import MissingCredentialError
from voidwalker.model_factory import create_model
from voidwalker.providers.hosted import HostedProvider
from voidwalker.providers.ollama import OllamaProvider


def _ollama_available() -> bool:
    """Check if Ollama service is reachable."""
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def _hosted_credentials_present() -> bool:
    """Check if hosted provider credentials are configured."""
    settings = Settings()
    return bool(settings.hosted_model_api_key and settings.hosted_model_name)


@pytest.mark.integration
class TestOllamaProviderIntegration:
    """Integration tests for the Ollama provider."""

    def test_ollama_provider_initialization(self) -> None:
        """OllamaProvider should initialize without connecting to the service."""
        provider = OllamaProvider(
            base_url="http://localhost:11434",
            model="qwen3:4b",
        )
        assert provider.is_initialized() is True
        assert provider.provider_name.value == "ollama"
        assert provider.model_name == "qwen3:4b"

    @pytest.mark.skipif(
        not _ollama_available(),
        reason="Ollama service is not reachable at http://localhost:11434",
    )
    def test_ollama_invoke_returns_response(self) -> None:
        """OllamaProvider.invoke() should return a ModelResponse when the service is available."""
        provider = OllamaProvider.from_settings(Settings())
        response = provider.invoke("Hello, VOIDWALKER.")
        assert response.content, "Response content should not be empty"
        assert response.provider.value == "ollama"
        assert response.model == "qwen3:4b"

    @pytest.mark.skipif(
        not _ollama_available(),
        reason="Ollama service is not reachable at http://localhost:11434",
    )
    def test_ollama_provider_from_settings(self) -> None:
        """OllamaProvider.from_settings() should create a working provider."""
        provider = OllamaProvider.from_settings(Settings())
        assert provider.is_initialized() is True


@pytest.mark.integration
class TestHostedProviderIntegration:
    """Integration tests for the hosted OpenAI-compatible provider."""

    def test_hosted_provider_missing_credentials(self) -> None:
        """HostedProvider should raise MissingCredentialError without credentials."""
        with pytest.raises(MissingCredentialError):
            HostedProvider(api_key="", model="")

    @pytest.mark.skipif(
        not _hosted_credentials_present(),
        reason="Hosted provider credentials (HOSTED_MODEL_API_KEY, HOSTED_MODEL_NAME) are not configured",
    )
    def test_hosted_provider_from_settings(self) -> None:
        """HostedProvider.from_settings() should create a provider when credentials exist."""
        provider = create_model(Settings())

        assert isinstance(provider, HostedProvider)
        assert provider.is_initialized() is True

    @pytest.mark.skipif(
        not _hosted_credentials_present(),
        reason="Hosted provider credentials are not configured",
    )
    def test_hosted_invoke_returns_response(self) -> None:
        """HostedProvider.invoke() should return a ModelResponse when credentials are configured."""
        provider = HostedProvider.from_settings(Settings())
        response = provider.invoke("Hello, VOIDWALKER.")
        assert response.content, "Response content should not be empty"
        assert response.provider.value == "hosted"
