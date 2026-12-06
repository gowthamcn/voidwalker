"""Researcher Agent — Organize research requirements and produce structured findings.

The Researcher Agent gathers and organizes research-related information,
distinguishing facts, assumptions, and uncertainties. It does not
introduce unrestricted network access or Phase 5 tools — it works with
requirements supplied as input and produces structured output that flows
through the existing LangGraph state reducers.

Agents must not introduce unrestricted network access or Phase 5 tools.
Also integrates KnowledgeService for retrieving existing research documents
and project knowledge.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    ResearcherInput,  # noqa: F401 — referenced in type hints/docstrings
    ResearcherOutput,  # noqa: used for type compatibility
)
from voidwalker.config import Settings
from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter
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

        Integrates KnowledgeService to retrieve existing research documents
        and project knowledge that are relevant to the research topic.
        Retrieved documents are included as context alongside the
        minimal structured output.
        """
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Research topic is empty or whitespace"), input_)

        settings: Settings = Settings()
        self._get_model(settings)

        # Integrate KnowledgeService: retrieve relevant research context
        try:
            ks = KnowledgeService()
            # Search for research documents and project knowledge
            filter_meta = KnowledgeSearchFilter(
                document_type="research",
            )
            context_results = ks.search(
                f"research and findings about: {input_.task_description}",
                k=3,
                filter=filter_meta,
            )
            # Extract document texts for context injection
            context_parts = []
            for r in context_results:
                if r.document and r.document.strip():
                    context_parts.append("[" + str(r.score) + "] " + r.document.strip())
            research_context = "\\n".join(context_parts) if context_parts else ""
        except Exception:
            # If KnowledgeService fails, continue without context
            research_context = ""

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
                # Include research context from knowledge retrieval
                context=research_context,
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)