"""Minimal command-line interface for VOIDWALKER.

Phase 1 provides a smoke-test CLI: version and configuration check only.
No AI model integrations, LangGraph workflows, or agents are present.
"""

from __future__ import annotations

import sys

from . import __version__
from .config import get_settings
from .logging_config import get_logger, setup_logging

_logger = get_logger(__name__)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI.

    Args:
        argv: Optional command-line arguments. Defaults to ``sys.argv[1:]``.

    Returns:
        Exit code (0 for success, non-zero for failure).
    """
    if argv is None:
        argv = sys.argv[1:]

    setup_logging()

    if "--version" in argv or "-v" in argv:
        print(f"voidwalker {__version__}")
        return 0

    if "--check-config" in argv:
        settings = get_settings()
        print("VOIDWALKER configuration check:")
        print(f"  default_provider: {settings.default_provider}")
        print(f"  ollama_base_url: {settings.ollama_base_url}")
        print(f"  ollama_model: {settings.ollama_model}")
        print(f"  openai_api_key set: {settings.openai_api_key is not None}")
        print(f"  log_level: {settings.log_level}")
        print(f"  log_dir: {settings.log_dir}")
        print(f"  data_dir: {settings.data_dir}")
        print("Configuration loaded successfully.")
        _logger.info("Configuration check completed via CLI")
        return 0

    # Default: print usage
    print("VOIDWALKER — Autonomous multi-agent AI system")
    print("Usage: python -m voidwalker [--version | --check-config]")
    return 0
