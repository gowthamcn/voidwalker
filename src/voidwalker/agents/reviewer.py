"""Reviewer Agent — Review designs, code, and implementations.

The Reviewer Agent reviews proposed designs, implementation summaries,
and code. It identifies defects, security issues, and maintainability
risks. It returns structured findings and recommendations. It does not
automatically commit or modify code.

All output flows through the existing LangGraph state reducers.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    ReviewerInput,  # noqa: F401
    ReviewerOutput,  # noqa: F401
)
from voidwalker.config import Settings
from voidwalker.orchestrator.state import OrchestratorState


class ReviewerAgent(BaseAgent):
    """Reviewer Agent — Review designs, code, and implementations.

    Responsibilities:
    - Review proposed designs, implementation summaries, and code.
    - Identify defects, security issues, and maintainability risks.
    - Return structured findings and recommendations.
    - Do not automatically commit or modify code.

    Output is a ``ReviewerOutput\" that the orchestrator merges into shared
    state using the existing reducer pattern.
    """

    @property
    def agent_name(self) -> str:
        return "reviewer"

    @property
    def role(self) -> str:
        return "Review designs, code, and implementations; identify defects and risks."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Reviewer requires non-empty design or code to review."""
        has_design = (
            bool(input_.task_description.strip()) if hasattr(input_, "task_description") else False
        )
        has_code = (
            bool(input_.context.get("design_or_code", "").strip()) if input_.context else False
        )
        return has_design or has_code

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Review the given design or code and produce structured findings."""
        if not self.validate_input(input_):
            return self.handle_error(
                ValueError("Reviewer requires design or code to review"), input_
            )

        settings: Settings = Settings()
        self._get_model(settings)

        try:
            review_target = (
                input_.task_description
                if hasattr(input_, "task_description")
                else input_.context.get("design_or_code", "")
            )

            # Produce structured review findings
            defects: dict[str, Any] = {
                "identified_defects": [],
                "security_issues": [],
                "maintainability_risks": [],
            }

            # Simple heuristic-based defect identification
            target = review_target.lower() if review_target else ""

            if "TODO" in target or "FIXME" in target:
                defects["identified_defects"].append(
                    {
                        "type": "unresolved_todo",
                        "description": "TODO or FIXME marker found in design/code.",
                        "severity": "medium",
                    }
                )

            if "hardcode" in target or "password" in target or "secret" in target:
                defects["security_issues"].append(
                    {
                        "type": "potential_secret_hardcoded",
                        "description": "Possible hardcoded credential or secret detected.",
                        "severity": "high",
                    }
                )

            if "TODO" not in target and "FIXME" not in target:
                defects["maintainability_risks"].append(
                    {
                        "type": "no_todos_or_fixes",
                        "description": "No TODO/FIXME markers — ensure progress is tracked.",
                        "severity": "low",
                    }
                )

            # Generate recommendations based on findings
            recommendations: dict[str, Any] = {
                "identified_recommendations": [],
                "priority_actions": [],
            }

            if defects["identified_defects"]:
                recommendations["identified_recommendations"].append(
                    "Address identified defects before proceeding."
                )
                recommendations["priority_actions"].append("Fix defects before integration.")

            if defects["security_issues"]:
                recommendations["identified_recommendations"].append(
                    "Remove or secure any hardcoded secrets before proceeding."
                )
                recommendations["priority_actions"].append("Security review required.")

            # Always add a general recommendation
            recommendations["identified_recommendations"].append(
                "Conduct periodic code review cycles."
            )
            recommendations["priority_actions"].append("Schedule regular review checkpoints.")

            return ReviewerOutput(
                result=f"Review complete: {len(defects['identified_defects'])} defect(s), "
                f"{len(defects['security_issues'])} security issue(s), "
                f"{len(defects['maintainability_risks'])} maintainability risk(s) identified",
                confidence=0.85,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                **{
                    "defects": defects,
                    "recommendations": recommendations,
                },
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)
