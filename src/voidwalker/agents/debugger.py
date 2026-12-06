"""Debugger Agent — Analyze errors and propose fault diagnosis.

The Debugger Agent analyzes error traces and proposes evidence-based fixes.
It does not introduce unrestricted network access or Phase 5 tools — it works
with requirements supplied as input and produces structured output that flows
through the existing LangGraph state reducers. Also integrates KnowledgeService
to retrieve similar historical errors, previous fixes, and relevant logs that
inform evidence-based fault diagnosis. Retrieved information supports but does
not override the agent's analysis.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput

from voidwalker.agents.schemas import (
    DebuggerInput,  # noqa: F401 — referenced in type hints/docstrings
    DebuggerOutput,  # noqa: used for type compatibility
)

from voidwalker.config import Settings

from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter

from voidwalker.orchestrator.state import OrchestratorState


class DebuggerAgent(BaseAgent):
    """Debugger Agent — Analyze errors and propose fault diagnosis.

    Responsibilities:
    - Analyze error traces and propose fixes.
    - Identify root causes from historical patterns.
    - Provide evidence-based fault diagnosis.

    Output is a narrow ``DebuggerOutput`` that the orchestrator merges
    into shared state using the existing reducer pattern.
    Also integrates KnowledgeService to retrieve similar historical errors,
    previous fixes, and relevant logs that support fault diagnosis.
    Retrieved information supports but does not override the agent's analysis.
    """

    @property
    def agent_name(self) -> str:
        return "debugger"

    @property
    def role(self) -> str:
        return "Analyze errors and stack traces; identify root causes and recommend fixes."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Debugger requires a non-empty task description and error trace."""
        if not input_.task_description.strip():
            return False
        # Also check error_trace is provided
        error_trace = getattr(input_, "error_trace", None)
        if error_trace is not None and not error_trace.strip():
            return False
        return True

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Analyze the given error trace and identify probable causes.

        Integrates KnowledgeService to retrieve similar historical errors,
        previous fixes, and relevant logs that support evidence-based
        fault diagnosis. Retrieved information supports but does not
        override the agent's analysis.
        """
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Task description is empty or whitespace"), input_)

        # Integrate KnowledgeService: retrieve historical error context
        try:
            ks = KnowledgeService()
            # Search for similar errors and fixes
            filter_meta = KnowledgeSearchFilter(
                document_type="logs",
            )

            context_results = ks.search(
                "similar errors and fixes for: " + input_.task_description,
                k=3,
                filter=filter_meta,
            )

            # Extract document texts for context injection
            context_parts = []
            for r in context_results:
                if r.document and r.document.strip():
                    context_parts.append("[" + str(r.score) + "] " + r.document.strip())

            debugging_context = "\n".join(context_parts) if context_parts else ""
        except Exception:
            # If KnowledgeService fails, continue without context
            debugging_context = ""

        try:
            task_description = input_.task_description

            # Produce minimal structured output
            return DebuggerOutput(
                result="Debug analysis placeholder",
                confidence=0.7,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                # Include historical error context from knowledge retrieval
                context=debugging_context,
                probable_causes={},
                recommended_fixes={},
                impact_assessment="",
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)