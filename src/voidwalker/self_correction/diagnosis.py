"""Root-cause diagnosis using the Debugger Agent with structured Pydantic schemas."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from voidwalker.agents.debugger import DebuggerAgent
from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter
from voidwalker.self_correction.failure import (
    FailureCategory,
    FailureInfo,
    CorrectionPlan,
    CorrectionResult,
)


class Diagnosis(BaseModel):
    """Structured root-cause diagnosis for a failure."""

    diagnosis_id: str = Field(
        ..., description="Unique identifier for this diagnosis."
    )
    failure_id: str = Field(..., description="The ID of the failure being diagnosed.")
    task_id: str = Field(..., description="The task where the failure occurred.")
    agent: str = Field(..., description="The agent that encountered the failure.")
    category: FailureCategory = Field(..., description="The failure category.")
    root_cause: str = Field(
        ..., description="Explanation of the root cause."
    )
    evidence: list[str] = Field(
        default_factory=list,
        description="Error messages, tracebacks, or output snapshots as evidence."
    )
    affected_component: Optional[str] = Field(
        default=None,
        description="File or component primarily affected, if identifiable.",
    )
    proposed_correction: str = Field(
        ..., description="The proposed correction strategy."
    )
    correction_plan: Optional[CorrectionPlan] = Field(
        default=None,
        description="A structured correction plan, if one can be generated.",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        default=0.5,
        description="Confidence in this diagnosis (1.0 = certain).",
    )
    automatic_correction_safe: bool = Field(
        default=False,
        description="Whether automatic correction is considered safe."
    )
    requires_human_approval: bool = Field(
        default=False,
        description="Whether human approval is required before correction."
    )
    retrieval_knowledge: list[str] = Field(
        default_factory=list,
        description="Relevant prior failures or corrections retrieved via RAG."
    )
    timestamp: float = Field(
        default_factory=lambda: __import__("time").time(),
        description="When the diagnosis was created."
    )

    def is_safe_automatic_correction(self) -> bool:
        """Check if automatic correction is safe based on diagnosis properties."""
        return (
            self.automatic_correction_safe
            and self.confidence >= 0.7
            and not self.requires_human_approval
            and self.category.value not in {"syntax_error", "resource_error"}
        )


class DiagnosisResult(BaseModel):
    """Result of running a diagnosis."""

    diagnosis: Diagnosis
    debugger_output: dict[str, Any]
    knowledge_retrieved: list[dict[str, Any]]
    recommendation: str  # "auto_correct", "approval_required", "escalate"