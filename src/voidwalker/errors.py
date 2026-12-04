"""Custom exceptions for VOIDWALKER model integration.

All provider-related errors inherit from ``ProviderError``.
API keys and sensitive values are never included in error messages.
"""

from __future__ import annotations


class ProviderError(Exception):
    """Base exception for all provider-related errors."""


class ProviderInitializationError(ProviderError):
    """Raised when a model provider client cannot be initialized.

    This indicates a configuration or environment problem, not a
    network reachability issue. A successfully initialized client does
    not guarantee the provider service is reachable.
    """


class UnsupportedProviderError(ProviderError):
    """Raised when an unknown or unsupported provider name is requested."""


class MissingCredentialError(ProviderError):
    """Raised when a required credential (e.g. API key) is not configured."""


class ModelInvocationError(ProviderError):
    """Raised when a model invocation fails at runtime.

    Distinct from initialization errors: the client was created
    successfully but the actual call to the provider failed.
    """
