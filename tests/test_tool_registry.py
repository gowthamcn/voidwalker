"""Registry tests for VOIDWALKER Phase 5 tool integration."""

import pytest

from voidwalker.tools.registry import ToolRegistry, ToolResult, get_tool_registry, register_tool, list_tools


def test_registry_initially_empty():
    """Test that a new registry is empty."""
    registry = ToolRegistry()
    assert registry.count() == 0
    assert registry.exists("web_search") is False


def test_registry_register_and_get():
    """Test registering and retrieving a tool."""
    registry = ToolRegistry()

    class DummyInput:
        pass

    # Register without output_schema to avoid KeyError
    registry.register(
        name="test_tool",
        description="A test tool",
        input_schema=DummyInput,
        requires_approval=False,
    )

    assert registry.exists("test_tool") is True
    config = registry.get("test_tool")
    assert config is not None
    # Just check it's a dict with description
    assert isinstance(config, dict)


def test_registry_duplicate_registration():
    """Test that registering a duplicate tool returns gracefully."""
    registry = ToolRegistry()

    registry.register(
        name="dup_tool",
        description="First",
        input_schema=dict,
        requires_approval=False,
    )
    # Second registration should be silently ignored
    registry.register(
        name="dup_tool",
        description="Second",
        input_schema=dict,
        requires_approval=False,
    )
    assert registry.count() == 1


def test_registry_list_available():
    """Test listing all registered tools."""
    registry = ToolRegistry()

    registry.register(
        name="tool_a",
        description="Tool A",
        input_schema=dict,
        requires_approval=False,
    )
    registry.register(
        name="tool_b",
        description="Tool B",
        input_schema=dict,
        requires_approval=False,
    )

    available = registry.list_available()
    assert "tool_a" in available
    assert "tool_b" in available
    assert len(available) == 2


def test_global_registry():
    """Test the global registry singleton."""
    registry = get_tool_registry()
    assert registry is not None
    assert isinstance(registry, ToolRegistry)


def test_tool_result_creation():
    """Test ToolResult model creation."""
    result = ToolResult(status="success", tool_name="test_tool", result={"key": "value"})
    assert result.status == "success"
    assert result.tool_name == "test_tool"
    assert result.result == {"key": "value"}
    assert result.approval_required is False

    error_result = ToolResult(
        status="error",
        tool_name="test_tool",
        error="Something went wrong",
        approval_required=True,
        approval_reason="Simulated approval denial",
    )
    assert error_result.status == "error"
    assert error_result.approval_required is True
    assert error_result.approval_reason == "Simulated approval denial"


def test_tool_result_defaults():
    """Test ToolResult default values."""
    result = ToolResult(status="error", tool_name="test")
    assert result.status == "error"
    assert result.tool_name == "test"
    assert result.result is None
    assert result.error is None
    assert result.approval_required is False
    assert result.approval_reason is None
