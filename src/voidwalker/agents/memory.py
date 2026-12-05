"""Memory Agent — Read-only access to workflow context.

The Memory Agent provides read-only access to context explicitly supplied
in the current workflow. It summarizes relevant prior workflow information
available in state. It does not introduce persistent memory, vector
databases, embeddings, or RAG. It does not invent unavailable historical
context.

All output flows through the existing LangGraph state reducers. This
agent is read-only — it never writes to shared state.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from pydantic import Field  # noqa: F401 — used via string annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.schemas import (
    MemoryInput,  # noqa: F401
    MemoryOutput,  # noqa: F401
)
from voidwalker.orchestrator.state import OrchestratorState


class MemoryAgent(BaseAgent):
    """Memory Agent — Read-only access to workflow context.

    Responsibilities:
    - Provide read-only access to context explicitly supplied in the
      current workflow.
    - Summarize relevant prior workflow information available in state.
    - Do not introduce persistent memory, vector databases, embeddings,
      or RAG.
    - Do not invent unavailable historical context.

    This agent never writes to shared state. All output is narrow and
    consumed by the orchestrator through the existing reducer pattern.
    """

    @property
    def agent_name(self) -> str:
        return "memory"

    @property
    def role(self) -> str:
        return "Provide read-only access to workflow context and prior information."

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Memory agent input is always valid if a context key or retrieve flag is set."""
        has_key = input_.context_key is not None
        has_retrieve = input_.retrieve_prior
        return has_key or has_retrieve

    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Provide read-only access to workflow context and prior info."""
        if not self.validate_input(input_):
            return self.handle_error(
                ValueError("Memory agent requires a context_key or retrieve_prior=True"), input_
            )

        # Read from the shared orchestrator state — never write
        # Gather available prior information from the state
        prior_info: dict[str, Any] = {
            "task_id": state.get("task_id"),
            "original_task": state.get("original_task"),
            "current_status": state.get("task_status"),
            "has_execution_plan": state.get("execution_plan") is not None,
            "completed_subtasks": list(state.get("execution_results", {}).keys()),
            "errors": list(state.get("errors", [])),
        }

        # Summarize based on what's available
        context_parts: list[str] = []
        if prior_info["task_id"]:
            context_parts.append(f"Task ID: {prior_info['task_id']}")
        if prior_info["original_task"]:
            context_parts.append(
                f"Original task: {prior_info['original_task'][:80]}{'...' if len(prior_info['original_task']) > 80 else ''}"
            )
        if prior_info["current_status"]:
            context_parts.append(f"Current status: {prior_info['current_status']}")
        if prior_info["completed_subtasks"]:
            context_parts.append(f"Completed {len(prior_info['completed_subtasks'])} subtask(s)")
        if prior_info["errors"]:
            context_parts.append(f"{len(prior_info['errors'])} error(s) recorded")

        context_summary = (
            " | ".join(context_parts) if context_parts else "No contextual information available."
        )

        # If retrieve_prior is True, include more detail
        prior_detail: dict[str, Any] | None = None
        if input_.retrieve_prior:
            prior_detail = {
                "task_id": state.get("task_id"),
                "original_task": state.get("original_task"),
                "task_status": state.get("task_status"),
                "execution_plan_exists": state.get("execution_plan") is not None,
                "execution_results_count": len(state.get("execution_results", {})),
                "error_count": len(state.get("errors", [])),
            }

        return MemoryOutput(
            result=f"Memory query complete: {context_summary}",
            confidence=0.95,
            requires_approval=False,
            approval_reason=None,
            agent_name=self.agent_name,
            subtask_id=input_.subtask_id,
            **{
                "context_summary": context_summary,
                "prior_info": prior_detail,
            },
        )

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output."""
        return super().handle_error(error, input_)
