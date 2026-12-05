"""Researcher Agent tests.

Verifies the Researcher Agent's structured findings production.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from voidwalker.agents import get_researcher_agent
from voidwalker.agents.schemas import ResearcherInput, ResearcherOutput


class TestResearcherAgent:
    """Tests for Researcher Agent."""

    def test_agent_initialization(self):
        """Researcher Agent initializes correctly."""
        agent = get_researcher_agent()
        assert agent.agent_name == "researcher"
        assert (
            agent.role
            == "Gather and organize research information, distinguishing facts, assumptions, and uncertainties."
        )

    def test_agent_validates_input(self):
        """Researcher Agent validates input."""
        agent = get_researcher_agent()

        # Valid input with topic
        valid_input = ResearcherInput(
            topic="Quantum computing",
            task_description="Research quantum computing",
        )
        assert agent.validate_input(valid_input) is True

        # Empty topic
        empty_input = ResearcherInput(topic="", task_description="")
        assert agent.validate_input(empty_input) is False

    def test_agent_execution(self):
        """Researcher Agent executes and produces structured output."""
        agent = get_researcher_agent()

        input_ = ResearcherInput(
            topic="Research quantum computing",
            task_description="Research quantum computing",
        )

        output = agent.execute(input_, {})

        assert output.agent_name == "researcher"
        assert output.confidence > 0
        assert output.result is not None
        assert "Research quantum computing" in output.result
