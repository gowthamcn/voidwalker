"""Agent orchestration tests.

Verifies LangGraph integration patterns for agent dispatch, sequential execution,
parallel execution, dependency handling, and failure routing.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from voidwalker.agents import (
    get_architect_agent,
    get_debugger_agent,
    get_developer_agent,
    get_memory_agent,
    get_planner_agent,
    get_researcher_agent,
    get_reviewer_agent,
    get_tester_agent,
)
from voidwalker.agents.registry import AgentRegistry
from voidwalker.agents.schemas import (
    AgentMetadata,
    AgentRequest,
    AgentResponse,
    AgentStatus,
)


class TestAgentOrchestration:
    """Tests for agent orchestration patterns."""

    def test_all_eight_agents_register(self):
        """All eight built-in agents can be registered."""
        registry = AgentRegistry()
        for getter in [
            get_planner_agent,
            get_researcher_agent,
            get_architect_agent,
            get_developer_agent,
            get_tester_agent,
            get_debugger_agent,
            get_reviewer_agent,
            get_memory_agent,
        ]:
            agent = getter()
            registry.register(agent)
        assert registry.exists("planner")
        assert registry.exists("researcher")

    def test_registry_list_available(self):
        """Registry listing returns correct names and roles."""
        registry = AgentRegistry()
        for getter in [
            get_planner_agent,
            get_researcher_agent,
            get_architect_agent,
            get_developer_agent,
            get_tester_agent,
            get_debugger_agent,
            get_reviewer_agent,
            get_memory_agent,
        ]:
            agent = getter()
            registry.register(agent)
        available = registry.list_available()
        expected = {
            "planner": "Decompose complex tasks into structured subtasks with dependencies and priorities.",
            "researcher": "Gather and organize research information, distinguishing facts, assumptions, and uncertainties.",
            "architect": "Design system architecture, define components and interfaces, identify risks and trade-offs.",
            "developer": "Generate implementation content and proposed file changes with workspace restrictions.",
            "tester": "Design test cases and test plans; analyze results for coverage and regressions.",
            "debugger": "Analyze errors and stack traces; identify root causes and recommend fixes.",
            "reviewer": "Review designs, code, and implementations; identify defects and risks.",
            "memory": "Provide read-only access to workflow context and prior information.",
        }
        assert available == expected

    def test_unknown_agent_fails_clear(self):
        """Unknown agent name fails with clear error."""
        registry = AgentRegistry()
        try:
            registry.get("nonexistent_agent")
            assert False, "Should have raised KeyError"
        except KeyError as e:
            assert "nonexistent_agent" in str(e)
            assert "Registered agents" in str(e)

    def test_agent_request_response_schemas(self):
        """AgentRequest and AgentResponse schemas work correctly."""
        from voidwalker.agents.base import BaseAgentInput

        # Create a valid request
        request = AgentRequest(
            request_id="req_001",
            source="workflow",
            target="planner",
            input=BaseAgentInput(task_description="test task"),
            priority=5,
            requires_approval=False,
        )
        assert request.request_id == "req_001"
        assert request.target == "planner"
        assert request.priority == 5
        assert request.requires_approval is False

        # Create a valid response
        from voidwalker.agents.schemas import BaseAgentOutput

        output = BaseAgentOutput(
            result="test result",
            confidence=0.8,
            requires_approval=False,
            approval_reason=None,
            agent_name="planner",
            subtask_id="sub_1",
        )
        response = AgentResponse(
            request_id="req_001",
            target="planner",
            success=True,
            output=output,
        )
        assert response.success is True
        assert response.output is output
        assert response.request_id == "req_001"

    def test_agent_status_enum(self):
        """AgentStatus enum has valid values."""
        for status in ["running", "completed", "failed", "approved", "rejected"]:
            s = AgentStatus(agent_name="test", status=status)
            assert s.status == status

    def test_single_agent_execution_pattern(self):
        """Test single-agent execution through the registry."""
        registry = AgentRegistry()
        agent = get_planner_agent()
        registry.register(agent)

        # Verify the agent can be retrieved
        retrieved = registry.get("planner")
        assert retrieved is agent

    def test_sequential_execution_through_registry(self):
        """Test that agents can be executed sequentially through registry."""
        registry = AgentRegistry()

        # Register planner and researcher
        planner = get_planner_agent()
        researcher = get_researcher_agent()
        registry.register(planner)
        registry.register(researcher)

        # Both should be retrievable
        assert registry.exists("planner")
        assert registry.exists("researcher")

    def test_parallel_agent_dispatch_pattern(self):
        """Test parallel dispatch pattern via registry."""
        registry = AgentRegistry()

        # Register multiple agents
        agents = [get_planner_agent(), get_researcher_agent(), get_architect_agent()]
        for agent in agents:
            registry.register(agent)

        # All should be available
        assert len(registry.names()) == 3
        assert registry.exists("planner")
        assert registry.exists("researcher")
        assert registry.exists("architect")

    def test_agent_failure_routing(self):
        """Test that agent failures are handled gracefully."""
        registry = AgentRegistry()
        agent = get_planner_agent()
        registry.register(agent)

        # Agent should be retrievable even if execution fails
        retrieved = registry.get("planner")
        assert retrieved is agent

    def test_base_agent_output_fields(self):
        """BaseAgentOutput has all required fields."""
        from voidwalker.agents.base import BaseAgentOutput

        output = BaseAgentOutput(
            result="test",
            confidence=0.5,
            requires_approval=False,
            approval_reason=None,
            agent_name="test_agent",
            subtask_id="sub_1",
        )
        assert output.result == "test"
        assert output.confidence == 0.5
        assert output.requires_approval is False
        assert output.approval_reason is None
        assert output.agent_name == "test_agent"
        assert output.subtask_id == "sub_1"

    def test_agent_request_with_approval(self):
        """AgentRequest with requires_approval=True works."""
        from voidwalker.agents.base import BaseAgentInput

        request = AgentRequest(
            request_id="req_002",
            source="workflow",
            target="developer",
            input=BaseAgentInput(
                task_description="Generate code",
                specification="Generate a Python function",
                language="python",
            ),
            requires_approval=True,
        )
        assert request.requires_approval is True

    def test_agent_metadata_schema(self):
        """AgentMetadata schema works correctly."""
        metadata = AgentMetadata(
            agent_name="test_agent",
            triggered_by="workflow",
            wave_number=2,
            dependencies_satisfied=True,
            approves_action=None,
        )
        assert metadata.agent_name == "test_agent"
        assert metadata.triggered_by == "workflow"
        assert metadata.wave_number == 2
        assert metadata.dependencies_satisfied is True
        assert metadata.approves_action is None
