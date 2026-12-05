"""Pydantic schema validation tests.

Verifies that all agent input/output schemas validate correctly.

Only tests classes (Test*) with test_* methods are collected by pytest.
Pydantic model classes are referenced by test methods but not collected as tests themselves.
"""

from __future__ import annotations

import pytest
from pydantic_core import ValidationError

from voidwalker.agents.base import BaseAgentInput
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


class TestAgentRequest:
    """Tests for AgentRequest schema."""

    def test_valid_request(self):
        """Valid AgentRequest can be created."""
        request = AgentRequest(
            request_id="req_1",
            source="test",
            target="planner",
            input=BaseAgentInput(task_description="test"),
        )
        assert request.request_id == "req_1"
        assert request.target == "planner"

    def test_missing_request_id(self):
        """Missing request_id raises validation error."""
        with pytest.raises(ValidationError):
            AgentRequest(
                source="test",
                target="planner",
                input=BaseAgentInput(task_description="test"),
            )


class TestAgentResponse:
    """Tests for AgentResponse schema."""

    def test_valid_response(self):
        """Valid AgentResponse can be created."""
        from voidwalker.agents.schemas import BaseAgentOutput

        output = BaseAgentOutput(
            result="test result",
            confidence=0.8,
            requires_approval=False,
            approval_reason=None,
            agent_name="test_agent",
            subtask_id="sub_1",
        )
        response = AgentResponse(
            request_id="req_1",
            target="test_agent",
            success=True,
            output=output,
        )
        assert response.success is True
        assert response.output is output


class TestAgentStatus:
    """Tests for AgentStatus schema."""

    def test_valid_status(self):
        """Valid AgentStatus can be created."""
        from voidwalker.agents.schemas import BaseAgentOutput

        output = BaseAgentOutput(
            result="test result",
            confidence=0.9,
            requires_approval=False,
            approval_reason=None,
            agent_name="test_agent",
            subtask_id="sub_1",
        )
        status = AgentStatus(
            agent_name="test_agent",
            status="completed",
            result=output,
        )
        assert status.agent_name == "test_agent"
        assert status.status == "completed"


class TestAgentMetadata:
    """Tests for AgentMetadata schema."""

    def test_valid_metadata(self):
        """Valid AgentMetadata can be created."""
        metadata = AgentMetadata(
            agent_name="test_agent",
            triggered_by="workflow",
            wave_number=1,
            dependencies_satisfied=True,
        )
        assert metadata.agent_name == "test_agent"
        assert metadata.triggered_by == "workflow"


class TestPlannerAgentInput:
    """Tests for PlannerAgentInput schema."""

    def test_valid_input(self):
        """Valid PlannerAgentInput can be created."""
        input_ = PlannerAgentInput(
            task_description="Plan this task",
            complexity="high",
            requirements={"key": "value"},
        )
        assert input_.task_description == "Plan this task"
        assert input_.complexity == "high"
        assert input_.requirements == {"key": "value"}

    def test_default_complexity(self):
        """Default complexity is 'medium'."""
        input_ = PlannerAgentInput(task_description="test task")
        assert input_.complexity == "medium"

    def test_empty_task_description_is_stored(self):
        """Pydantic stores empty string for required str field."""
        input_ = PlannerAgentInput(task_description="")
        assert input_.task_description == ""


class TestPlannerAgentOutput:
    """Tests for PlannerAgentOutput schema."""


class TestDeveloperInput:
    """Tests for DeveloperInput schema."""

    def test_valid_input(self):
        """Valid DeveloperInput can be created."""
        input_ = DeveloperInput(
            specification="Generate a function",
            language="python",
            workspace="/workspace",
        )
        assert input_.specification == "Generate a function"
        assert input_.language == "python"
        assert input_.workspace == "/workspace"

    def test_default_language(self):
        """Default language is 'python'."""
        input_ = DeveloperInput(specification="test")
        assert input_.language == "python"


class TestDeveloperOutput:
    """Tests for DeveloperOutput schema."""
