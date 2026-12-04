"""Custom exceptions for VOIDWALKER orchestrator.

All orchestrator-related errors inherit from ``OrchestratorError``.
API keys and sensitive values are never included in error messages.
"""

from __future__ import annotations


class OrchestratorError(Exception):
    """Base exception for all orchestrator-related errors."""


class PlannerError(OrchestratorError):
    """Raised when the planner fails to analyze or plan a task."""


class GraphExecutionError(OrchestratorError):
    """Raised when graph execution fails at runtime."""


class ApprovalError(OrchestratorError):
    """Raised when a human approval checkpoint fails or is bypassed."""


class DeadlockError(OrchestratorError):
    """Raised when the orchestrator detects a deadlock in task execution."""


class InvalidStateError(OrchestratorError):
    """Raised when the shared state is in an invalid configuration."""
