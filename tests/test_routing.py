"""Unit tests for VOIDWALKER orchestrator conditional routing."""

from __future__ import annotations

from voidwalker.orchestrator.routing import (
    route_after_approval,
    route_after_execution,
    route_after_validation,
    route_plan,
    should_require_approval,
)
from voidwalker.orchestrator.state import (
    APPROVAL_STATUS_APPROVED,
    APPROVAL_STATUS_NONE,
    APPROVAL_STATUS_PENDING,
    APPROVAL_STATUS_REJECTED,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_EXECUTING,
    TASK_STATUS_PENDING,
    TASK_STATUS_PLANNING,
    TASK_STATUS_VALIDATING,
    is_valid_status,
)


def make_state(
    task_status: str = TASK_STATUS_PENDING,
    execution_plan: dict | None = None,
    execution_results: dict | None = None,
    approval_status: str = APPROVAL_STATUS_NONE,
    requires_human_approval: bool = False,
) -> dict:
    """Helper to create a state dict for routing tests."""
    return {
        "task_status": task_status,
        "execution_plan": execution_plan,
        "execution_results": execution_results or {},
        "approval_status": approval_status,
        "requires_human_approval": requires_human_approval,
        "task_id": "test_1",
        "original_task": "Test task",
        "task_description": "Test task",
        "subtasks": [],
        "dependencies": {},
        "current_step": 0,
        "errors": [],
        "retry_count": 0,
        "final_response": None,
    }


def test_route_after_validation_valid() -> None:
    """route_after_validation should return 'route_plan' for valid status."""
    state = make_state(task_status=TASK_STATUS_VALIDATING)
    assert route_after_validation(state) == "route_plan"


def test_route_after_validation_failed() -> None:
    """route_after_validation should return 'error_handler' for failed status."""
    state = make_state(task_status=TASK_STATUS_FAILED)
    assert route_after_validation(state) == "error_handler"


def test_route_after_validation_invalid() -> None:
    """route_after_validation should return 'error_handler' for invalid status."""
    state = make_state(task_status="invalid_status")
    assert route_after_validation(state) == "error_handler"


def test_should_require_approval_not_required() -> None:
    """should_require_approval should return 'execute_wave' when not required."""
    state = make_state(
        requires_human_approval=False,
        approval_status=APPROVAL_STATUS_NONE,
    )
    assert should_require_approval(state) == "execute_wave"


def test_should_require_approval_required_not_granted() -> None:
    """should_require_approval should return 'approval_gate' when required but not granted."""
    plan = {"requires_human_approval": True}
    state = make_state(
        execution_plan=plan,
        approval_status=APPROVAL_STATUS_NONE,
    )
    assert should_require_approval(state) == "approval_gate"


def test_should_require_approval_required_pending() -> None:
    """should_require_approval should return 'approval_gate' when pending."""
    plan = {"requires_human_approval": True}
    state = make_state(
        execution_plan=plan,
        approval_status=APPROVAL_STATUS_PENDING,
    )
    assert should_require_approval(state) == "approval_gate"


def test_should_require_approval_required_approved() -> None:
    """should_require_approval should return 'execute_wave' when approved."""
    plan = {"requires_human_approval": True}
    state = make_state(
        execution_plan=plan,
        approval_status=APPROVAL_STATUS_APPROVED,
    )
    assert should_require_approval(state) == "execute_wave"


def test_should_require_approval_required_rejected() -> None:
    """should_require_approval should return 'error_handler' when rejected."""
    plan = {"requires_human_approval": True}
    state = make_state(
        execution_plan=plan,
        approval_status=APPROVAL_STATUS_REJECTED,
    )
    assert should_require_approval(state) == "error_handler"


def test_route_after_approval_approved() -> None:
    """route_after_approval should return 'execute_wave' when approved."""
    state = make_state(approval_status=APPROVAL_STATUS_APPROVED)
    assert route_after_approval(state) == "execute_wave"


def test_route_after_approval_rejected() -> None:
    """route_after_approval should return 'error_handler' when rejected."""
    state = make_state(approval_status=APPROVAL_STATUS_REJECTED)
    assert route_after_approval(state) == "error_handler"


def test_route_after_execution_all_complete() -> None:
    """route_after_execution should return 'aggregate_results' when all done."""
    plan = {
        "subtasks": [
            {"subtask_id": "subtask_1", "depends_on": []},
            {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
        ]
    }
    state = make_state(
        task_status=TASK_STATUS_EXECUTING,
        execution_plan=plan,
        execution_results={"subtask_1": {}, "subtask_2": {}},
    )
    assert route_after_execution(state) == "aggregate_results"


def test_route_after_execution_more_ready() -> None:
    """route_after_execution should return 'execute_wave' when more subtasks ready."""
    plan = {
        "subtasks": [
            {"subtask_id": "subtask_1", "depends_on": []},
            {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
        ]
    }
    state = make_state(
        task_status=TASK_STATUS_EXECUTING,
        execution_plan=plan,
        execution_results={"subtask_1": {}},
    )
    assert route_after_execution(state) == "execute_wave"


def test_route_after_execution_deadlock() -> None:
    """route_after_execution should return 'error_handler' on deadlock."""
    plan = {
        "subtasks": [
            {"subtask_id": "subtask_1", "depends_on": ["subtask_2"]},
            {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
        ]
    }
    state = make_state(
        task_status=TASK_STATUS_EXECUTING,
        execution_plan=plan,
        execution_results={},
    )
    assert route_after_execution(state) == "error_handler"


def test_route_plan_validating() -> None:
    """route_plan should proceed from TASK_STATUS_VALIDATING."""
    plan = {
        "subtasks": [
            {"subtask_id": "subtask_1", "depends_on": []},
        ],
        "requires_human_approval": False,
    }
    state = make_state(
        task_status=TASK_STATUS_VALIDATING,
        execution_plan=plan,
    )
    result = route_plan(state)
    # Should dispatch Send or go to aggregate/error
    assert result in ("aggregate_results", "error_handler", "execute_wave")


def test_route_plan_failed() -> None:
    """route_plan should return 'error_handler' for failed status."""
    state = make_state(task_status=TASK_STATUS_FAILED)
    assert route_plan(state) == "error_handler"


def test_is_valid_status() -> None:
    """is_valid_status should work correctly."""
    assert is_valid_status(TASK_STATUS_PENDING) is True
    assert is_valid_status(TASK_STATUS_COMPLETED) is True
    assert is_valid_status("bogus") is False
