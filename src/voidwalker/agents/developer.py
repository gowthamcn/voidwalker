"""Developer Agent — Produce implementation code based on task specifications.

The Developer Agent writes code based on task specifications and project
conventions. It does not execute unrestricted generated code. It preserves
workspace boundaries and approval requirements. Also integrates KnowledgeService
to retrieve relevant source documentation and project conventions that inform
code implementation. Retrieved documents provide reference material but do not
override the agent's code generation, which preserves workspace boundaries and
approval requirements.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput

from voidwalker.agents.schemas import (
    DeveloperInput,  # noqa: F401 — referenced in type hints/docstrings
    DeveloperOutput,  # noqa: used for type compatibility
)

from voidwalker.config import Settings

from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter

from voidwalker.orchestrator.state import OrchestratorState


class DeveloperAgent(BaseAgent):
    """Developer Agent — Produce implementation code based on task specifications.

    Responsibilities:
    - Write code based on task specifications.
    - Follow project conventions and project conventions.
    - Preserve workspace boundaries and approval requirements.
    - Do not execute unrestricted generated code.

    Output is a narrow ``DeveloperOutput`` that the orchestrator merges
    into shared state using the existing reducer pattern.
    Also integrates KnowledgeService to retrieve relevant source documentation
    and project conventions that inform code implementation.
    Retrieved documents provide reference material but do not override the
    agent's code generation, which preserves workspace boundaries and approval
    requirements.
    """

    @property
    def agent_name(self) -> str:
        return "developer"

    @property
    def role(self) -> str:
        return "Generate implementation content and proposed file changes with workspace restrictions."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Developer requires a non-empty task description and specification."""
        if not input_.task_description.strip():
            return False
        # Also check specification is provided
        specification = getattr(input_, "specification", None)
        if specification is not None and not specification.strip():
            return False
        return True

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Execute the agent on the given task.

        Integrates KnowledgeService to retrieve relevant source documentation
        and project conventions that inform code implementation.
        Retrieved documents provide reference material but do not override
        the agent's code generation, which preserves workspace boundaries
        and approval requirements.
        """
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Task description is empty or whitespace"), input_)

        # Integrate KnowledgeService: retrieve relevant source documentation
        try:
            ks = KnowledgeService()
            # Search for project conventions and source documentation
            filter_meta = KnowledgeSearchFilter(
                document_type="conventions",
            )

            context_results = ks.search(
                "project conventions and source code for: " + input_.task_description,
                k=3,
                filter=filter_meta,
            )

            # Extract document texts for context injection
            context_parts = []
            for r in context_results:
                if r.document and r.document.strip():
                    context_parts.append("[" + str(r.score) + "] " + r.document.strip())

            development_context = "\n".join(context_parts) if context_parts else ""
        except Exception:
            # If KnowledgeService fails, continue without context
            development_context = ""

        try:
            task_description = input_.task_description

            # Produce minimal structured output
            return DeveloperOutput(
                result="Code generation placeholder",
                confidence=0.8,
                requires_approval=True,
                approval_reason="Generated code requires review and approval.",
                agent_name=self.agent_name,
                subtask_id=input_.subtask_id,
                # Include conventions context from knowledge retrieval
                context=development_context,
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)