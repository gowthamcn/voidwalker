"""Conditional routing functions for the VOIDWALKER orchestrator graph.

These functions determine the next node based on the current state.
They are pure functions of the state — no side effects.
"""

from __future__ import annotations

from voidwalker.orchestrator.state import (
    TASK_STATUS_FAILED,
    VALID_TASK_STATUSES,
    OrchestratorState,
)


def _subtask_deps(subtask: dict) -> list[str]:
    """Return dependency list for a subtask, reading from the plan entry."""
    return list(subtask.get("depends_on", []))


def route_after_validation(state: OrchestratorState) -> str:
    """Route after plan validation.

    Returns the name of the next node:
    - "route_plan" if the plan is valid
    - "error_handler" if the plan is invalid or status is wrong
    """
    task_status = state.get("task_status", "")

    if task_status == TASK_STATUS_FAILED:
        return "error_handler"

    if task_status not in VALID_TASK_STATUSES:
        return "error_handler"

    # Plan was validated; proceed to routing
    return "route_plan"


def route_plan(state: OrchestratorState) -> str:
    """Route after plan validation — decide execution path.

    Returns:
        - "execute_wave" if there are ready subtasks to dispatch
        - "aggregate_results" if no subtasks remain (simple task)
        - "error_handler" if something is wrong
    """
    task_status = state.get("task_status", "")

    if task_status == TASK_STATUS_FAILED:
        return "error_handler"

    execution_plan = state.get("execution_plan")
    if not execution_plan:
        # No execution plan at all — this is an invalid/missing state
        # (plan_node should always set execution_plan after planning)
        return "error_handler"

    subtasks = execution_plan.get("subtasks", [])
    if not subtasks:
        # Simple task with no subtasks — go straight to aggregation
        return "aggregate_results"

    # Check if any subtasks are ready to execute
    completed_ids = set(state.get("execution_results", {}).keys())

    ready = []
    for subtask in subtasks:
        sid = subtask.get("subtask_id", "")
        deps = _subtask_deps(subtask)
        if sid not in completed_ids and all(dep in completed_ids for dep in deps):
            ready.append(sid)

    if ready:
        return "execute_wave"

    # No ready subtasks — check if all are done
    all_ids = {s.get("subtask_id", "") for s in subtasks}
    if completed_ids >= all_ids:
        return "aggregate_results"

    # There are unfinished subtasks but none are ready — deadlock
    return "error_handler"


def route_after_execution(state: OrchestratorState) -> str:
    """Route after an execution wave completes.

    Returns:
        - "execute_wave" if more subtasks are ready
        - "aggregate_results" if all subtasks are complete
        - "error_handler" if deadlock or error
    """
    task_status = state.get("task_status", "")

    if task_status == TASK_STATUS_FAILED:
        return "error_handler"

    execution_plan = state.get("execution_plan")
    if not execution_plan:
        # No execution plan at all — this is an invalid/missing state
        return "error_handler"

    subtasks = execution_plan.get("subtasks", [])
    all_ids = {s.get("subtask_id", "") for s in subtasks}
    completed_ids = set(state.get("execution_results", {}).keys())

    if completed_ids >= all_ids:
        return "aggregate_results"

    # Check for newly ready subtasks
    ready = []
    for subtask in subtasks:
        sid = subtask.get("subtask_id", "")
        deps = _subtask_deps(subtask)
        if sid not in completed_ids and all(dep in completed_ids for dep in deps):
            ready.append(sid)

    if ready:
        return "execute_wave"

    # Unfinished subtasks exist but none are ready — deadlock
    return "error_handler"


def should_require_approval(state: OrchestratorState) -> str:
    """Determine if human approval is needed before execution.

    Returns:
        - "approval_gate" if approval is required and not yet granted
        - "execute_wave" if approval is not required or already granted
        - "error_handler" if approval was rejected
    """
    plan = state.get("execution_plan") or {}
    requires_approval = plan.get("requires_human_approval", False)
    approval_status = state.get("approval_status", "none")

    if requires_approval and approval_status == "none":
        return "approval_gate"

    if requires_approval and approval_status == "pending":
        return "approval_gate"

    if requires_approval and approval_status == "rejected":
        return "error_handler"

    if requires_approval and approval_status == "approved":
        return "execute_wave"

    # No approval needed
    return "execute_wave"


def route_after_approval(state: OrchestratorState) -> str:
    """Route after human approval checkpoint.

    Returns:
        - "execute_wave" if approved
        - "error_handler" if rejected or pending
    """
    approval_status = state.get("approval_status", "none")

    if approval_status == "approved":
        return "execute_wave"

    if approval_status == "rejected":
        return "error_handler"

    # Still pending — shouldn't happen if graph is correct
    return "error_handler"


def is_valid_status(status: str | None) -> bool:
    """Check if a task status value is valid."""
    return status in VALID_TASK_STATUSES
