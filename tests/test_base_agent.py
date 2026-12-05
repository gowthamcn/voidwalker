"""BaseAgent and AgentRegistry tests.

Verifies the abstract base class and registry implementation.
"""

from __future__ import annotations

import pytest

from voidwalker.agents.base import AgentRegistry, BaseAgent, BaseAgentInput, BaseAgentOutput


class TestAgent(BaseAgent):
    """Concrete test agent for testing BaseAgent interface."""

    @property
    def agent_name(self) -> str:
        return "test_agent"

    @property
    def role(self) -> str:
        return "Test agent for unit testing."

    def execute(self, input_: BaseAgentInput, state) -> BaseAgentOutput:
        return BaseAgentOutput(
            result="test completed",
            confidence=1.0,
            requires_approval=False,
            approval_reason=None,
            agent_name=self.agent_name,
            subtask_id=input_.subtask_id,
        )


class TestBaseAgent:
    """Tests for BaseAgent abstract class."""

    def test_cannot_instantiate_directly(self):
        """BaseAgent cannot be instantiated directly."""
        with pytest.raises(TypeError):
            BaseAgent()  # type: ignore[abstract]

    def test_concrete_agent_implements_interface(self):
        """Concrete agent must implement agent_name, role, and execute."""
        agent = TestAgent()
        assert agent.agent_name == "test_agent"
        assert agent.role == "Test agent for unit testing."
        assert hasattr(agent, "execute")

    def test_validate_input(self):
        """validate_input checks non-empty task description."""
        agent = TestAgent()

        # Valid input
        valid_input = BaseAgentInput(task_description="Valid task")
        assert agent.validate_input(valid_input) is True

        # Invalid input - empty description
        invalid_input = BaseAgentInput(task_description="")
        assert agent.validate_input(invalid_input) is False

        # Whitespace-only description
        whitespace_input = BaseAgentInput(task_description="   ")
        assert agent.validate_input(whitespace_input) is False

    def test_handle_error(self):
        """handle_error produces valid BaseAgentOutput."""
        agent = TestAgent()
        error = ValueError("Test error")
        input_ = BaseAgentInput(task_description="test")

        result = agent.handle_error(error, input_)
        assert isinstance(result, BaseAgentOutput)
        assert result.confidence == 0.0
        assert result.requires_approval is False
        assert result.agent_name == "test_agent"


class TestAgentRegistry:
    """Tests for AgentRegistry class."""

    def test_register_and_get(self):
        """Register and retrieve an agent."""
        registry = AgentRegistry()
        agent = TestAgent()
        registry.register(agent)
        retrieved = registry.get("test_agent")
        assert retrieved is agent

    def test_duplicate_registration_rejected(self):
        """Duplicate registration raises ValueError."""
        registry = AgentRegistry()
        agent = TestAgent()
        registry.register(agent)
        with pytest.raises(ValueError, match="already registered"):
            registry.register(agent)

    def test_unknown_agent_lookup(self):
        """Unknown agent lookup raises KeyError."""
        registry = AgentRegistry()
        with pytest.raises(KeyError, match="Unknown agent"):
            registry.get("nonexistent")

    def test_exists(self):
        """exists checks if agent is registered."""
        registry = AgentRegistry()
        agent = TestAgent()
        assert registry.exists("test_agent") is False
        registry.register(agent)
        assert registry.exists("test_agent") is True

    def test_list_available(self):
        """list_available returns agent name to role mapping."""
        registry = AgentRegistry()

        # Register two agents with different names by subclassing
        class AgentOne(TestAgent):
            @property
            def agent_name(self) -> str:
                return "agent_one"

        class AgentTwo(TestAgent):
            @property
            def agent_name(self) -> str:
                return "agent_two"

        registry.register(AgentOne())
        registry.register(AgentTwo())
        available = registry.list_available()
        assert "agent_one" in available
        assert "agent_two" in available
        assert len(available) == 2

    def test_names(self):
        """names returns sorted list of registered agent names."""
        registry = AgentRegistry()

        class AgentOne(TestAgent):
            @property
            def agent_name(self) -> str:
                return "agent_one"

        class AgentTwo(TestAgent):
            @property
            def agent_name(self) -> str:
                return "agent_two"

        registry.register(AgentOne())
        registry.register(AgentTwo())
        name_list = registry.names()
        assert name_list == ["agent_one", "agent_two"]
