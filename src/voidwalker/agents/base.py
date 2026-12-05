"""Base abstraction for all VOIDWALKER specialized agents.

Every specialized agent should inherit from this class and implement
the ``execute`` method. The base class provides consistent error handling,
model access through the Phase 2 factory, and typed input/output schemas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from voidwalker.config import Settings
from voidwalker.orchestrator.planner import create_model
from voidwalker.orchestrator.state import OrchestratorState


class BaseAgentInput(BaseModel):
    """Base input schema for all agents.

    Constructed from validated fragments of the orchestrator state.
    Agents must not reference ``OrchestratorState`` directly.
    """

    task_description: str = Field(..., description="The original user task description.")
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional contextual information from the workflow.",
    )
    subtask_id: str | None = Field(
        default=None,
        description="Optional subtask ID if the agent operates on a subtask.",
    )


class BaseAgentOutput(BaseModel):
    """Base output schema for all agents.

    Agents return narrowly scoped state updates rather than mutating
    the full orchestrator state directly.
    """

    result: str = Field(..., description="The agent's result text.")
    confidence: float = Field(default=1.0, ge=0.0, le=2.0, description="Confidence score.")
    requires_approval: bool = Field(
        default=False,
        description="Whether this action requires human approval.",
    )
    approval_reason: str | None = Field(
        default=None,
        description="Reason for approval requirement, if any.",
    )
    agent_name: str = Field(..., description="Identifier of the agent that produced this output.")
    subtask_id: str | None = Field(
        default=None,
        description="Subtask ID associated with this result.",
    )


class AgentStatus(BaseModel):
    """Execution status returned by an agent."""

    agent_name: str = Field(..., description="Name of the agent.")
    status: str = Field(..., description="One of: running, completed, failed, approved, rejected.")
    result: BaseAgentOutput | None = Field(
        default=None,
        description="Agent output if status is completed or approved.",
    )
    error: str | None = Field(
        default=None,
        description="Error message if status is failed or rejected.",
    )
    execution_time_ms: float | None = Field(
        default=None,
        description="Execution duration in milliseconds, if known.",
    )


class BaseAgent(ABC):
    """Abstract base class for all VOIDWALKER specialized agents.

    Subclasses must implement:
    - ``agent_name`` (property or class attribute)
    - ``role`` (property or class attribute)
    - ``execute`` (abstract method)

    The base class provides:
    - Model access via ``create_model(settings)``
    - Consistent input/output schemas
    - Standardized error handling
    - Status reporting
    """

    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Unique identifier for this agent."""
        ...

    @property
    @abstractmethod
    def role(self) -> str:
        """Human-readable description of this agent's responsibilities."""
        ...

    @abstractmethod
    def execute(self, input_: BaseAgentInput, state: OrchestratorState) -> BaseAgentOutput:
        """Execute the agent on the given task and workflow state.

        Returns a ``BaseAgentOutput`` containing the result. The caller
        (orchestrator) is responsible for merging the output into shared
        state using the existing reducer pattern.
        """
        ...

    def validate_input(self, input_: BaseAgentInput) -> bool:
        """Validate that the input is sensible for this agent.

        Default implementation checks for non-empty task description.
        Subclasses may override.
        """
        return bool(input_.task_description.strip())

    def handle_error(self, error: Exception, input_: BaseAgentInput) -> BaseAgentOutput:
        """Convert an exception into a typed agent output.

        Subclasses may override for agent-specific error handling.
        """
        return BaseAgentOutput(
            result="",
            confidence=0.0,
            requires_approval=False,
            approval_reason=None,
            agent_name=self.agent_name,
            subtask_id=input_.subtask_id,
        )

    def _get_model(self, settings: Settings):
        """Retrieve the configured model provider via the Phase 2 factory.

        Returns a provider object with ``invoke()`` / ``ainvoke()``.
        """
        return create_model(settings)

    @classmethod
    def from_settings(cls, name: str, role: str, settings: Settings | None = None) -> BaseAgent:
        """Factory method to create an agent instance.

        Args:
            name: Unique agent name.
            role: Human-readable role description.
            settings: Optional settings; loads defaults if ``None``.

        Returns:
            A configured ``BaseAgent`` instance.
        """
        if settings is None:
            from voidwalker.config import get_settings

            settings = get_settings()
        # The concrete agent class typically stores these.
        return cls.__new__(cls)  # minimal; real init sets name/role


class AgentRegistry:
    """Extensible registry for VOIDWALKER specialized agents.

    Supports registration, lookup, duplicate rejection, and clear errors
    for unknown agents. Does not use global mutable state by default;
    inject a ``dict`` or use the concrete ``AgentRegistry`` instance.
    """

    def __init__(self, agents: dict[str, BaseAgent] | None = None):
        self._agents: dict[str, BaseAgent] = agents or {}

    def register(self, agent: BaseAgent) -> None:
        """Register an agent.

        Raises ``ValueError`` if an agent with the same name already exists.
        """
        name = agent.agent_name
        if name in self._agents:
            raise ValueError(f"Agent '{name}' is already registered.")
        self._agents[name] = agent

    def get(self, name: str) -> BaseAgent:
        """Retrieve an agent by name.

        Raises ``KeyError`` if the agent is not registered.
        """
        if name not in self._agents:
            raise KeyError(
                f"Unknown agent: '{name}'. Registered agents: {list(self._agents.keys())}"
            )
        return self._agents[name]

    def exists(self, name: str) -> bool:
        """Check whether an agent is registered."""
        return name in self._agents

    def list_available(self) -> dict[str, str]:
        """Return a mapping of agent name → role for all registered agents."""
        return {name: agent.role for name, agent in self._agents.items()}

    def names(self) -> list[str]:
        """Return a sorted list of registered agent names."""
        return sorted(self._agents.keys())
