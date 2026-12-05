"""VOIDWALKER Specialized Multi-Agent System.

This package implements eight specialized agents that integrate with the
existing LangGraph orchestrator from Phase 3. All agents follow a common
abstraction and communicate through typed Pydantic schemas.

The eight agents are:
- Planner Agent
- Researcher Agent
- Architect Agent
- Developer Agent
- Tester Agent
- Debugger Agent
- Reviewer Agent
- Memory Agent

To instantiate agents, use the lazy-get functions at the bottom of this
module, or use the ``AgentRegistry``.
"""

from __future__ import annotations

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.agents.registry import AgentRegistry
from voidwalker.agents.schemas import (
    AgentMetadata,
    AgentRequest,
    AgentResponse,
    AgentStatus,
    ArchitectInput,
    ArchitectOutput,
    DebuggerInput,
    DebuggerOutput,
    DeveloperInput,
    DeveloperOutput,
    MemoryInput,
    MemoryOutput,
    PlannerAgentInput,
    PlannerAgentOutput,
    ResearcherInput,
    ResearcherOutput,
    ReviewerInput,
    ReviewerOutput,
    TesterInput,
    TesterOutput,
)

# Aliases for convenience — these are convenience re-exports.
# Prefer using the agent registry or the lazy-get functions below.
BaseAgentInput = BaseAgentInput
BaseAgentOutput = BaseAgentOutput

# Lazy-get functions — these instantiate agents on demand.
# They are placed at the end of the module to avoid circular import issues
# at import time.


def get_planner_agent() -> PlannerAgent:  # noqa: F821
    """Lazily return a PlannerAgent instance."""
    from voidwalker.agents.planner import PlannerAgent  # noqa: F811, PLC0415

    return PlannerAgent()


def get_researcher_agent() -> ResearcherAgent:  # noqa: F821
    """Lazily return a ResearcherAgent instance."""
    from voidwalker.agents.researcher import ResearcherAgent  # noqa: F811, PLC0415

    return ResearcherAgent()


def get_architect_agent() -> ArchitectAgent:  # noqa: F821
    """Lazily return an ArchitectAgent instance."""
    from voidwalker.agents.architect import ArchitectAgent  # noqa: F811, PLC0415

    return ArchitectAgent()


def get_developer_agent() -> DeveloperAgent:  # noqa: F821
    """Lazily return a DeveloperAgent instance."""
    from voidwalker.agents.developer import DeveloperAgent  # noqa: F811, PLC0415

    return DeveloperAgent()


def get_tester_agent() -> TesterAgent:  # noqa: F821
    """Lazily return a TesterAgent instance."""
    from voidwalker.agents.tester import TesterAgent  # noqa: F811, PLC0415

    return TesterAgent()


def get_debugger_agent() -> DebuggerAgent:  # noqa: F821
    """Lazily return a DebuggerAgent instance."""
    from voidwalker.agents.debugger import DebuggerAgent  # noqa: F811, PLC0415

    return DebuggerAgent()


def get_reviewer_agent() -> ReviewerAgent:  # noqa: F821
    """Lazily return a ReviewerAgent instance."""
    from voidwalker.agents.reviewer import ReviewerAgent  # noqa: F811, PLC0415

    return ReviewerAgent()


def get_memory_agent() -> MemoryAgent:  # noqa: F821
    """Lazily return a MemoryAgent instance."""
    from voidwalker.agents.memory import MemoryAgent  # noqa: F811, PLC0415

    return MemoryAgent()


__all__ = [
    "BaseAgent",
    "BaseAgentInput",
    "BaseAgentOutput",
    "AgentRegistry",
    "AgentRequest",
    "AgentResponse",
    "AgentStatus",
    "AgentMetadata",
    "PlannerAgentInput",
    "PlannerAgentOutput",
    "ResearcherInput",
    "ResearcherOutput",
    "ArchitectInput",
    "ArchitectOutput",
    "DeveloperInput",
    "DeveloperOutput",
    "TesterInput",
    "TesterOutput",
    "DebuggerInput",
    "DebuggerOutput",
    "ReviewerInput",
    "ReviewerOutput",
    "MemoryInput",
    "MemoryOutput",
    "get_planner_agent",
    "get_researcher_agent",
    "get_architect_agent",
    "get_developer_agent",
    "get_tester_agent",
    "get_debugger_agent",
    "get_reviewer_agent",
    "get_memory_agent",
]
