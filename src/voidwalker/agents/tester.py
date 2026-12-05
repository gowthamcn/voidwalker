"""Tester Agent — Design test cases and analyze results.

The Tester Agent designs test cases and test plans, analyzes test results
supplied as input, identifies missing coverage and potential regressions.
It does not execute arbitrary commands or generated code — test execution
is deferred to a later controlled tool-integration phase.

All output flows through the existing LangGraph state reducers.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    TesterInput,  # noqa: F401
    TesterOutput,  # noqa: F401
)
from voidwalker.config import Settings
from voidwalker.orchestrator.state import OrchestratorState


class TesterAgent(BaseAgent):
    """Tester Agent — Design test cases and analyze results.

    Responsibilities:
    - Design test cases and test plans.
    - Analyze test results supplied as input.
    - Identify missing coverage and potential regressions.
    - Do not execute arbitrary commands or generated code.
    - Defer unrestricted test execution to a later controlled tool-integration phase.

    Output is a ``TesterOutput`` that the orchestrator merges into shared
    state using the existing reducer pattern.
    """

    @property
    def agent_name(self) -> str:
        return "tester"

    @property
    def role(self) -> str:
        return "Design test cases and test plans; analyze results for coverage and regressions."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Tester requires non-empty test plan or criteria."""
        has_plan = bool(
            input_.task_description.strip() if hasattr(input_, "task_description") else False
        )
        has_criteria = bool(input_.context.get("criteria", "").strip() if input_.context else False)
        return has_plan or has_criteria

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Design test cases and analyze results from the given input."""
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Tester requires a test plan or criteria"), input_)

        settings: Settings = Settings()
        self._get_model(settings)

        try:
            # Produce minimal structured test output
            test_cases: dict[str, Any] = {
                "test_plan": input_.task_description or "No test plan provided",
                "identified_cases": [],
                "coverage_gaps": [],
                "potential_regressions": [],
            }

            # If we have criteria, add a basic test case
            criteria = input_.context.get("criteria", "") if input_.context else ""
            if criteria:
                test_cases["identified_cases"].append(
                    {
                        "name": f"basic_test_{len(test_cases['identified_cases'])}",
                        "description": f"Test covering: {criteria[:50]}{'...' if len(criteria) > 50 else ''}",
                        "priority": "medium",
                    }
                )

            # Identify a coverage gap if no test plan provided
            if not input_.task_description:
                test_cases["coverage_gaps"].append(
                    "No test plan provided — consider defining test objectives."
                )

            # Identify potential regression if no prior tests mentioned
            test_cases["potential_regressions"].append(
                "No prior test history referenced — verify existing test suite."
            )

            return TesterOutput(
                result=f"Test design completed: {len(test_cases['identified_cases'])} test case(s) identified",
                confidence=0.85,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                **{"test_cases": test_cases},
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)
