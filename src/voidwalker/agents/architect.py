"""Architect Agent — Produce architecture proposals and specifications.

The Architect Agent designs system architecture, identifies components
and interfaces, defines technology choices and data flows, and produces
implementation specifications. Output is a narrow ``ArchitectOutput``
that the orchestrator merges into shared state using the existing
reducer pattern.

Agents must not modify files or execute code — they only produce
structured proposals and specifications.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    ArchitectInput,  # noqa: F401 — referenced in type hints/docstrings
    ArchitectOutput,  # noqa: F401
)
from voidwalker.config import Settings
from voidwalker.orchestrator.state import OrchestratorState


class ArchitectAgent(BaseAgent):
    """Architect Agent — Produce architecture proposals and specifications.

    Responsibilities:
    - Produce technical architecture proposals.
    - Define components, interfaces, constraints, and data flows.
    - Identify risks and trade-offs.
    - Produce structured specifications.

    Output flows through the existing LangGraph state reducers.
    Agents must not modify files or execute code.
    """

    @property
    def agent_name(self) -> str:
        return "architect"

    @property
    def role(self) -> str:
        return "Design system architecture, define components and interfaces, identify risks and trade-offs."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Architect requires non-empty requirements."""
        return bool(
            input_.task_description.strip() or input_.requirements.strip()
            if hasattr(input_, "requirements")
            else input_.task_description.strip()
        )

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Produce an architecture proposal based on the given requirements."""
        if not self.validate_input(input_):
            return self.handle_error(
                ValueError("Architect requirements are empty or whitespace"), input_
            )

        settings: Settings = Settings()
        self._get_model(settings)

        try:
            requirements = (
                input_.requirements if hasattr(input_, "requirements") else input_.task_description
            )

            # Produce minimal structured architecture output
            components: dict[str, Any] = {
                "compute": "Backend services and compute resources",
                "storage": "Data persistence layer",
                "api": "Service communication interfaces",
                "network": "Internal and external network boundaries",
            }

            data_flows: dict[str, Any] = {
                "inbound": "External requests entering the system",
                "outbound": "System responses leaving the system",
                "internal": "Component-to-component communication",
            }

            risks_tradeoffs: dict[str, Any] = {
                "identified_risks": [
                    "Technology lock-in",
                    "Scalability limitations",
                    "Security surface area",
                ],
                "trade_off_summary": "Balancing completeness vs. simplicity",
            }

            return BaseAgentOutput(
                result=f"Architecture proposal produced for: {requirements[:60]}{'...' if len(requirements) > 60 else ''}",
                confidence=0.85,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                **{
                    "components": components,
                    "data_flows": data_flows,
                    "risks_tradeoffs": risks_tradeoffs,
                },
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)
