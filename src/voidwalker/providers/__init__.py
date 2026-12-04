"""VOIDWALKER model providers package.

Exposes the Ollama and hosted (OpenAI-compatible) provider integrations.
"""

from __future__ import annotations

from .hosted import HostedProvider
from .ollama import OllamaProvider

__all__ = ["HostedProvider", "OllamaProvider"]
