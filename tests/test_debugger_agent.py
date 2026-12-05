"""Debugger Agent tests.

Verifies the Debugger Agent's error analysis and root cause identification.
"""

from __future__ import annotations

import pytest

from voidwalker.agents import get_debugger_agent
from voidwalker.agents.schemas import DebuggerInput, DebuggerOutput


class TestDebuggerAgent:
    """Tests for Debugger Agent."""

    def test_agent_initialization(self):
        """Debugger Agent initializes correctly."""
        agent = get_debugger_agent()
        assert agent.agent_name == "debugger"
        assert (
            agent.role
            == "Analyze errors and stack traces; identify root causes and recommend fixes."
        )

    def test_agent_validates_input(self):
        """Debugger Agent validates input."""
        agent = get_debugger_agent()

        # Valid input with error trace
        valid_input = DebuggerInput(
            task_description="test",
            error_trace="TimeoutError: Operation timed out after 30 seconds",
            state_history={"step_1": "started"},
            components={"network": "", "database": ""},
        )
        assert agent.validate_input(valid_input) is True

        # Empty error trace
        empty_input = DebuggerInput(task_description="test", error_trace="")
        assert agent.validate_input(empty_input) is False

    def test_agent_execution(self):
        """Debugger Agent executes and produces debugging output."""
        agent = get_debugger_agent()

        input_ = DebuggerInput(
            task_description="test",
            error_trace="ConnectionError: Connection refused",
        )

        output = agent.execute(input_, {})

        assert output.agent_name == "debugger"
        assert output.confidence > 0
        assert output.result is not None
        # The result contains information about the error analysis
        assert output.result is not None
