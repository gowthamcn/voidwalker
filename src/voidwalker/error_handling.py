"""Enhanced error handling and recovery for VOIDWALKER.

Provides structured error types, recovery strategies, and
integration with the existing MemoryDB and LangGraph workflow.
"""

from __future__ import annotations

import asyncio
import traceback
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ErrorCategory(Enum):
    """Categories of errors for structured handling."""
    VALIDATION = "validation"
    EXECUTION = "execution"
    RESOURCE = "resource"
    AUTHORIZATION = "authorization"
    NETWORK = "network"
    PARSING = "parsing"
    INTERNAL = "internal"


@dataclass
class ErrorInfo:
    """Structured error information captured during execution."""
    error_id: str
    category: ErrorCategory
    message: str
    task_id: str | None = None
    agent: str | None = None
    tool: str | None = None
    subtask_id: str | None = None
    stacktrace: str | None = None
    recoverable: bool = True
    timestamp: float = field(default_factory=time.time)


@dataclass
class RecoveryStrategy:
    """Strategy for recovering from an error."""
    strategy_id: str
    name: str
    description: str
    action: str  # "retry", "skip", "fallback", "escalate"
    max_attempts: int
    backoff_factor: float = 1.0
    condition: str | None = None  # e.g., "recoverable", "permanent"


class ErrorHandler:
    """Centralized error handling for the VOIDWALKER orchestration."""

    def __init__(self, memory_db: Any, workspace_manager: Any | None = None):
        self.memory_db = memory_db
        self.workspace_manager = workspace_manager
        self.error_log: list[ErrorInfo] = []
        self.recovery_attempts: dict[str, int] = {}

    def capture_error(
        self,
        category: ErrorCategory,
        message: str,
        task_id: str | None = None,
        agent: str | None = None,
        tool: str | None = None,
        subtask_id: str | None = None,
        stacktrace: str | None = None,
    ) -> ErrorInfo:
        """Capture an error and log it."""
        error_id = f"err_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        error = ErrorInfo(
            error_id=error_id,
            category=category,
            message=message,
            task_id=task_id,
            agent=agent,
            tool=tool,
            subtask_id=subtask_id,
            stacktrace=stacktrace,
            recoverable=self._is_recoverable(category),
        )
        self.error_log.append(error)
        # Persist to memory DB
        try:
            self.memory_db._execute(
                "INSERT INTO error_log (error_id, category, message, task_id, agent, tool, subtask_id, stacktrace, recoverable, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (error.error_id, error.category.value, error.message, error.task_id,
                 error.agent, error.tool, error.subtask_id, error.stacktrace,
                 error.recoverable, time.time()),
            )
        except Exception:
            pass  # Best-effort persistence
        return error

    def _is_recoverable(self, category: ErrorCategory) -> bool:
        """Determine if an error category is recoverable."""
        recoverable = {ErrorCategory.VALIDATION, ErrorCategory.PARSING, ErrorResource}
        return category in recoverable

    def determine_recovery_strategy(self, error: ErrorInfo) -> RecoveryStrategy:
        """Determine the recovery strategy for an error."""
        strategies: dict[ErrorCategory, RecoveryStrategy] = {
            ErrorCategory.VALIDATION: RecoveryStrategy(
                strategy_id="val_001",
                name="validation_retry",
                description="Retry with corrected inputs",
                action="retry",
                max_attempts=3,
            ),
            ErrorCategory.PARSING: RecoveryStrategy(
                strategy_id="par_001",
                name="parsing_fallback",
                description="Use fallback parsing logic",
                action="fallback",
                max_attempts=2,
            ),
            ErrorCategory.EXECUTION: RecoveryStrategy(
                strategy_id="exc_001",
                name="execution_retry",
                description="Retry execution with backoff",
                action="retry",
                max_attempts=3,
                backoff_factor=2.0,
            ),
            ErrorCategory.RESOURCE: RecoveryStrategy(
                strategy_id="res_001",
                name="resource_fallback",
                description="Switch to lightweight mode",
                action="fallback",
                max_attempts=2,
            ),
            ErrorCategory.AUTHORIZATION: RecoveryStrategy(
                strategy_id="auth_001",
                name="authorization_escalate",
                description="Escalate to human approval",
                action="escalate",
                max_attempts=1,
            ),
            ErrorCategory.NETWORK: RecoveryStrategy(
                strategy_id="net_001",
                name="network_retry",
                description="Retry with exponential backoff",
                action="retry",
                max_attempts=5,
                backoff_factor=3.0,
            ),
            ErrorCategory.INTERNAL: RecoveryStrategy(
                strategy_id="int_001",
                name="internal_escalate",
                description="Escalate for developer review",
                action="escalate",
                max_attempts=1,
            ),
        }
        return strategies.get(error.category, RecoveryStrategy(
            strategy_id="unknown_001",
            name="unknown_error",
            description="Unknown error — escalate",
            action="escalate",
            max_attempts=1,
        ))

    def recover_from_error(self, error: ErrorInfo) -> dict[str, Any]:
        """Execute the recovery strategy for an error."""
        strategy = self.determine_recovery_strategy(error)
        self.recovery_attempts[error.error_id] = (
            self.recovery_attempts.get(error.error_id, 0) + 1
        )
        attempt = self.recovery_attempts[error.error_id]

        return {
            "strategy_id": strategy.strategy_id,
            "name": strategy.name,
            "action": strategy.action,
            "max_attempts": strategy.max_attempts,
            "attempt": attempt,
            "backoff_factor": strategy.backoff_factor,
            "recoverable": error.recoverable,
        }


def create_error_handler(memory_db: Any, workspace_manager: Any | None = None) -> ErrorHandler:
    """Factory function for creating an ErrorHandler instance."""
    return ErrorHandler(memory_db, workspace_manager)