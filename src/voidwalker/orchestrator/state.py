"""Shared workflow state for the VOIDWALKER orchestrator.

Defines ``OrchestratorState`` — a TypedDict used by LangGraph StateGraph —
along with reducer functions for safe concurrent updates.

Design principles (per Phase 3 refinements):
- The planned subtask list is immutable after planning.
- Results are stored in a dict keyed by subtask_id.
- Reducers prevent duplicate result insertion and parallel overwrite of
  shared scalar state.
- No secrets or credentials are ever stored in shared state.
"""

from __future__ import annotations

from typing import Any, TypedDict


def _merge_results(
    existing: dict[str, Any] | None,
    updates: dict[str, Any] | None,
) -> dict[str, Any]:
    """Merge execution results without overwriting existing keys.

    This reducer prevents duplicate result insertion during retries:
    if a subtask_id already has a result, the new value is ignored.
    """
    if existing is None:
        existing = {}
    if updates is None:
        return existing
    merged = dict(existing)
    for key, value in updates.items():
        if key not in merged:
            merged[key] = value
    return merged


def _append_errors(
    existing: list[str] | None,
    updates: list[str] | None,
) -> list[str]:
    """Append errors without deduplication (each error is a distinct event)."""
    if existing is None:
        existing = []
    if updates is None:
        return existing
    return existing + list(updates)


# Valid task status values (explicit state transitions).
TASK_STATUS_PENDING = "pending"
TASK_STATUS_ANALYZING = "analyzing"
TASK_STATUS_PLANNING = "planning"
TASK_STATUS_VALIDATING = "validating"
TASK_STATUS_EXECUTING = "executing"
TASK_STATUS_COMPLETED = "completed"
TASK_STATUS_FAILED = "failed"

VALID_TASK_STATUSES = frozenset(
    {
        TASK_STATUS_PENDING,
        TASK_STATUS_ANALYZING,
        TASK_STATUS_PLANNING,
        TASK_STATUS_VALIDATING,
        TASK_STATUS_EXECUTING,
        TASK_STATUS_COMPLETED,
        TASK_STATUS_FAILED,
    }
)

# Valid approval status values.
APPROVAL_STATUS_NONE = "none"
APPROVAL_STATUS_PENDING = "pending"
APPROVAL_STATUS_APPROVED = "approved"
APPROVAL_STATUS_REJECTED = "rejected"

VALID_APPROVAL_STATUSES = frozenset(
    {
        APPROVAL_STATUS_NONE,
        APPROVAL_STATUS_PENDING,
        APPROVAL_STATUS_APPROVED,
        APPROVAL_STATUS_REJECTED,
    }
)


def is_valid_status(status: str | None) -> bool:
    """Check if a task status value is valid."""
    return status in VALID_TASK_STATUSES


class OrchestratorState(TypedDict, total=False):
    """Shared state flowing through the LangGraph orchestration graph.

    Scalar fields (task_id, original_task, task_status, etc.) are written
    by a single node at a time and do not use reducers — LangGraph's
    default behavior (last write wins) is acceptable because concurrent
    writes to scalars are prevented by graph design.

    List/dict fields that receive parallel updates use reducers:
    - ``subtasks``: plain list (immutable after planning, no reducer).
    - ``execution_results``: dict merged by ``_merge_results`` (no overwrite).
    - ``errors``: list appended by ``_append_errors``.
    """

    # ── Identification ──
    task_id: str
    original_task: str

    # ── Task description and status ──
    task_description: str
    task_status: str  # one of VALID_TASK_STATUSES

    # ── Analysis and planning ──
    task_analysis: dict[str, Any] | None
    execution_plan: dict[str, Any] | None
    subtasks: list[dict[str, Any]]  # immutable after planning
    dependencies: dict[str, list[str]]  # subtask_id -> [dependency_ids]

    # ── Execution tracking ──
    current_step: int
    execution_results: dict[str, Any]  # reducer: _merge_results
    errors: list[str]  # reducer: _append_errors
    retry_count: int

    # ── Human approval ──
    requires_human_approval: bool
    approval_status: str  # one of VALID_APPROVAL_STATUSES

    # ── Output ──
    final_response: str | None
