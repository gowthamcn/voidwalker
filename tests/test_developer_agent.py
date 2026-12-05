"""Developer Agent tests.

Verifies the Developer Agent's code generation with workspace restrictions.
"""

from __future__ import annotations

import pytest

from voidwalker.agents import get_developer_agent
from voidwalker.agents.schemas import DeveloperInput, DeveloperOutput


class TestDeveloperAgent:
    """Tests for Developer Agent."""

    def test_agent_initialization(self):
        """Developer Agent initializes correctly."""
        agent = get_developer_agent()
        assert agent.agent_name == "developer"
        assert (
            agent.role
            == "Generate implementation content and proposed file changes with workspace restrictions."
        )

    def test_agent_validates_input(self):
        """Developer Agent validates input."""
        agent = get_developer_agent()

        # Valid input
        valid_input = DeveloperInput(
            task_description="Generate code",
            specification="Generate a Python function",
            language="python",
        )
        assert agent.validate_input(valid_input) is True

        # Missing specification
        missing_input = DeveloperInput(
            task_description="Generate code",
            specification="",
            language="python",
        )
        assert agent.validate_input(missing_input) is False

    def test_agent_requires_approval(self):
        """Developer Agent requires approval."""
        agent = get_developer_agent()

        input_ = DeveloperInput(
            task_description="Generate code",
            specification="Generate a Python function",
            language="python",
        )

        output = agent.execute(input_, {})

        assert output.agent_name == "developer"
        assert output.requires_approval is True
        assert output.approval_reason is not None
        "Developer code generation requires human review" in output.approval_reason
