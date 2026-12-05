"""Typed communication schemas for the VOIDWALKER agent system.

Pydantic models for agent requests, responses, status, and metadata.
All models are deliberately narrow — agents exchange structured data,
not arbitrary unvalidated text.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import BaseModel, Field  # noqa: F401 — used via string annotations with `from __future__ import annotations`

# Import base schemas first — agents inherit from these
from voidwalker.agents.base import BaseAgentInput, BaseAgentOutput


class AgentRequest(BaseModel):
    """Request directed at a specific agent.

    Flows through the orchestrator before an agent's ``execute`` is called.
    """

    request_id: str = Field(..., description="Unique identifier for this request.")
    source: str = Field(..., description="Agent or system originating the request.")
    target: str = Field(..., description="Agent name that should process this request.")
    input: BaseAgentInput = Field(..., description="Validated input for the target agent.")
    priority: int = Field(
        default=0, ge=0, le=10, description="Priority relative to other pending requests."
    )
    requires_approval: bool = Field(
        default=False, description="Whether this request requires explicit human approval."
    )


class AgentResponse(BaseModel):
    """Response returned from an agent execution."""

    request_id: str = Field(..., description="Correlates with the original ``AgentRequest``.")
    target: str = Field(..., description="Agent that produced this response.")
    success: bool = Field(..., description="Whether the agent executed successfully.")
    output: BaseAgentOutput | None = Field(
        default=None, description="Agent output if execution was successful."
    )
    error: str | None = Field(default=None, description="Error message if execution failed.")
    execution_time_ms: float | None = Field(
        default=None, description="How long the agent took, in milliseconds."
    )
    approval_granted: bool | None = Field(
        default=None, description="Whether human approval was granted, if applicable."
    )


class AgentStatus(BaseModel):
    """Execution status of an agent."""

    agent_name: str = Field(..., description="Name of the agent.")
    status: str = Field(..., description="One of: running, completed, failed, approved, rejected.")
    current_step: int = Field(
        default=0, ge=0, description="Current step within the agent's execution flow."
    )
    result: BaseAgentOutput | None = Field(
        default=None, description="Agent output if status is completed or approved."
    )
    error: str | None = Field(
        default=None, description="Error message if status is failed or rejected."
    )
    execution_time_ms: float | None = Field(
        default=None, description="Execution duration in milliseconds, if known."
    )


class AgentMetadata(BaseModel):
    """Supplementary metadata about an agent or its execution."""

    agent_name: str = Field(..., description="Name of the agent.")
    triggered_by: str = Field(
        ..., description="What triggered this agent (e.g., 'workflow', 'approval', 'wave')."
    )
    wave_number: int | None = Field(
        default=None, ge=1, description="Wave number in multi-dispatch, if applicable."
    )
    dependencies_satisfied: bool = Field(
        default=True, description="Whether all prerequisite subtasks/agents are complete."
    )
    approves_action: bool | None = Field(
        default=None,
        description="Whether the action was approved, if an approval gate was involved.",
    )


# Agent-specific input/output schemas


class PlannerAgentInput(BaseAgentInput):
    """Input specific to the Planner Agent."""

    complexity: str = Field(
        default="medium", description="Estimated complexity: low, medium, or high."
    )
    requirements: dict[str, Any] | None = Field(
        default=None, description="Optional additional requirements."
    )


class PlannerAgentOutput(BaseAgentOutput):
    """Output specific to the Planner Agent."""

    subtasks: dict[str, Any] | None = Field(
        default=None, description="Structured subtasks with dependencies and priorities."
    )


class ResearcherInput(BaseAgentInput):
    """Input specific to the Researcher Agent."""

    topic: str = Field(..., description="Research topic or question.")
    sources: dict[str, Any] | None = Field(
        default=None, description="Optional source constraints or boundaries."
    )


class ResearcherOutput(BaseAgentOutput):
    """Output specific to the Researcher Agent."""

    findings: dict[str, Any] | None = Field(
        default=None, description="Structured research findings."
    )
    facts: dict[str, Any] | None = Field(
        default=None, description="Established facts from the research."
    )
    assumptions: dict[str, Any] | None = Field(default=None, description="Identified assumptions.")
    uncertainties: dict[str, Any] | None = Field(
        default=None, description="Identified uncertainties."
    )


class ArchitectInput(BaseAgentInput):
    """Input specific to the Architect Agent."""

    requirements: str = Field(..., description="Architectural requirements.")
    constraints: dict[str, Any] | None = Field(
        default=None, description="Optional constraints (budget, tech stack, etc.)."
    )


class ArchitectOutput(BaseAgentOutput):
    """Output specific to the Architect Agent."""

    components: dict[str, Any] | None = Field(
        default=None, description="Defined components and interfaces."
    )
    data_flows: dict[str, Any] | None = Field(default=None, description="Identified data flows.")
    risks_tradeoffs: dict[str, Any] | None = Field(
        default=None, description="Identified risks and trade-offs."
    )


class DeveloperInput(BaseAgentInput):
    """Input specific to the Developer Agent."""

    specification: str = Field(..., description="Code specification or task description.")
    language: str = Field(default="python", description="Programming language for generated code.")
    workspace: str | None = Field(default=None, description="Optional configured workspace path.")
    task_description: str | None = Field(
        default="", description="Optional task description; defaults to specification if empty."
    )


class DeveloperOutput(BaseAgentOutput):
    """Output specific to the Developer Agent."""

    generated_code: str | None = Field(default=None, description="Generated code content.")
    file_changes: dict[str, Any] | None = Field(
        default=None, description="Proposed file modifications."
    )
    workspace_validated: bool = Field(
        default=False, description="Whether the workspace path was validated."
    )


class TesterInput(BaseAgentInput):
    __test__ = False
    """Input specific to the Tester Agent."""

    test_plan: str = Field(..., description="Test plan description.")
    criteria: dict[str, Any] | None = Field(default=None, description="Optional test criteria.")


class TesterOutput(BaseAgentOutput):
    __test__ = False
    """Output specific to the Tester Agent."""

    test_cases: dict[str, Any] | None = Field(default=None, description="Designed test cases.")
    coverage_indicators: dict[str, Any] | None = Field(
        default=None, description="Identified coverage gaps."
    )
    potential_regressions: dict[str, Any] | None = Field(
        default=None, description="Potential regressions identified."
    )


class DebuggerInput(BaseAgentInput):
    """Input specific to the Debugger Agent."""

    error_trace: str = Field(..., description="Error or stack trace analysis.")
    state_history: dict[str, Any] | None = Field(
        default=None, description="Optional workflow state history."
    )
    components: dict[str, Any] | None = Field(
        default=None, description="Components involved in the error."
    )


class DebuggerOutput(BaseAgentOutput):
    """Output specific to the Debugger Agent."""

    probable_causes: dict[str, Any] | None = Field(
        default=None, description="Identified probable root causes."
    )
    recommended_fixes: dict[str, Any] | None = Field(
        default=None, description="Bounded, testable fix recommendations."
    )
    impact_assessment: str | None = Field(
        default=None, description="Description of expected impact if fixes applied."
    )


class ReviewerInput(BaseAgentInput):
    """Input specific to the Reviewer Agent."""

    design_or_code: str = Field(..., description="Design or code under review.")
    review_focus: str | None = Field(
        default=None, description="Optional focus area (security, maintainability, etc.)."
    )


class ReviewerOutput(BaseAgentOutput):
    """Output specific to the Reviewer Agent."""

    quality_score: float | None = Field(
        default=None, ge=0.0, le=10.0, description="Quality score if applicable."
    )
    defects: dict[str, Any] | None = Field(default=None, description="Identified defects.")
    maintainability_risks: dict[str, Any] | None = Field(
        default=None, description="Identified maintainability risks."
    )
    recommendations: dict[str, Any] | None = Field(
        default=None, description="Structured recommendations."
    )


class MemoryInput(BaseAgentInput):
    """Input specific to the Memory Agent (read-only)."""

    context_key: str | None = Field(
        default=None, description="Optional key to retrieve specific context."
    )
    retrieve_prior: bool = Field(
        default=False, description="Whether to retrieve prior workflow information."
    )


class MemoryOutput(BaseAgentOutput):
    """Output specific to the Memory Agent (read-only)."""

    context_summary: str | None = Field(
        default=None, description="Summary of relevant prior context."
    )
    prior_info: dict[str, Any] | None = Field(
        default=None, description="Available prior workflow information."
    )
