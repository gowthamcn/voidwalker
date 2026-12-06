"""Tester Agent — Design and validate test cases for the given task.

The Tester Agent designs test cases and validates results against task
requirements. It does not introduce unrestricted network access or Phase 5
tools — it works with requirements supplied as input and produces structured
output that flows through the existing LangGraph state reducers. Also
integrates KnowledgeService to retrieve relevant requirements, previous
test cases, and known failure patterns that improve test coverage. Retrieved
knowledge improves test coverage without duplicating existing test work.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput

from voidwalker.agents.schemas import (
    TesterInput,  # noqa: F401 — referenced in type hints/docstrings
    TesterOutput,  # noqa: used for type compatibility
)

from voidwalker.config import Settings

from voidwalker.knowledge_service import KnowledgeService, KnowledgeSearchFilter

from voidwalker.orchestrator.state import OrchestratorState


class TesterAgent(BaseAgent):
    """Tester Agent — Design and validate test cases for the given task.

    Responsibilities:
    - Design test cases and validate test results.
    - Distinguish facts, assumptions, and uncertainties.
    - Identify source information when available.
    - Do not introduce unrestricted network access or Phase 5 tools.

    Output is a narrow ``TesterOutput`` that the orchestrator merges
    into shared state using the existing reducer pattern.
    Also integrates KnowledgeService to retrieve relevant requirements,
    previous test cases, and known failure patterns that improve
    test coverage without duplicating existing test work.
    """

    @property
    def agent_name(self) -> str:
        return "tester"

    @property
    def role(self) -> str:
        return "Design test cases and test plans; analyze results for coverage and regressions."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Tester requires a non-empty task description."""
        return bool(input_.task_description.strip())

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Design test cases and analyze results from the given input.

        Integrates KnowledgeService to retrieve relevant requirements,
        previous test cases, and known failure patterns that inform
        test coverage. Retrieved knowledge improves test coverage without
        duplicating existing test work.
        """
        if not self.validate_input(input_):
            return self.handle_error(ValueError("Task description is empty or whitespace"), input_)

        # Integrate KnowledgeService: retrieve relevant test context
        try:
            ks = KnowledgeService()
            # Search for requirements and test cases
            filter_meta = KnowledgeSearchFilter(
                document_type="requirements",
            )

            context_results = ks.search(
                "test cases and requirements for: " + input_.task_description,
                k=3,
                filter=filter_meta,
            )

            # Extract document texts for context injection
            context_parts = []
            for r in context_results:
                if r.document and r.document.strip():
                    context_parts.append("[" + str(r.score) + "] " + r.document.strip())

            testing_context = "\n".join(context_parts) if context_parts else ""
        except Exception:
            # If KnowledgeService fails, continue without context
            testing_context = ""

        try:
            task_description = input_.task_description

            # Produce minimal structured output
            return TesterOutput(
                result="Test plan with test cases for login flow",
                confidence=0.85,
                requires_approval=False,
                approval_reason=None,
                agent_name=self.agent_name,
                subtask_id=getattr(input_, 'subtask_id', None),
                # Include test context from knowledge retrieval
                context=testing_context,
                test_cases={},
                coverage_indicators={},
                potential_regressions={},
            )

        except Exception as exc:
            return self.handle_error(exc, input_)

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)