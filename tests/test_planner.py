"""Unit tests for VOIDWALKER orchestrator planner using mocks."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from voidwalker.config import Settings
from voidwalker.orchestrator.errors import PlannerError
from voidwalker.orchestrator.planner import Planner, _extract_json
from voidwalker.orchestrator.schemas import ExecutionPlan, TaskAnalysis


def test_extract_json_from_fenced_block() -> None:
    """_extract_json should extract JSON from markdown fenced blocks."""
    text = 'Some text\n```json\n{"key": "value"}\n```\nMore text'
    result = _extract_json(text)
    assert result == '{"key": "value"}'


def test_extract_json_from_plain_text() -> None:
    """_extract_json should extract JSON from plain text with braces."""
    text = 'Prefix {"key": "value"} suffix'
    result = _extract_json(text)
    assert result == '{"key": "value"}'


def test_extract_json_no_json() -> None:
    """_extract_json should raise PlannerError when no JSON found."""
    with pytest.raises(PlannerError):
        _extract_json("No JSON here at all.")


def test_planner_analyze_success(settings: Settings) -> None:
    """Planner.analyze should return a valid TaskAnalysis with mocked provider."""
    planner = Planner(settings)

    with patch.object(planner._provider, "invoke") as mock_invoke:
        mock_invoke.return_value.__class__ = type(
            "MockResponse", (), {"content": '{"objective": "test", "constraints": [], "complexity": "low", "requires_human_approval": false, "approval_reason": null, "suggested_subtask_count": 3}'}
        )()
        # Actually, let's use a simpler mock
        mock_response = type("MockResponse", (), {"content": '{"objective": "test objective", "constraints": ["c1"], "complexity": "medium", "requires_human_approval": false, "approval_reason": null, "suggested_subtask_count": 2}'})()
        mock_invoke.return_value = mock_response

        result = planner.analyze("Test task description")

        assert isinstance(result, TaskAnalysis)
        assert result.objective == "test objective"
        assert result.constraints == ["c1"]
        assert result.complexity == "medium"
        assert result.requires_human_approval is False


def test_planner_analyze_invalid_json(settings: Settings) -> None:
    """Planner.analyze should raise PlannerError on invalid JSON output."""
    planner = Planner(settings)

    with patch.object(planner._provider, "invoke") as mock_invoke:
        mock_response = type("MockResponse", (), {"content": "Not JSON at all"})()
        mock_invoke.return_value = mock_response

        with pytest.raises(PlannerError):
            planner.analyze("Test task")


def test_planner_plan_success(settings: Settings) -> None:
    """Planner.plan should return a valid ExecutionPlan with mocked provider."""
    planner = Planner(settings)
    analysis = TaskAnalysis(
        objective="test objective",
        constraints=[],
        complexity="low",
        requires_human_approval=False,
        approval_reason=None,
        suggested_subtask_count=2,
    )

    plan_json = (
        '{"plan_id": "plan_1", "objective": "test objective", '
        '"constraints": [], "subtasks": ['
        '{"subtask_id": "subtask_1", "description": "First task", "depends_on": [], '
        '"parallel_eligible": true, "estimated_complexity": "low"}, '
        '{"subtask_id": "subtask_2", "description": "Second task", "depends_on": ["subtask_1"], '
        '"parallel_eligible": false, "estimated_complexity": "medium"}], '
        '"requires_human_approval": false, "approval_reason": null}'
    )

    with patch.object(planner._provider, "invoke") as mock_invoke:
        mock_response = type("MockResponse", (), {"content": plan_json})()
        mock_invoke.return_value = mock_response

        result = planner.plan("Test task", analysis)

        assert isinstance(result, ExecutionPlan)
        assert result.plan_id == "plan_1"
        assert len(result.subtasks) == 2
        assert result.subtasks[0].subtask_id == "subtask_1"
        assert result.subtasks[1].subtask_id == "subtask_2"
        assert result.subtasks[1].depends_on == ["subtask_1"]


def test_planner_plan_invalid_dependencies(settings: Settings) -> None:
    """Planner.plan should raise PlanValidationError for invalid deps."""
    from voidwalker.orchestrator.validators import PlanValidationError

    planner = Planner(settings)
    analysis = TaskAnalysis(
        objective="test",
        constraints=[],
        complexity="low",
        requires_human_approval=False,
        approval_reason=None,
        suggested_subtask_count=1,
    )

    plan_json = (
        '{"plan_id": "plan_1", "objective": "test", "constraints": [], '
        '"subtasks": ['
        '{"subtask_id": "subtask_1", "description": "Task", "depends_on": ["nonexistent"], '
        '"parallel_eligible": true, "estimated_complexity": "low"}], '
        '"requires_human_approval": false, "approval_reason": null}'
    )

    with patch.object(planner._provider, "invoke") as mock_invoke:
        mock_response = type("MockResponse", (), {"content": plan_json})()
        mock_invoke.return_value = mock_response

        with pytest.raises(PlanValidationError):
            planner.plan("Test task", analysis)


def test_planner_plan_self_dependency(settings: Settings) -> None:
    """Planner.plan should raise PlanValidationError for self-dependency."""
    from voidwalker.orchestrator.validators import PlanValidationError

    planner = Planner(settings)
    analysis = TaskAnalysis(
        objective="test",
        constraints=[],
        complexity="low",
        requires_human_approval=False,
        approval_reason=None,
        suggested_subtask_count=1,
    )

    plan_json = (
        '{"plan_id": "plan_1", "objective": "test", "constraints": [], '
        '"subtasks": ['
        '{"subtask_id": "subtask_1", "description": "Task", "depends_on": ["subtask_1"], '
        '"parallel_eligible": true, "estimated_complexity": "low"}], '
        '"requires_human_approval": false, "approval_reason": null}'
    )

    with patch.object(planner._provider, "invoke") as mock_invoke:
        mock_response = type("MockResponse", (), {"content": plan_json})()
        mock_invoke.return_value = mock_response

        with pytest.raises(PlanValidationError):
            planner.plan("Test task", analysis)


def test_planner_provider_invoke_failure(settings: Settings) -> None:
    """Planner should raise PlannerError when provider invoke fails."""
    planner = Planner(settings)

    with patch.object(planner._provider, "invoke") as mock_invoke:
        mock_invoke.side_effect = RuntimeError("Provider unavailable")

        with pytest.raises(PlannerError):
            planner.analyze("Test task")


def test_get_ready_subtasks() -> None:
    """ExecutionPlan.get_ready_subtasks should return correctly."""
    plan = ExecutionPlan(
        plan_id="plan_1",
        objective="test",
        constraints=[],
        subtasks=[
            {
                "subtask_id": "subtask_1",
                "description": "First",
                "depends_on": [],
                "parallel_eligible": True,
                "estimated_complexity": "low",
            },
            {
                "subtask_id": "subtask_2",
                "description": "Second",
                "depends_on": ["subtask_1"],
                "parallel_eligible": False,
                "estimated_complexity": "medium",
            },
        ],
        requires_human_approval=False,
    )

    ready = plan.get_ready_subtasks(set())
    assert len(ready) == 1
    assert ready[0].subtask_id == "subtask_1"

    ready = plan.get_ready_subtasks({"subtask_1"})
    assert len(ready) == 1
    assert ready[0].subtask_id == "subtask_2"
