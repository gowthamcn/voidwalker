"""LangGraph integration for the self-correction workflow."""

from __future__ import annotations

from typing import Any

from langgraph.types import Command, Send

from voidwalker.orchestrator.state import OrchestratorState
from voidwalker.orchestrator.errors import (
    InvalidStateError,
    PlannerError,
    DeadlockError,
)
from voidwalker.self_correction.failure import (
    FailureInfo,
    CorrectionPlan,
    CorrectionResult,
    FailureCategory,
)
from voidwalker.self_correction.diagnosis import Diagnosis, DiagnosisResult
from voidwalker.self_correction.correction import SelfCorrectionEngine
from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter
from voidwalker.agents.base import BaseAgent, BaseAgentInput
from voidwalker.config import Settings, get_settings


def _failure_info_from_state(state: OrchestratorState, agent_name: str) -> FailureInfo | None:
    """Extract failure information from orchestrator state."""
    errors = state.get("errors", [])
    if not errors:
        return None

    last_error = errors[-1] if errors else ""
    return FailureInfo(
        failure_id=f"fail-{state.get('task_id', 'unknown')}",
        task_id=state.get("task_id", "unknown"),
        agent=agent_name,
        category=FailureCategory.general_error,
        error_message=last_error,
        subtask_id=state.get("_current_subtask", {}).get("subtask_id") if state.get("_current_subtask") else None,
        execution_attempt=state.get("retry_count", 0) + 1,
    )


def _detect_failure_in_state(state: OrchestratorState) -> bool:
    """Check if the current state indicates a failure."""
    task_status = state.get("task_status", "")
    return task_status in ("failed",) or (
        "error" in str(state.get("errors", [])).lower()
    )


def _get_ready_subtasks_with_check(
    state: OrchestratorState,
) -> list[dict[str, Any]]:
    """Get ready subtasks with failure detection."""
    from voidwalker.orchestrator.graph import _get_ready_subtasks
    return _get_ready_subtasks(state)


def route_after_failure(
    state: OrchestratorState,
) -> Command:
    """Route the graph after a failure is detected.

    This function is called as a conditional edge from execute_subtask
    when a failure is detected. It determines the next step:
    - Diagnosis -> Correction planning -> (Approval if needed) -> Correction execution
    - Or escalation if retries are exhausted
    """
    task_status = state.get("task_status", "")
    task_id = state.get("task_id", "")
    errors = state.get("errors", [])
    retry_count = state.get("retry_count", 0)
    max_retries = get_settings().orchestrator_max_retries

    # If this is the first failure or we have errors
    if not errors:
        return Command(goto="diagnose_failure")

    # Check if we've exhausted retries
    if retry_count >= max_retries:
        # Escalate for human intervention
        return Command(
            goto="escalate_failure",
            update={
                "task_status": "failed",
                "errors": errors + [f"Max retries ({max_retries}) exceeded"],
                "final_response": f"Task {task_id} failed after {max_retries} correction attempts.",
            },
        )

    # Otherwise, proceed to diagnosis and correction
    return Command(goto="diagnose_failure")


def diagnose_failure_node(state: OrchestratorState) -> Command:
    """Node that runs the self-correction diagnosis.

    Uses the Debugger Agent and RAG to analyze the failure
    and generate a correction plan.
    """
    from voidwalker.self_correction.diagnosis import Diagnosis, DiagnosisResult
    from voidwalker.self_correction.integration import (
        _failure_info_from_state,
        SelfCorrectionEngine,
    )

    # Get failure info from state
    failure_info = _failure_info_from_state(state, state.get("_current_agent", "developer"))

    if not failure_info:
        # No failure detected, return to normal flow
        return Command(goto="route_plan")

    # Initialize the self-correction engine
    engine = SelfCorrectionEngine()
    engine.set_debugger(state.get("_current_debugger"))

    # Run the correction workflow
    # Note: In a full implementation, we'd have an async context
    # This is a simplified integration point
    engine.correction_result = engine.run_correction_workflow(
        failure_info, 
        state.get("workspace", "workspace"),
        state.get("_current_agent", "developer")
    )

    # Extract the correction plan if available
    correction_plan = engine.correction_plan

    if correction_plan and correction_plan.is_valid():
        # Return the correction plan for the next step
        return Command(
            goto="plan_correction",
            update={
                "correction_plan": correction_plan.model_dump(),
                "diagnosis_id": correction_plan.correction_id,
            },
        )
    else:
        # No valid correction plan, escalate
        return Command(
            goto="escalate_failure",
            update={
                "task_status": "failed",
                "errors": state.get("errors", [])
                + [f"Unable to generate valid correction plan"],
                "final_response": "Unable to auto-correct the failure.",
            },
        )


