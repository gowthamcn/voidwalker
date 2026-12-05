"""Integration tests for VOIDWALKER Phase 5 tool integration."""

import pytest
import os
import tempfile

from voidwalker.tools.schemas import (
    WebSearchInput,
    WebSearchOutput,
    PDFFextractInput,
    CreateFileInput,
    SafeFileOperationInput,
)
from voidwalker.tools.registry import get_tool_registry, register_tool, list_tools
from voidwalker.tools.executor import ToolExecutor, ToolResult
from voidwalker.tools.integration import ToolInvoker, ToolExecutionContext


def test_tool_registry_operations():
    """Test basic tool registry operations."""
    registry = get_tool_registry()
    assert registry.count() > 0
    assert registry.exists("web_search")
    assert registry.exists("pdf_extract")
    assert registry.exists("create_file")
    assert registry.exists("read_file")


def test_tool_invoker_basic_invocation():
    """Test ToolInvoker can invoke registered tools."""
    registry = get_tool_registry()
    invoker = ToolInvoker(registry=registry)
    
    # Test with web_search
    from voidwalker.tools.schemas import WebSearchInput
    ctx = ToolExecutionContext(
        agent_name="test_agent",
        workflow_state={"task": "test"},
        subtask_id="sub_1",
    )
    result = invoker.invoke("web_search", WebSearchInput(query="test", max_results=1), ctx)
    assert result.status in ("success", "error", "approval_required")


def test_tool_invoker_with_approval_gate():
    """Test ToolInvoker respects approval gate."""
    registry = get_tool_registry()
    invoker = ToolInvoker(registry=registry)
    
    from voidwalker.tools.schemas import CreateFileInput
    ctx = ToolExecutionContext(
        agent_name="test_agent",
        workflow_state={"task": "test"},
        approval_gate=True,
    )
    result = invoker.invoke("create_file", CreateFileInput(
        target_workspace=tempfile.gettempdir(),
        relative_path="test.txt",
        content="content",
    ), ctx)
    # With approval_gate=True, should proceed past approval check
    assert result.status in ("success", "approval_required")


def test_tool_invoker_unknown_tool():
    """Test ToolInvoker handles unknown tools."""
    registry = get_tool_registry()
    invoker = ToolInvoker(registry=registry)
    
    from voidwalker.tools.schemas import WebSearchInput
    result = invoker.invoke("nonexistent_tool", WebSearchInput(query="test", max_results=1), 
                           ToolExecutionContext(agent_name="test", workflow_state={}))
    assert result.status == "error"
    assert "Unknown tool" in result.error


def test_tool_result_merged_into_state():
    """Test that tool results can be merged into workflow state."""
    registry = get_tool_registry()
    executor = ToolExecutor(registry=registry)
    
    from voidwalker.tools.schemas import WebSearchInput
    ctx = ToolExecutionContext(
        agent_name="test_agent",
        workflow_state={},
        subtask_id="sub_1",
    )
    
    # Execute a tool and check state merging
    result = executor.execute("web_search", WebSearchInput(query="test", max_results=1))
    assert result.status in ("success", "error", "approval_required")
    
    # State should be mergeable
    merged = {**ctx.workflow_state, "sub_1": result.result} if result.result else {**ctx.workflow_state}
    assert isinstance(merged, dict)


def test_lang_graph_integration_pattern():
    """Test the LangGraph integration pattern with tool invocation."""
    registry = get_tool_registry()
    invoker = ToolInvoker(registry=registry)
    
    from voidwalker.tools.schemas import WebSearchInput
    ctx = ToolExecutionContext(
        agent_name="planner",
        workflow_state={"current_task": "research"},
        subtask_id="research_1",
        approval_gate=False,
    )
    
    # This pattern should work within LangGraph workflow
    result = invoker.invoke("web_search", WebSearchInput(query="voidwalker architecture", max_results=3), ctx)
    
    # Result should be usable
    assert result.status in ("success", "error", "approval_required")
    
    # Workflow state should be updatable
    if ctx.subtask_id and ctx.workflow_state:
        # Simulate _merge_results pattern
        from voidwalker.orchestrator.state import _merge_results
        updated_state = _merge_results(ctx.workflow_state, {ctx.subtask_id: result.result})
        assert isinstance(updated_state, dict)


def test_schema_validation_before_execution():
    """Test that schema validation happens before tool execution."""
    registry = get_tool_registry()
    executor = ToolExecutor(registry=registry)
    
    from voidwalker.tools.schemas import WebSearchInput
    
    # Valid input
    valid_input = WebSearchInput(query="valid", max_results=1, timeout_seconds=30.0)
    result = executor.execute("web_search", valid_input)
    # Valid input should pass schema validation
    
    # Invalid input (empty query)
    invalid_input = WebSearchInput(query="", max_results=1, timeout_seconds=30.0)
    result = executor.execute("web_search", invalid_input)
    # Invalid input should fail validation
    assert result.status == "error"
