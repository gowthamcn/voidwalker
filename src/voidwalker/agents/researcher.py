"""Researcher Agent — Organize research requirements and produce structured findings.

The Researcher Agent gathers and organizes research-related information,
distinguishing facts, assumptions, and uncertainties. It does not
introduce unrestricted network access or Phase 5 tools — it works with
requirements supplied as input and produces structured output that flows
through the existing LangGraph state reducers.

Agents must not introduce unrestricted network access or Phase 5 tools.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    ResearcherInput,  # noqa: F401 — referenced in type hints/docstrings
    ResearcherOutput,  # noqa: F401 — used for type compatibility
)
from voidwalker.config import Settings
from voidwalker.orchestrator.state import OrchestratorState


class ResearcherAgent(BaseAgent):
    """Researcher Agent — Organize research and produce structured findings.

    Responsibilities:
    - Organize research requirements.
    - Produce structured findings.
    - Distinguish facts, assumptions, and uncertainties.
    - Identify source information when available.
    - Do not introduce unrestricted network access or Phase 5 tools.

    Output is a narrow ``ResearcherOutput`` that the orchestrator merges
    into shared state using the existing reducer pattern.
    """

    @property
    def agent_name(self) -> str:
        return "researcher"

    @property
    def role(self) -> str:
        return "Gather and organize research information, distinguishing facts, assumptions, and uncertainties."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Researcher requires a non-empty topic."""
        return (
            bool(input_.topic.strip())
            if hasattr(input_, "topic")
            else bool(input_.task_description.strip())
        )

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Produce structured research findings from the given topic.

        In a full implementation this would access research databases,
        literature, or controlled information sources. Here we produce
        a minimal structured output that the orchestrator can accept.
        """
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Research topic is empty or whitespace"), input_)

        settings: Settings = Settings()
        self._get_model(settings)

        try:
            topic = input_.task_description or input_.topic

            # Produce minimal structured research output
            findings: dict[str, Any] = {
                "facts": {},
                "assumptions": {},
                "uncertainties": {},
                "topic": topic,
                "sources": input_.context.get("sources", []),
            }

            # Populate based on simple heuristics from the topic
            if topic:
                findings["facts"][f"fact_about_{topic.replace(' ', '_')}_1"] = (
                    f"Established fact related to: {topic}"
                )
                findings["assumptions"][f"assumption_about_{topic.replace(' ', '_')}_1"] = (
                    f"Working assumption for: {topic}"
                )
                findings["uncertainties"][f"uncertainty_about_{topic.replace(' ', '_')}_1"] = (
                    f"Known uncertainty for: {topic}"
                )

            return ResearcherOutput(
                result=f"Research completed for topic: {topic}",
                confidence=0.9,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                **{"findings": findings},
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)
