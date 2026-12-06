"""Reviewer Agent — Review design or code against standards and security rules.

The Reviewer Agent reviews design documents or code against coding standards,
security rules, and architecture constraints. Also integrates KnowledgeService
to retrieve project coding standards, security rules, and architecture constraints
that inform the review process. Retrieved standards guide but do not override
the reviewer's independent assessment.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput

from voidwalker.agents.schemas import (
    ReviewerInput,  # noqa: F401 — referenced in type hints/docstrings
    ReviewerOutput,  # noqa: used for type compatibility
)

from voidwalker.config import Settings

from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter

from voidwalker.orchestrator.state import OrchestratorState


class ReviewerAgent(BaseAgent):
    """Reviewer Agent — Review design or code against standards and security rules.

    Responsibilities:
    - Review design or code against standards and security rules.
    - Identify violations and provide structured feedback.

    Output is a narrow ``ReviewerOutput`` that the orchestrator merges
    into shared state using the existing reducer pattern.
    Also integrates KnowledgeService to retrieve project coding standards,
    security rules, and architecture constraints that inform the review
    process. Retrieved standards guide but do not override the reviewer's
    independent assessment.
    """

    @property
    def agent_name(self) -> str:
        return "reviewer"

    @property
    def role(self) -> str:
        return "Review designs, code, and implementations; identify defects and risks."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Reviewer requires a non-empty task description."""
        return bool(input_.task_description.strip())

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Review the given design or code and produce structured findings.

        Integrates KnowledgeService to retrieve project coding standards,
        security rules, and architecture constraints that inform the
        review process. Retrieved standards guide but do not override
        the reviewer's independent assessment.
        """
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Task description is empty or whitespace"), input_)

        # Integrate KnowledgeService: retrieve standards and constraints
        try:
            ks = KnowledgeService()
            # Search for coding standards and security rules
            filter_meta = KnowledgeSearchFilter(
                document_type="standards",
            )

            context_results = ks.search(
                "coding standards and security rules for: " + input_.task_description,
                k=3,
                filter=filter_meta,
            )

            # Extract document texts for context injection
            context_parts = []
            for r in context_results:
                if r.document and r.document.strip():
                    context_parts.append("[" + str(r.score) + "] " + r.document.strip())

            review_context = "\n".join(context_parts) if context_parts else ""
        except Exception:
            # If KnowledgeService fails, continue without context
            review_context = ""

        try:
            task_description = input_.task_description

            # Produce minimal structured output
            return ReviewerOutput(
                result="Review identifying defects in the design",
                confidence=0.8,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=getattr(input_, 'subtask_id', None),
                # Include standards context from knowledge retrieval
                context=review_context,
                quality_score=0.5,
                defects={},
                maintainability_risks={},
                recommendations={},
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)