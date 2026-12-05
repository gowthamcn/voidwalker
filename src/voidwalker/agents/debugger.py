"""Debugger Agent — Analyze errors and identify root causes.

The Debugger Agent analyzes errors, stack traces, and execution history
supplied as input. It identifies probable root causes and recommends
bounded, testable fixes. It does not autonomously modify files or
execute commands.

All output flows through the existing LangGraph state reducers.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    DebuggerInput,  # noqa: F401
    DebuggerOutput,  # noqa: F401
)
from voidwalker.config import Settings
from voidwalker.orchestrator.state import OrchestratorState


class DebuggerAgent(BaseAgent):
    """Debugger Agent — Analyze errors and identify root causes.

    Responsibilities:
    - Analyze errors, stack traces, and execution history supplied as input.
    - Identify probable root causes.
    - Recommend bounded, testable fixes.
    - Do not autonomously modify files or execute commands.

    Output is a ``DebuggerOutput\" that the orchestrator merges into shared
    state using the existing reducer pattern.
    """

    @property
    def agent_name(self) -> str:
        return "debugger"

    @property
    def role(self) -> str:
        return "Analyze errors and stack traces; identify root causes and recommend fixes."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Debugger requires non-empty error trace."""
        return bool(
            input_.error_trace.strip()
            if hasattr(input_, "error_trace")
            else input_.task_description.strip()
        )

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Analyze the given error trace and identify probable causes."""
        if not self.validate_input(input_):
            return self.handle_error(
                ValueError("Debugger requires an error trace or description"), input_
            )

        settings: Settings = Settings()
        self._get_model(settings)

        try:
            error_description = (
                input_.error_trace if hasattr(input_, "error_trace") else input_.task_description
            )

            # Produce minimal structured debugging output
            probable_causes: dict[str, Any] = {
                "identified_causes": [],
                "likelihood": {},
                "related_components": [],
            }

            # Simple heuristic-based cause identification
            if "timeout" in error_description.lower():
                probable_causes["identified_causes"].append(
                    {"cause": "Operation timeout", "likelihood": "high"}
                )
            if "connection" in error_description.lower() or "network" in error_description.lower():
                probable_causes["identified_causes"].append(
                    {"cause": "Connection or network error", "likelihood": "high"}
                )
            if "memory" in error_description.lower():
                probable_causes["identified_causes"].append(
                    {"cause": "Memory limit exceeded", "likelihood": "medium"}
                )
            if "permission" in error_description.lower() or "auth" in error_description.lower():
                probable_causes["identified_causes"].append(
                    {"cause": "Permission or authentication error", "likelihood": "medium"}
                )

            # If no specific patterns matched, add a generic cause
            if not probable_causes["identified_causes"]:
                probable_causes["identified_causes"].append(
                    {
                        "cause": "General execution error",
                        "likelihood": "medium",
                        "description": "A general error occurred; review full trace.",
                    }
                )

            # Identify related components if provided
            components = input_.context.get("components", []) if input_.context else []
            if components:
                probable_causes["related_components"] = components
            else:
                probable_causes["related_components"].append("Unknown — review full error trace.")

            # Recommend bounded fixes
            recommended_fixes: dict[str, Any] = {
                "fixes": [],
                "priority": "review_full_trace",
            }

            # Add simple fix suggestions based on identified causes
            for cause_info in probable_causes["identified_causes"]:
                cause = cause_info.get("cause", "unknown")
                if cause == "Operation timeout":
                    recommended_fixes["fixes"].append(
                        {"action": "Increase timeout value", "effort": "low"}
                    )
                elif cause == "Connection or network error":
                    recommended_fixes["fixes"].append(
                        {"action": "Check network connectivity and endpoints", "effort": "medium"}
                    )
                elif cause == "Memory limit exceeded":
                    recommended_fixes["fixes"].append(
                        {
                            "action": "Review memory usage and increase limits if needed",
                            "effort": "medium",
                        }
                    )
                elif cause == "Permission or authentication error":
                    recommended_fixes["fixes"].append(
                        {"action": "Verify credentials and permissions", "effort": "low"}
                    )
                else:
                    recommended_fixes["fixes"].append(
                        {
                            "action": "Review full error trace before applying fixes",
                            "effort": "medium",
                        }
                    )

            return DebuggerOutput(
                result=f"Debug analysis complete: {len(probable_causes['identified_causes'])} probable cause(s) identified",
                confidence=0.8,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                **{
                    "probable_causes": probable_causes,
                    "recommended_fixes": recommended_fixes,
                },
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)
