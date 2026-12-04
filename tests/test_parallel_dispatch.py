"""Tests for VOIDWALKER orchestrator parallel dispatch logic."""

from __future__ import annotations

from voidwalker.orchestrator.graph import (
    _all_subtasks_complete,
    _detect_deadlock,
    _get_ready_subtasks,
)


def test_get_ready_subtasks_none_ready() -> None:
    """_get_ready_subtasks should return empty when no deps are met."""
    state = {
        "execution_plan": {
            "subtasks": [
                {
                    "subtask_id": "subtask_2",
                    "depends_on": ["subtask_1"],
                }
            ]
        },
        "execution_results": {},
    }
    ready = _get_ready_subtasks(state)
    assert ready == []


def test_get_ready_subtasks_entry_point() -> None:
    """_get_ready_subtasks should return subtasks with no dependencies."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
                {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
            ]
        },
        "execution_results": {},
    }
    ready = _get_ready_subtasks(state)
    assert len(ready) == 1
    assert ready[0]["subtask_id"] == "subtask_1"


def test_get_ready_subtasks_after_completion() -> None:
    """_get_ready_subtasks should return newly ready after deps complete."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
                {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
                {"subtask_id": "subtask_3", "depends_on": ["subtask_1"]},
            ]
        },
        "execution_results": {"subtask_1": {"status": "done"}},
    }
    ready = _get_ready_subtasks(state)
    assert len(ready) == 2
    ready_ids = {s["subtask_id"] for s in ready}
    assert ready_ids == {"subtask_2", "subtask_3"}


def test_get_ready_subtasks_excludes_completed() -> None:
    """_get_ready_subtasks should exclude already completed subtasks."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
            ]
        },
        "execution_results": {"subtask_1": {"status": "done"}},
    }
    ready = _get_ready_subtasks(state)
    assert ready == []


def test_all_subtasks_complete() -> None:
    """_all_subtasks_complete should return True when all have results."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
                {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
            ]
        },
        "execution_results": {"subtask_1": {}, "subtask_2": {}},
    }
    assert _all_subtasks_complete(state) is True


def test_all_subtasks_complete_not_all() -> None:
    """_all_subtasks_complete should return False when not all have results."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
                {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
            ]
        },
        "execution_results": {"subtask_1": {}},
    }
    assert _all_subtasks_complete(state) is False


def test_all_subtasks_complete_no_plan() -> None:
    """_all_subtasks_complete should return True when no plan."""
    state = {"execution_plan": None, "execution_results": {}}
    assert _all_subtasks_complete(state) is True


def test_detect_deadlock_no_deadlock() -> None:
    """_detect_deadlock should return False when subtasks are ready."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
                {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
            ]
        },
        "execution_results": {},
    }
    assert _detect_deadlock(state) is False


def test_detect_deadlock_deadlock() -> None:
    """_detect_deadlock should return True on circular dependency deadlock."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": ["subtask_2"]},
                {"subtask_id": "subtask_2", "depends_on": ["subtask_1"]},
            ]
        },
        "execution_results": {},
    }
    assert _detect_deadlock(state) is True


def test_detect_deadlock_all_complete() -> None:
    """_detect_deadlock should return False when all complete."""
    state = {
        "execution_plan": {
            "subtasks": [
                {"subtask_id": "subtask_1", "depends_on": []},
            ]
        },
        "execution_results": {"subtask_1": {}},
    }
    assert _detect_deadlock(state) is False


def test_detect_deadlock_no_plan() -> None:
    """_detect_deadlock should return False when no plan."""
    state = {"execution_plan": None, "execution_results": {}}
    assert _detect_deadlock(state) is False
