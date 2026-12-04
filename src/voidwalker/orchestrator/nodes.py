"""Graph node implementations for the VOIDWALKER orchestrator.

Each node is a pure function that takes ``OrchestratorState`` and returns
a partial state update. Nodes do not contain routing logic — that lives
in ``routing.py``.

Placeholder execution nodes are used (Phase 4 will replace with real
specialized agents). No shell commands, no code execution, no external
actions.
"""

from __future__ import annotations

from langgraph.types import interrupt

from voidwalker.config import Settings, get_settings
from voidwalker.orchestrator.errors import (
    InvalidStateError,
    PlannerError,
)
from voidwalker.orchestrator.planner import Planner
from voidwalker.orchestrator.schemas import TaskAnalysis
from voidwalker.orchestrator.state import (
    APPROVAL_STATUS_PENDING,
    TASK_STATUS_ANALYZING,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_EXECUTING,
    TASK_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_PLANNING,
    TASK_STATUS_VALIDATING,
    OrchestratorState,
    is_valid_status,
)
from voidwalker.orchestrator.validators import PlanValidationError, validate_plan_dict


def _ensure_state(state: OrchestratorState) -> OrchestratorState:
    """Ensure required state fields are present."""
    if "task_id" not in state or not state["task_id"]:
        raise InvalidStateError("task_id is required in state.")  # noqa: TRY003
    if "original_task" not in state or not state["original_task"]:
        raise InvalidStateError(  # noqa: TRY003
            "original_task is required in state."
        )
    return state


def intake_node(state: OrchestratorState) -> OrchestratorState:
    """Receive a new task and initialize workflow state.

    Expects ``task_id`` and ``original_task`` in the input state.
    Sets initial status and resets execution tracking.
    """
    _ensure_state(state)

    task_id = state["task_id"]
    original_task = state["original_task"]

    return {
        "task_id": task_id,
        "original_task": original_task,
        "task_description": original_task,
        "task_status": TASK_STATUS_PENDING,
        "task_analysis": None,
        "execution_plan": None,
        "subtasks": [],
        "dependencies": {},
        "current_step": 0,
        "execution_results": {},
        "errors": [],
        "retry_count": 0,
        "requires_human_approval": False,
        "approval_status": "none",
        "final_response": None,
    }


def analyze_node(state: OrchestratorState, settings: Settings) -> OrchestratorState:
    """Analyze the user task using the planner.

    Calls Planner.analyze() to produce a structured TaskAnalysis.
    Stores the result in task_analysis.
    """
    _ensure_state(state)

    task_description = state.get("task_description", "")
    if not task_description:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": ["Task description is empty."],
        }

    planner = Planner(settings)

    try:
        analysis = planner.analyze(task_description)
    except PlannerError as exc:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": [f"Task analysis failed: {exc}"],
        }

    return {
        "task_status": TASK_STATUS_ANALYZING,
        "task_analysis": analysis.model_dump(),
    }


def plan_node(state: OrchestratorState, settings: Settings) -> OrchestratorState:
    """Generate an execution plan using the planner.

    Calls Planner.plan() to produce a structured ExecutionPlan.
    Validates the plan via Pydantic schemas. Stores the result in
    execution_plan and subtasks.
    """
    _ensure_state(state)

    task_description = state.get("task_description", "")
    analysis_dict = state.get("task_analysis")
    if not task_description or not analysis_dict:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": ["Missing task description or analysis for planning."],
        }

    planner = Planner(settings)

    try:
        analysis = TaskAnalysis(**analysis_dict)
        plan = planner.plan(task_description, analysis)
    except (PlannerError, PlanValidationError) as exc:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": [f"Planning failed: {exc}"],
        }

    # Build subtasks list and dependencies dict from the plan
    subtasks = [
        {
            "subtask_id": s.subtask_id,
            "description": s.description,
            "depends_on": list(s.depends_on),
            "parallel_eligible": s.parallel_eligible,
            "estimated_complexity": s.estimated_complexity,
        }
        for s in plan.subtasks
    ]

    dependencies = {s.subtask_id: list(s.depends_on) for s in plan.subtasks}

    return {
        "task_status": TASK_STATUS_PLANNING,
        "execution_plan": {
            "plan_id": plan.plan_id,
            "objective": plan.objective,
            "constraints": list(plan.constraints),
            "subtasks": subtasks,
            "requires_human_approval": plan.requires_human_approval,
            "approval_reason": plan.approval_reason,
        },
        "subtasks": subtasks,
        "dependencies": dependencies,
        "requires_human_approval": plan.requires_human_approval,
    }


def validate_plan_node(state: OrchestratorState) -> OrchestratorState:
    """Validate the execution plan for coherence.

    Checks that the plan is well-formed and actionable. Sets task_status
    to TASK_STATUS_VALIDATING on success or TASK_STATUS_FAILED on failure.
    """
    _ensure_state(state)

    plan = state.get("execution_plan")
    if not plan:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": ["No execution plan to validate."],
        }

    # Re-validate using the schemas module
    try:
        validate_plan_dict(plan)
    except PlanValidationError as exc:
        retry_count = state.get("retry_count", 0) + 1
        return {
            "task_status": TASK_STATUS_FAILED,
            "retry_count": retry_count,
            "errors": [f"Plan validation failed: {exc}"],
        }

    return {
        "task_status": TASK_STATUS_VALIDATING,
    }


