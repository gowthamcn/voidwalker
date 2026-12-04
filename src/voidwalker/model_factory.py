"""VOIDWALKER model factory.

Creates LangChain-compatible chat models based on application settings.
Supports Ollama (local) and hosted (OpenAI-compatible) providers.

Does not silently fall back to another provider when initialization
fails — provider errors are raised clearly.
"""

from __future__ import annotations

from voidwalker.config import Settings
from voidwalker.errors import UnsupportedProviderError
from voidwalker.models import ModelProvider
from voidwalker.providers.hosted import HostedProvider
from voidwalker.providers.ollama import OllamaProvider

# Provider wrapper type. These are not LangChain models
# themselves; they expose invoke()/ainvoke() returning ModelResponse.
ProviderInstance = OllamaProvider | HostedProvider


def create_model(settings: Settings) -> ProviderInstance:
    """Create and initialize the configured model provider.

    Args:
        settings: VOIDWALKER application settings.

    Returns:
        An initialized provider wrapper supporting ``invoke()`` and
        ``ainvoke()``.

    Raises:
        UnsupportedProviderError: If the configured provider is unknown.
        ProviderInitializationError: If the provider client cannot be
            created (configuration or environment problem).
        MissingCredentialError: If hosted provider is selected without
            an API key or model name.
    """
    provider_name = settings.default_model_provider.strip().lower()

    if provider_name == ModelProvider.OLLAMA.value:
        return OllamaProvider.from_settings(settings)

    if provider_name == ModelProvider.HOSTED.value:
        return HostedProvider.from_settings(settings)

    raise UnsupportedProviderError(  # noqa: TRY003
        f"Unsupported model provider: '{provider_name}'. Supported providers: ollama, hosted."
    )


def get_provider_name(settings: Settings) -> str:
    """Return the normalized provider name from settings."""
    return settings.default_model_provider.strip().lower()


def is_provider_supported(provider_name: str) -> bool:
    """Return True if the provider name is supported."""
    return provider_name.strip().lower() in {
        ModelProvider.OLLAMA.value,
        ModelProvider.HOSTED.value,
    }
