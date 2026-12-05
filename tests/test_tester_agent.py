"""Tester Agent tests.

Verifies the Tester Agent's test case design and analysis.
"""

from __future__ import annotations

import pytest

from voidwalker.agents import get_tester_agent
from voidwalker.agents.base import BaseAgentInput


class TestTesterAgent:
    """Tests for Tester Agent."""

    def test_agent_initialization(self):
        """Tester Agent initializes correctly."""
        agent = get_tester_agent()
        assert agent.agent_name == "tester"
        assert (
            agent.role
            == "Design test cases and test plans; analyze results for coverage and regressions."
        )

    def test_agent_validates_input(self):
        """Tester Agent validates input."""
        agent = get_tester_agent()

        # Valid input with test plan
        valid_input = BaseAgentInput(task_description="Test the login flow")
        assert agent.validate_input(valid_input) is True

        # No test plan or criteria
        invalid_input = BaseAgentInput(task_description="")
        assert agent.validate_input(invalid_input) is False

    def test_agent_execution(self):
        """Tester Agent executes and produces test output."""
        agent = get_tester_agent()

        input_ = BaseAgentInput(
            task_description="Test the login flow",
        )

        output = agent.execute(input_, {})

        assert output.agent_name == "tester"
        assert output.confidence > 0
        assert output.result is not None
        assert "test case" in output.result.lower()
