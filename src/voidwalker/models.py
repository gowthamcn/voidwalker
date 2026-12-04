"""Pydantic domain models for VOIDWALKER model integration.

Defines shared types for model responses, providers, and model types.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ModelProvider(str, Enum):
    """Supported AI model providers."""

    OLLAMA = "ollama"
    HOSTED = "hosted"


class ModelType(str, Enum):
    """Supported model types."""

    CHAT = "chat"


class ModelResponse(BaseModel):
    """Standardized response from a model invocation."""

    content: str = Field(..., description="The model's response text.")
    provider: ModelProvider = Field(..., description="Provider that generated the response.")
    model: str = Field(..., description="Model name used for the invocation.")
    model_type: ModelType = Field(default=ModelType.CHAT, description="Type of model invoked.")
    raw: dict[str, Any] = Field(
        default_factory=dict,
        description="Raw provider-specific response data (may be empty).",
    )

    model_config = {"extra": "allow"}