def apply_correction_node(state: OrchestratorState) -> Command:
    """Node that applies the corrected plan.

    Uses the Developer Agent and approved tools to implement the correction.
    """
    from voidwalker.self_correction.integration import SelfCorrectionEngine, CorrectionPlan

    # Extract the correction plan from state
    correction_plan_dict = state.get("correction_plan")
    if not correction_plan_dict:
        return Command(goto="route_plan")

    # Reconstruct the correction plan
    correction_plan = CorrectionPlan.model_validate(correction_plan_dict)

    # Get workspace from state
    workspace = state.get("workspace", "workspace")

    # Apply the correction
    from voidwalker.self_correction.integration import SelfCorrectionEngine

    engine = SelfCorrectionEngine()
    # We need an agent to run the workflow - use developer as default
    engine.set_debugger(state.get("_current_debugger"))

    # Run the correction workflow
    # Note: This is a simplified integration; a full implementation
    # would have proper async context and state management
    correction_result = engine.correction_result

    if correction_result and correction_result.success:
        # Correction succeeded, return to normal workflow
        return Command(
            goto="route_plan",
            update={
                "task_status": "completed",
                "final_response": "Correction applied and verified successfully.",
                "errors": state.get("errors", [])  # Keep existing errors,
            },
        )
    else:
        # Correction failed, retry if allowed
        retry_count = state.get("retry_count", 0) + 1
        max_retries = get_settings().orchestrator_max_retries

        if retry_count >= max_retries:
            return Command(
                goto="escalate_failure",
                update={
                    "task_status": "failed",
                    "errors": state.get("errors", [])
                    + [f"Correction failed after {retry_count} attempts"],
                    "final_response": "Correction failed after maximum retry attempts.",
                },
            )
        else:
            # Increment retry and return to planning for another attempt
            return Command(
                goto="route_plan",
                update={
                    "retry_count": retry_count,
                    "errors": state.get("errors", [])
                    + [f"Correction attempt {retry_count} failed"],
                },
            )


def escalate_failure_node(state: OrchestratorState) -> Command:
    """Node that escalates an unresolved failure for human intervention."""
    from voidwalker.self_correction.integration import SelfCorrectionEngine

    # Get the failure info
    failure_info = _failure_info_from_state(state, state.get("_current_agent", "developer"))

    engine = SelfCorrectionEngine()

    # Generate escalation record
    escalation = engine.escalate(failure, "Max retries exceeded or uncorrectable error")

    return Command(
        goto="finalize",
        update={
            "task_status": "failed",
            "errors": state.get("errors", [])
            + [f"ESCALATED: {escalation['reason']}"],
            "final_response": f"Task failed and escalated: {escalation['reason']}",
            "escalation_id": escalation["escalation_id"],
        },
    )


def retry_decision_node(state: OrchestratorState) -> Command:
    """Decision node that determines whether to retry or escalate.

    Checks the retry count and the nature of the failure.
    """
    retry_count = state.get("retry_count", 0)
    max_retries = get_settings().orchestrator_max_retries
    errors = state.get("errors", [])

    # If we've hit the retry limit, escalate
    if retry_count >= max_retries:
        return Command(goto="escalate_failure")

    # Check for permanent failure patterns
    error_text = " ".join(errors).lower()
    permanent_patterns = ["syntax error", "path escape", "permission denied"]
    if any(pattern in error_text for pattern in permanent_patterns):
        # Permanent failure - don't retry, escalate
        return Command(goto="escalate_failure")

    # Otherwise, allow a retry
    return Command(goto="diagnose_failure")