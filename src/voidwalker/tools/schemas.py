from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class WebSearchInput(BaseModel):
    query: str = Field(..., description="Search query")
    max_results: int = Field(default=10, ge=1, le=50)
    timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)


class WebSearchOutput(BaseModel):
    query: str = Field(..., description="Query")
    results: list = Field(default_factory=list)
    total_found: int = Field(default=0, ge=0)
