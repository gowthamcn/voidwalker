"""Plan validation for the VOIDWALKER orchestrator.

Validates execution plans for coherence and actionability before any
subtask is dispatched. Invalid plans are rejected with clear errors.
"""

from __future__ import annotations

from typing import Any

from voidwalker.orchestrator.schemas import ExecutionPlan


class PlanValidationError(Exception):
    """Raised when an execution plan fails validation."""


def validate_plan(plan: ExecutionPlan) -> None:
    """Validate an execution plan for coherence and actionability.

    Raises:
        PlanValidationError: If the plan is invalid.
    """
    # Pydantic already validated: unique IDs, valid deps, no self-deps,
    # no circular dependencies. Additional coherence checks below.

    # Every subtask must be reachable: either has no dependencies, or
    # all its dependencies exist (already validated) and form a DAG
    # (already validated). Since we check cycles above, all subtasks
    # in a DAG are reachable from some entry point.

    # Check that at least one subtask has no dependencies (entry point)
    entry_points = [s for s in plan.subtasks if not s.depends_on]
    if not entry_points:
        raise PlanValidationError(  # noqa: TRY003
            "Plan has no entry-point subtask (all subtasks have dependencies)."
        )

    # Check that every subtask is reachable from an entry point through
    # dependency chains (i.e., no disconnected subgraphs with only
    # internal dependencies that are never "unblocked").
    # In a DAG, every node is reachable from some entry point by
    # following dependencies backward, so this is guaranteed.

    # Validate that parallel_eligible subtasks don't have dependencies
    # that would prevent parallel execution (warning only, not an error)
    for subtask in plan.subtasks:
        if subtask.parallel_eligible and subtask.depends_on:
            # This is fine — it can run in parallel with other
            # subtasks that don't depend on it or its dependencies.
            pass


def validate_plan_dict(plan_dict: dict[str, Any]) -> ExecutionPlan:
    """Validate and parse a raw plan dict into an ExecutionPlan.

    Args:
        plan_dict: Raw dict from planner LLM output.

    Returns:
        A validated ExecutionPlan.

    Raises:
        PlanValidationError: If the dict cannot be parsed or validated.
    """
    try:
        return ExecutionPlan(**plan_dict)
    except Exception as exc:
        raise PlanValidationError(  # noqa: TRY003
            f"Plan validation failed: {exc}"
        ) from exc