def execution_wave_node(state: OrchestratorState) -> OrchestratorState:
    """Mark the start of an execution wave.

    Sets task_status to EXECUTING. Actual subtask dispatch is handled
    by the conditional edge (Send-based parallel dispatch).
    """
    _ensure_state(state)

    return {
        "task_status": TASK_STATUS_EXECUTING,
        "current_step": state.get("current_step", 0) + 1,
    }


def execute_subtask_node(state: OrchestratorState) -> OrchestratorState:
    """Placeholder execution node for a single subtask.

    This is a controlled placeholder — Phase 4 will replace this with
    real specialized agent execution. No shell commands, no code
    execution, no external actions.

    Expects the state to contain a ``_current_subtask`` field set by the
    dispatch mechanism.
    """
    _ensure_state(state)

    subtask = state.get("_current_subtask")
    if not subtask:
        return {
            "errors": ["execute_subtask_node called without subtask."],
        }

    subtask_id = subtask.get("subtask_id", "unknown")
    description = subtask.get("description", "")

    # Placeholder execution: simulate successful completion
    result = {
        "subtask_id": subtask_id,
        "description": description,
        "status": "completed",
        "output": f"Placeholder result for: {description}",
        "executed_by": "placeholder_worker",
    }

    return {
        "execution_results": {subtask_id: result},
    }


def aggregate_results_node(state: OrchestratorState) -> OrchestratorState:
    """Aggregate all subtask results into a final response.

    Combines execution_results into a coherent summary. Does not
    perform any external actions.
    """
    _ensure_state(state)

    results = state.get("execution_results", {})
    errors = state.get("errors", [])

    if errors:
        final_response = (
            f"Task '{state.get('task_description', '')}' completed with "
            f"{len(errors)} error(s). {len(results)} subtask(s) succeeded."
        )
    else:
        final_response = (
            f"Task '{state.get('task_description', '')}' completed "
            f"successfully. {len(results)} subtask(s) executed."
        )

    return {
        "task_status": TASK_STATUS_COMPLETED,
        "final_response": final_response,
    }


def error_handler_node(state: OrchestratorState) -> OrchestratorState:
    """Handle workflow errors and decide retry vs terminal failure.

    Increments retry_count. If retries are exhausted, sets terminal
    failure status. Otherwise, allows the graph to retry planning.
    """
    _ensure_state(state)

    retry_count = state.get("retry_count", 0)
    errors = list(state.get("errors", []))

    # Check if we've exhausted retries
    settings = get_settings()
    max_retries = settings.orchestrator_max_retries

    if retry_count >= max_retries:
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": errors + [f"Max orchestrator retries ({max_retries}) exceeded."],
            "final_response": (
                f"Task '{state.get('task_description', '')}' failed after {max_retries} retries."
            ),
        }

    # Allow retry — reset status to planning
    return {
        "task_status": TASK_STATUS_PLANNING,
        "errors": errors,
    }


def approval_gate_node(state: OrchestratorState) -> OrchestratorState:
    """Human approval checkpoint.

    Sets approval_status to PENDING and interrupts the graph using
    LangGraph's interrupt mechanism. The graph will pause here until
    resumed with approval_status set to "approved" or "rejected".

    No external actions are taken. Approval must be explicit — this
    node never auto-approves.
    """
    _ensure_state(state)

    plan = state.get("execution_plan", {})
    if not plan.get("requires_human_approval", False):
        return {
            "approval_status": "approved",
        }

    # Interrupt the graph — requires a checkpointer (MemorySaver by default)
    # The interrupt value contains information for the human reviewer.
    interrupt_value = {
        "task_id": state.get("task_id"),
        "task_description": state.get("task_description"),
        "approval_reason": plan.get("approval_reason", "No reason provided."),
        "plan_id": plan.get("plan_id"),
        "subtasks": state.get("subtasks", []),
    }

    # LangGraph interrupt: pauses execution and waits for resume
    interrupt(interrupt_value)

    # This line is reached only if interrupt is overridden or in test mode
    return {
        "approval_status": APPROVAL_STATUS_PENDING,
    }


def finalize_node(state: OrchestratorState) -> OrchestratorState:
    """Produce the final response and mark the workflow complete.

    Returns the final state with task_status set appropriately.
    """
    _ensure_state(state)

    task_status = state.get("task_status", "pending")
    if not is_valid_status(task_status):
        return {
            "task_status": TASK_STATUS_FAILED,
            "errors": [f"Invalid task status: {task_status}"],
            "final_response": "Workflow terminated with invalid status.",
        }

    return {
        "task_status": task_status,
    }
