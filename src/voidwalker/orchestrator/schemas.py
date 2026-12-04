"""Pydantic schemas for planner output validation.

All planner output is validated against these schemas before entering
execution. Invalid model output is rejected — never silently coerced.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class SubtaskSpec(BaseModel):
    """A single subtask in an execution plan."""

    subtask_id: str = Field(
        ...,
        description="Unique identifier for this subtask.",
    )
    description: str = Field(
        ...,
        description="Human-readable description of what this subtask does.",
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description="List of subtask_id values this subtask depends on.",
    )
    parallel_eligible: bool = Field(
        default=True,
        description="Whether this subtask can run in parallel with others.",
    )
    estimated_complexity: str = Field(
        default="medium",
        description="Estimated complexity: low, medium, or high.",
    )


class ExecutionPlan(BaseModel):
    """Structured execution plan produced by the planner."""

    plan_id: str = Field(..., description="Unique identifier for this plan.")
    objective: str = Field(
        ...,
        description="High-level objective derived from the user request.",
    )
    constraints: list[str] = Field(
        default_factory=list,
        description="Constraints and assumptions identified from the request.",
    )
    subtasks: list[SubtaskSpec] = Field(
        ...,
        description="Ordered list of subtasks to execute.",
    )
    requires_human_approval: bool = Field(
        default=False,
        description="Whether the plan requires human approval before execution.",
    )
    approval_reason: str | None = Field(
        default=None,
        description="Reason human approval is required, if applicable.",
    )

    @model_validator(mode="after")
    def _validate_plan(self) -> ExecutionPlan:
        """Validate plan coherence: unique IDs, valid deps, no cycles."""
        subtask_ids = {s.subtask_id for s in self.subtasks}

        # Check for duplicate subtask IDs
        if len(subtask_ids) != len(self.subtasks):
            raise ValueError("Duplicate subtask IDs found in plan.")  # noqa: TRY003

        # Check each subtask's dependencies
        for subtask in self.subtasks:
            # No self-dependency
            if subtask.subtask_id in subtask.depends_on:
                raise ValueError(  # noqa: TRY003
                    f"Subtask {subtask.subtask_id} depends on itself."
                )
            # All dependencies must reference existing subtasks
            for dep_id in subtask.depends_on:
                if dep_id not in subtask_ids:
                    raise ValueError(  # noqa: TRY003
                        f"Subtask {subtask.subtask_id} depends on unknown subtask {dep_id}."
                    )

        # Check for circular dependencies using DFS
        self._detect_cycles(subtask_ids)

        # Every subtask must be reachable (no orphaned subtasks unless they
        # have no dependencies and are not depended upon — they're still
        # reachable as entry points)
        # Reachability: a subtask is reachable if it has no unsatisfied
        # dependencies or all its dependencies are reachable.
        # Since we already validated all deps exist, we just check cycles.

        return self

    def _detect_cycles(self, subtask_ids: set[str]) -> None:
        """Detect circular dependencies using DFS with coloring."""
        # Build adjacency: subtask_id -> list of dependencies
        adj: dict[str, list[str]] = {}
        for subtask in self.subtasks:
            adj[subtask.subtask_id] = list(subtask.depends_on)

        # 0 = unvisited, 1 = in progress, 2 = done
        color: dict[str, int] = dict.fromkeys(subtask_ids, 0)

        def dfs(node: str, path: list[str]) -> None:
            color[node] = 1
            path.append(node)
            for dep in adj.get(node, []):
                if color[dep] == 1:
                    cycle = " -> ".join(path + [dep])
                    raise ValueError(  # noqa: TRY003
                        f"Circular dependency detected: {cycle}"
                    )
                if color[dep] == 0:
                    dfs(dep, path)
            path.pop()
            color[node] = 2

        for sid in subtask_ids:
            if color[sid] == 0:
                dfs(sid, [])

    def get_ready_subtasks(self, completed_ids: set[str]) -> list[SubtaskSpec]:
        """Return subtasks whose dependencies are all in completed_ids."""
        return [
            s
            for s in self.subtasks
            if all(dep in completed_ids for dep in s.depends_on)
            and s.subtask_id not in completed_ids
        ]

    def get_all_subtask_ids(self) -> list[str]:
        """Return all subtask IDs in plan order."""
        return [s.subtask_id for s in self.subtasks]


class TaskAnalysis(BaseModel):
    """Structured output from the task analysis step."""

    objective: str = Field(..., description="High-level objective.")
    constraints: list[str] = Field(
        default_factory=list,
        description="Constraints and assumptions.",
    )
    complexity: str = Field(
        default="medium",
        description="Estimated complexity: low, medium, or high.",
    )
    requires_human_approval: bool = Field(
        default=False,
        description="Whether the task likely needs human approval.",
    )
    approval_reason: str | None = Field(
        default=None,
        description="Reason for human approval requirement.",
    )
    suggested_subtask_count: int = Field(
        default=3,
        ge=1,
        le=20,
        description="Suggested number of subtasks.",
    )
