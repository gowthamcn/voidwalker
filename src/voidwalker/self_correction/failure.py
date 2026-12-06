"""Failure detection and classification for VOIDWALKER self-correction."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, FieldValidationInfo, validator


class FailureCategory(BaseModel):
    """Category of a failure, used for diagnosis and routing."""

    value: str = Field(..., description="The failure category identifier.")
    label: str = Field(..., description="Human-readable label for the category.")
    description: str = Field(
        ..., description="Detailed description of when this category applies."
    )

    @classmethod
    def from_exception(cls, exc: Exception) -> "FailureCategory":
        """Attempt to categorize an exception automatically."""
        name = exc.__class__.__name__.lower()
        if "syntax" in name:
            return cls(
                value="syntax_error",
                label="Syntax Error",
                description="Python syntax error in generated code.",
            )
        if "timeout" in name:
            return cls(
                value="timeout",
                label="Timeout Error",
                description="Operation exceeded the time limit.",
            )
        if "memory" in name or "resource" in name:
            return cls(
                value="resource_error",
                label="Resource Error",
                description="Memory or resource exhaustion.",
            )
        if "permission" in name or "access" in name:
            return cls(
                value="permission_error",
                label="Permission Error",
                description="Access denied or permission violation.",
            )
        if "import" in name or "module" in name:
            return cls(
                value="import_error",
                label="Import Error",
                description="Failed to import a required module.",
            )
        if "connection" in name or "network" in name:
            return cls(
                value="connection_error",
                label="Connection Error",
                description="Network or connection failure.",
            )
        if "validation" in name:
            return cls(
                value="validation_error",
                label="Validation Error",
                description="Input or output validation failed.",
            )
        # Default fallback
        return cls(
            value="general_error",
            label="General Error",
            description="An unclassified error occurred.",
        )


class FailureInfo(BaseModel):
    """Structured information about a failure encountered during execution."""

    failure_id: str = Field(
        ..., description="Unique identifier for this failure record."
    )
    task_id: str = Field(..., description="The ID of the task where the failure occurred.")
    agent: Optional[str] = Field(
        default=None, description="The agent that encountered the failure."
    )
    tool: Optional[str] = Field(
        default=None, description="The tool that failed, if applicable."
    )
    category: FailureCategory = Field(
        ..., description="The category of the failure."
    )
    error_message: str = Field(
        ..., description="The primary error message."
    )
    traceback: Optional[str] = Field(
        default=None, description="Formatted traceback, if available."
    )
    subtask_id: Optional[str] = Field(
        default=None, description="The subtask where the failure occurred."
    )
    execution_attempt: int = Field(
        default=1, description="Which attempt number this failure occurred on."
    )
    output_snapshot: Optional[str] = Field(
        default=None,
        description="Snapshot of the agent/output state at failure time.",
    )
    timestamp: float = Field(
        default_factory=lambda: __import__("time").time(),
        description="When the failure occurred.",
    )

    class Config:
        use_enum_values = True


class CorrectionPlan(BaseModel):
    """A structured plan for correcting a identified failure."""

    correction_id: str = Field(
        ..., description="Unique identifier for this correction plan."
    )
    failure_id: str = Field(
        ..., description="The ID of the failure being corrected."
    )
    problem_statement: str = Field(
        ..., description="Clear, concise description of the exact problem to fix."
    )
    affected_files: list[str] = Field(
        default_factory=list,
        description="Files or components that need modification.",
    )
    proposed_changes: str = Field(
        ..., description="Description of the changes to make."
    )
    expected_outcome: str = Field(
        ..., description="What should work after the correction."
    )
    tests_to_rerun: list[str] = Field(
        default_factory=list,
        description="Test names or patterns that should be re-executed."
    )
    risks: list[str] = Field(
        default_factory=list,
        description="Known risks of this correction.",
    )
    approval_required: bool = Field(
        default=False,
        description="Whether human approval is required before applying.",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        default=0.5,
        description="Confidence that this correction will succeed.",
    )
    is_safe: bool = Field(
        default=True,
        description="Whether the correction is safe to apply automatically.",
    )
    created_at: float = Field(
        default_factory=lambda: __import__("time").time(),
        description="When the correction plan was created."
    )

    def is_valid(self) -> bool:
        """Validate the correction plan meets minimum safety criteria."""
        if not self.problem_statement or not self.problem_statement.strip():
            return False
        if not self.affected_files:
            return False
        if not self.proposed_changes or not self.proposed_changes.strip():
            return False
        if not (0.0 < self.confidence <= 1.0):
            return False
        return True


class CorrectionResult(BaseModel):
    """Result of applying a correction plan."""

    correction_id: str = Field(..., description="The ID of the correction plan.")
    success: bool = Field(..., description="Whether the correction was applied and verified.")
    new_error: Optional[str] = Field(
        default=None, description="New error if the correction introduced a regression."
    )
    test_results: dict[str, bool] = Field(
        default_factory=dict,
        description="Test name -> pass/fail result.",
    )
    applied_changes: list[str] = Field(
        default_factory=list,
        description="Files that were actually modified."""
    )
    retry_count: int = Field(
        default=0, description="How many correction attempts have been made."
    )
    completed_at: float = Field(
        default_factory=lambda: __import__("time").time(),
        description="When the correction was completed."
    )


class EscalationDecision(BaseModel):
    """Decision whether to escalate a failure to human intervention."""

    should_escalate: bool = Field(
        ..., description="Whether escalation is required."
    )
    reason: str = Field(
        ..., description="Why escalation is needed."
    )
    retry_count: int = Field(
        ..., description="How many correction attempts have been made."
    )
    final_outcome: str = Field(
        ..., description="The final result after exhausting retries."
    )
    escalation_id: str = Field(
        ..., description="Unique ID for the escalation record."
    )
    escalated_at: float = Field(
        default_factory=lambda: __import__("time").time(),
        description="When the decision to escalate was made."
    )