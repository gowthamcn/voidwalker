"""Agent registry for the VOIDWALKER specialized multi-agent system.

Supports registering, looking up, and listing specialized agents.
Provides clear errors for unknown or duplicate agent names.
"""

from __future__ import annotations

from typing import Any  # noqa: UP035, F401 — used via string annotations

from voidwalker.agents.base import BaseAgent


class AgentRegistry:
    """Extensible registry for VOIDWALKER specialized agents.

    Supports:
    - Registering an agent (raises ValueError on duplicate).
    - Retrieving an agent by name (raises KeyError if unknown).
    - Checking whether an agent exists.
    - Listing registered agents and their roles.
    """

    def __init__(self, agents: dict[str, BaseAgent] | None = None):
        self._agents: dict[str, BaseAgent] = agents or {}

    def register(self, agent: BaseAgent) -> None:
        """Register an agent.

        Raises ``ValueError`` if an agent with the same name already exists.
        """
        name = agent.agent_name
        if name in self._agents:
            raise ValueError(f"Agent '{name}' is already registered.")  # noqa: TRY003
        self._agents[name] = agent

    def get(self, name: str) -> BaseAgent:
        """Retrieve an agent by name.

        Raises ``KeyError`` if the agent is not registered.
        """
        if name not in self._agents:
            raise KeyError(
                f"Unknown agent: '{name}'. Registered agents: {list(self._agents.keys())}"
            )  # noqa: TRY003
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
