"""Self-correction LangGraph integration tests."""

from __future__ import annotations

from voidwalker.orchestrator.state import OrchestratorState
from voidwalker.config import Settings
from voidwalker.self_correction.integration import (
    route_after_failure,
    retry_decision_node,
)


def test_route_after_failure_creates_command():
    """route_after_failure should return a Command with goto=diagnose_failure."""
    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=["test error"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=0,
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = route_after_failure(state)
    assert result.goto == "diagnose_failure"


def test_route_after_failure_exhausted_retries():
    """route_after_failure should escalate when retries exhausted."""
    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=["test error"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=5,  # >= max_retries (3)
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = route_after_failure(state)
    assert result.goto == "escalate_failure"


def test_route_after_failure_no_errors():
    """route_after_failure with no errors should go to diagnose_failure."""
    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=[],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=0,
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = route_after_failure(state)
    assert result.goto == "diagnose_failure"


def test_retry_decision_under_limit():
    """retry_decision_node should allow retry when under limit."""
    from voidwalker.self_correction.integration import retry_decision_node
    from voidwalker.orchestrator.state import OrchestratorState
    from voidwalker.config import Settings

    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=["test error"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=2,  # < max_retries (3)
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = retry_decision_node(state)
    assert result.goto == "diagnose_failure"


def test_retry_decision_over_limit():
    """retry_decision_node should escalate when over limit."""
    from voidwalker.self_correction.integration import retry_decision_node
    from voidwalker.orchestrator.state import OrchestratorState
    from voidwalker.config import Settings

    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=["test error"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=5,  # >= max_retries (3)
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = retry_decision_node(state)
    assert result.goto == "escalate_failure"


def test_retry_decision_permanent_failure():
    """retry_decision_node should not retry permanent failures."""
    from voidwalker.self_correction.integration import retry_decision_node
    from voidwalker.orchestrator.state import OrchestratorState
    from voidwalker.config import Settings

    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task with syntax error",
        task_status="failed",
        errors=["syntax error: invalid syntax in generated code"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=1,
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = retry_decision_node(state)
    # Permanent failures should escalate, not retry
    assert result.goto == "escalate_failure"


def test_retry_decision_permanent_failure_with_different_phrasing():
    """retry_decision_node should not retry permanent failures with different phrasing."""
    from voidwalker.self_correction.integration import retry_decision_node
    from voidwalker.orchestrator.state import OrchestratorState
    from voidwalker.config import Settings

    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=["path escape detected"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=1,
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = retry_decision_node(state)
    assert result.goto == "escalate_failure"


def test_retry_decision_other_error_allows_retry():
    """retry_decision_node should allow retry for non-permanent errors."""
    from voidwalker.self_correction.integration import retry_decision_node
    from voidwalker.orchestrator.state import OrchestratorState
    from voidwalker.config import Settings

    settings = Settings()
    state = OrchestratorState(
        task_id="test_1",
        original_task="test task",
        task_description="test task",
        task_status="failed",
        errors=["some other error message"],
        task_analysis=None,
        execution_plan=None,
        subtasks=[],
        dependencies={},
        current_step=0,
        execution_results={},
        retry_count=1,  # < max_retries
        requires_human_approval=False,
        approval_status="none",
        final_response=None,
        _current_agent="developer",
    )

    result = retry_decision_node(state)
    assert result.goto == "diagnose_failure"