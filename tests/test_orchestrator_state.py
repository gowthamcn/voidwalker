"""Tests for VOIDWALKER orchestrator shared state."""

from __future__ import annotations

from voidwalker.orchestrator.state import (
    APPROVAL_STATUS_APPROVED,
    APPROVAL_STATUS_PENDING,
    APPROVAL_STATUS_REJECTED,
    TASK_STATUS_ANALYZING,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_EXECUTING,
    TASK_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_PLANNING,
    TASK_STATUS_VALIDATING,
    VALID_APPROVAL_STATUSES,
    VALID_TASK_STATUSES,
    _append_errors,
    _merge_results,
    is_valid_status,
)


def test_valid_task_statuses() -> None:
    """VALID_TASK_STATUSES should contain all expected status values."""
    assert TASK_STATUS_PENDING in VALID_TASK_STATUSES
    assert TASK_STATUS_ANALYZING in VALID_TASK_STATUSES
    assert TASK_STATUS_PLANNING in VALID_TASK_STATUSES
    assert TASK_STATUS_VALIDATING in VALID_TASK_STATUSES
    assert TASK_STATUS_EXECUTING in VALID_TASK_STATUSES
    assert TASK_STATUS_COMPLETED in VALID_TASK_STATUSES
    assert TASK_STATUS_FAILED in VALID_TASK_STATUSES
    assert len(VALID_TASK_STATUSES) == 7


def test_valid_approval_statuses() -> None:
    """VALID_APPROVAL_STATUSES should contain all expected values."""
    from voidwalker.orchestrator.state import APPROVAL_STATUS_NONE

    assert APPROVAL_STATUS_NONE in VALID_APPROVAL_STATUSES
    assert APPROVAL_STATUS_PENDING in VALID_APPROVAL_STATUSES
    assert APPROVAL_STATUS_APPROVED in VALID_APPROVAL_STATUSES
    assert APPROVAL_STATUS_REJECTED in VALID_APPROVAL_STATUSES
    assert len(VALID_APPROVAL_STATUSES) == 4


def test_is_valid_status() -> None:
    """is_valid_status should recognize valid and invalid statuses."""
    assert is_valid_status("pending") is True
    assert is_valid_status("completed") is True
    assert is_valid_status("failed") is True
    assert is_valid_status("invalid_status") is False
    assert is_valid_status(None) is False


def test_merge_results_no_overwrite() -> None:
    """_merge_results should not overwrite existing keys."""
    existing = {"subtask_1": {"status": "done"}}
    updates = {
        "subtask_1": {"status": "overwritten"},
        "subtask_2": {"status": "done"},
    }
    result = _merge_results(existing, updates)
    assert result["subtask_1"]["status"] == "done"  # not overwritten
    assert result["subtask_2"]["status"] == "done"  # new key added


def test_merge_results_none_existing() -> None:
    """_merge_results should handle None existing."""
    result = _merge_results(None, {"subtask_1": {"status": "done"}})
    assert result == {"subtask_1": {"status": "done"}}


def test_merge_results_none_updates() -> None:
    """_merge_results should handle None updates."""
    existing = {"subtask_1": {"status": "done"}}
    result = _merge_results(existing, None)
    assert result == {"subtask_1": {"status": "done"}}


def test_append_errors() -> None:
    """_append_errors should append errors without deduplication."""
    existing = ["error 1"]
    updates = ["error 2", "error 3"]
    result = _append_errors(existing, updates)
    assert result == ["error 1", "error 2", "error 3"]


def test_append_errors_none() -> None:
    """_append_errors should handle None values."""
    assert _append_errors(None, ["error 1"]) == ["error 1"]
    assert _append_errors(["error 1"], None) == ["error 1"]
    assert _append_errors(None, None) == []
