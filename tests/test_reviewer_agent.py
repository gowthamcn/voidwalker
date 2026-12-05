"""Reviewer Agent tests.

Verifies the Reviewer Agent's design/code review and defect identification.
"""

from __future__ import annotations

import pytest

from voidwalker.agents import get_reviewer_agent
from voidwalker.agents.base import BaseAgentInput


class TestReviewerAgent:
    """Tests for Reviewer Agent."""

    def test_agent_initialization(self):
        """Reviewer Agent initializes correctly."""
        agent = get_reviewer_agent()
        assert agent.agent_name == "reviewer"
        assert (
            agent.role == "Review designs, code, and implementations; identify defects and risks."
        )

    def test_agent_validates_input(self):
        """Reviewer Agent validates input."""
        agent = get_reviewer_agent()

        # Valid input with design_or_code
        valid_input = BaseAgentInput(
            task_description="Review code",
            context={"design_or_code": "def foo(): pass"},
        )
        assert agent.validate_input(valid_input) is True

        # No design or code
        invalid_input = BaseAgentInput(task_description="")
        assert agent.validate_input(invalid_input) is False

    def test_agent_execution(self):
        """Reviewer Agent executes and produces review output."""
        agent = get_reviewer_agent()

        input_ = BaseAgentInput(
            task_description="Review code",
            context={"design_or_code": "def foo(): pass"},
        )

        output = agent.execute(input_, {})

        assert output.agent_name == "reviewer"
        assert output.confidence > 0
        assert output.result is not None
        assert "defect" in output.result.lower() or "issue" in output.result.lower()
