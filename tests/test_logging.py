"""Tests for VOIDWALKER logging configuration."""

from __future__ import annotations

import logging

from voidwalker.logging_config import get_logger, setup_logging


def test_setup_logging_configures_handlers(settings) -> None:
    """setup_logging should configure at least one handler and set the log level."""
    setup_logging(settings)

    root_logger = logging.getLogger()
    assert root_logger.handlers, "at least one handler should be configured"
    assert root_logger.level == logging.DEBUG


def test_get_logger_returns_logger() -> None:
    """get_logger should return a standard logging.Logger instance."""
    logger = get_logger("voidwalker.test")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "voidwalker.test"
