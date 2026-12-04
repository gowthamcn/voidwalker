"""Intelligent planner for VOIDWALKER orchestrator.

Analyzes user requests and generates structured execution plans using
the Phase 2 model integration layer. All planner output is validated
against Pydantic schemas before entering execution.
"""

from __future__ import annotations

import json
import re

from voidwalker.config import Settings
from voidwalker.model_factory import create_model
from voidwalker.orchestrator.errors import PlannerError
from voidwalker.orchestrator.schemas import ExecutionPlan, TaskAnalysis
from voidwalker.orchestrator.validators import PlanValidationError, validate_plan_dict


def _extract_json(text: str) -> str:
    """Extract a JSON object from LLM output text.

    Looks for a fenced JSON code block first, then falls back to
    finding the first balanced { ... } object.
    """
    # Try fenced code block ```json ... ```
    match = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Fallback: find first { and matching }
    start = text.find("{")
    if start == -1:
        raise PlannerError("No JSON object found in planner output.")  # noqa: TRY003

    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]

    raise PlannerError(  # noqa: TRY003
        "No complete JSON object found in planner output."
    )


class Planner:
    """Intelligent planner that analyzes tasks and generates execution plans.

    Uses the Phase 2 model factory to create a provider and invoke it
    with structured prompts. All output is validated via Pydantic.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._provider = create_model(settings)

    def analyze(self, task_description: str) -> TaskAnalysis:
        """Analyze a user task and return structured analysis.

        Args:
            task_description: The user's task description.

        Returns:
            A validated TaskAnalysis.

        Raises:
            PlannerError: If analysis fails or output is invalid.
        """
        prompt = (
            "You are a task analysis assistant. Analyze the following "
            "user request and return a JSON object with these fields:\n"
            "- objective: high-level objective (string)\n"
            "- constraints: list of constraints and assumptions (list of strings)\n"
            "- complexity: estimated complexity (low, medium, or high)\n"
            "- requires_human_approval: whether this needs human approval (bool)\n"
            "- approval_reason: reason for approval, if any (string or null)\n"
            "- suggested_subtask_count: suggested number of subtasks (1-20)\n\n"
            f"User request: {task_description}\n\n"
            "Return ONLY valid JSON, no markdown fences or extra text."
        )

        try:
            response = self._provider.invoke(prompt)
        except Exception as exc:
            raise PlannerError(  # noqa: TRY003
                f"Task analysis invocation failed: {exc}"
            ) from exc

        try:
            json_text = _extract_json(response.content)
            data = json.loads(json_text)
            return TaskAnalysis(**data)
        except (json.JSONDecodeError, ValueError) as exc:
            raise PlannerError(  # noqa: TRY003
                f"Failed to parse task analysis output: {exc}"
            ) from exc

    def plan(
        self,
        task_description: str,
        analysis: TaskAnalysis,
    ) -> ExecutionPlan:
        """Generate an execution plan from task analysis.

        Args:
            task_description: The user's task description.
            analysis: Validated task analysis.

        Returns:
            A validated ExecutionPlan.

        Raises:
            PlannerError: If planning fails or output is invalid.
            PlanValidationError: If the plan fails coherence validation.
        """
        prompt = (
            "You are a planning assistant. Create an execution plan for "
            "the following task.\n\n"
            f"User request: {task_description}\n"
            f"Objective: {analysis.objective}\n"
            f"Constraints: {', '.join(analysis.constraints) or 'none'}\n"
            f"Complexity: {analysis.complexity}\n"
            f"Requires human approval: {analysis.requires_human_approval}\n\n"
            "Return a JSON object with these fields:\n"
            "- plan_id: unique plan identifier (string)\n"
            "- objective: high-level objective (string)\n"
            "- constraints: list of constraints (list of strings)\n"
            "- subtasks: list of subtask objects, each with:\n"
            "  - subtask_id: unique ID (string like 'subtask_1')\n"
            "  - description: what this subtask does (string)\n"
            "  - depends_on: list of subtask_ids this depends on (list of strings)\n"
            "  - parallel_eligible: can run in parallel (bool)\n"
            "  - estimated_complexity: low/medium/high (string)\n"
            "- requires_human_approval: bool\n"
            "- approval_reason: string or null\n\n"
            "Rules:\n"
            "1. Each subtask_id must be unique.\n"
            "2. depends_on must only reference existing subtask_ids.\n"
            "3. No subtask can depend on itself.\n"
            "4. No circular dependencies.\n"
            "5. At least one subtask must have no dependencies (entry point).\n"
            "6. Return ONLY valid JSON, no markdown fences or extra text."
        )

        try:
            response = self._provider.invoke(prompt)
        except Exception as exc:
            raise PlannerError(  # noqa: TRY003
                f"Planning invocation failed: {exc}"
            ) from exc

        try:
            json_text = _extract_json(response.content)
            data = json.loads(json_text)
            plan = validate_plan_dict(data)
            return plan  # noqa: TRY300
        except (json.JSONDecodeError, ValueError) as exc:
            if isinstance(exc, PlanValidationError):
                raise
            raise PlannerError(  # noqa: TRY003
                f"Failed to parse planning output: {exc}"
            ) from exc

    def create_plan(
        self,
        task_description: str,
    ) -> tuple[TaskAnalysis, ExecutionPlan]:
        """Analyze and plan a task in one call.

        Args:
            task_description: The user's task description.

        Returns:
            Tuple of (TaskAnalysis, ExecutionPlan).
        """
        analysis = self.analyze(task_description)
        plan = self.plan(task_description, analysis)
        return analysis, plan
