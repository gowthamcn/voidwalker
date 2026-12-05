"""Planner Agent tests.

Verifies the Planner Agent's task decomposition behavior using mocked models.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from voidwalker.agents import get_planner_agent
from voidwalker.agents.schemas import PlannerAgentInput, PlannerAgentOutput
from voidwalker.orchestrator.state import OrchestratorState


class TestPlannerAgent:
    """Tests for Planner Agent."""

    def test_agent_initialization(self):
        """Planner Agent initializes correctly."""
        agent = get_planner_agent()
        assert agent.agent_name == "planner"
        assert (
            agent.role
            == "Decompose complex tasks into structured subtasks with dependencies and priorities."
        )

    def test_agent_validates_input(self):
        """Planner Agent validates input."""
        agent = get_planner_agent()

        # Valid input
        valid_input = PlannerAgentInput(
            task_description="Write a Python function",
            complexity="high",
            requirements={"key": "value"},
        )
        assert agent.validate_input(valid_input) is True

        # Empty description
        empty_input = PlannerAgentInput(task_description="")
        assert agent.validate_input(empty_input) is False

    def test_agent_execution_with_mocked_model(self):
        """Planner Agent executes with mocked model."""
        agent = get_planner_agent()

        # Mock both _get_model and _call_planner to simulate the planner pipeline
        with patch.object(agent, "_get_model") as mock_get_model:
            with patch.object(agent, "_call_planner") as mock_call_planner:
                # Configure the model mock
                mock_model = MagicMock()
                # The invoke method should return a string representation of the plan
                mock_plan_dict = {
                    "subtask_1": {
                        "description": "Write a Python function",
                        "depends_on": [],
                        "parallel_eligible": True,
                        "estimated_complexity": "high",
                    }
                }
                mock_model.invoke.return_value = str(mock_plan_dict)
                mock_get_model.return_value = mock_model

                # Configure _call_planner to return the plan dict
                def call_planner_side_effect(task_description, input_, settings):
                    return mock_plan_dict

                mock_call_planner.side_effect = call_planner_side_effect

                input_ = PlannerAgentInput(task_description="Write a Python function")
                state: OrchestratorState = {}

                output = agent.execute(input_, state)

                assert output.agent_name == "planner"
                assert output.confidence > 0
                assert output.subtasks is not None
                assert output.result is not None

    def test_agent_handles_empty_task(self):
        """Planner Agent handles empty task description."""
        agent = get_planner_agent()

        empty_input = PlannerAgentInput(task_description="")
        output = agent.execute(empty_input, {})

        assert output.confidence == 0.0
        assert output.requires_approval is False
