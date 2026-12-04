"""Pytest configuration and shared fixtures for VOIDWALKER tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from _pytest.monkeypatch import MonkeyPatch

from voidwalker.config import Settings


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: MonkeyPatch) -> Settings:
    """Return a Settings instance using isolated, temporary paths.

    Hosted API access is never assumed: OPENAI_API_KEY is removed so that
    the default provider remains Ollama and no credential is present.
    """
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("DEFAULT_PROVIDER", "ollama")
    monkeypatch.setenv("DEFAULT_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:4b")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HOSTED_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("HOSTED_MODEL_NAME", raising=False)

    return Settings()
