"""Architect Agent tests.

Verifies the Architect Agent's architecture proposal production.
"""

from __future__ import annotations

import pytest

from voidwalker.agents import get_architect_agent
from voidwalker.agents.base import BaseAgentInput


class TestArchitectAgent:
    """Tests for Architect Agent."""

    def test_agent_initialization(self):
        """Architect Agent initializes correctly."""
        agent = get_architect_agent()
        assert agent.agent_name == "architect"
        assert (
            agent.role
            == "Design system architecture, define components and interfaces, identify risks and trade-offs."
        )

    def test_agent_validates_input(self):
        """Architect Agent validates input (checks non-empty task description)."""
        agent = get_architect_agent()

        # Valid input with task description
        valid_input = BaseAgentInput(task_description="Design a system")
        assert agent.validate_input(valid_input) is True

        # Empty task description
        empty_input = BaseAgentInput(task_description="")
        assert agent.validate_input(empty_input) is False

    def test_agent_execution(self):
        """Architect Agent executes and produces architecture output."""
        agent = get_architect_agent()

        input_ = BaseAgentInput(
            task_description="Design a system",
        )

        output = agent.execute(input_, {})

        assert output.agent_name == "architect"
        assert output.confidence > 0
        assert output.result is not None
        assert "design" in output.result.lower()
