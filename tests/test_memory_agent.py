"""Memory Agent tests.

Verifies the Memory Agent's read-only access to workflow context.
"""

from __future__ import annotations

import pytest

from voidwalker.agents import get_memory_agent
from voidwalker.agents.schemas import MemoryInput, MemoryOutput


class TestMemoryAgent:
    """Tests for Memory Agent."""

    def test_agent_initialization(self):
        """Memory Agent initializes correctly."""
        agent = get_memory_agent()
        assert agent.agent_name == "memory"
        assert agent.role == "Provide read-only access to workflow context and prior information."

    def test_agent_validates_input(self):
        """Memory Agent validates input."""
        agent = get_memory_agent()

        # Valid input with context_key
        valid_input = MemoryInput(
            task_description="test",
            context_key="task_id",
            retrieve_prior=False,
        )
        assert agent.validate_input(valid_input) is True

        # Valid input with retrieve_prior=True
        valid_input2 = MemoryInput(
            task_description="test",
            context_key=None,
            retrieve_prior=True,
        )
        assert agent.validate_input(valid_input2) is True

        # No context key and no retrieve flag - input is not valid per MemoryAgent logic
        valid_input3 = MemoryInput(task_description="test")
        assert agent.validate_input(valid_input3) is False

    def test_agent_execution_read_only(self):
        """Memory Agent executes in read-only mode."""
        agent = get_memory_agent()

        # With context_key
        input_ = MemoryInput(
            task_description="test",
            context_key="task_id",
        )

        output = agent.execute(
            input_, {"task_id": "t1", "original_task": "original", "task_status": "completed"}
        )

        assert output.agent_name == "memory"
        assert output.confidence > 0
        assert output.result is not None
        assert "task_id" in output.result or "t1" in output.result

    def test_agent_execute_retrieve_prior(self):
        """Memory Agent executes with retrieve_prior flag."""
        agent = get_memory_agent()

        input_ = MemoryInput(
            task_description="test",
            retrieve_prior=True,
        )

        output = agent.execute(input_, {"task_id": "t1", "original_task": "original"})

        assert output.agent_name == "memory"
        assert output.confidence > 0
        assert output.result is not None
