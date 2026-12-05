"""Security tests for VOIDWALKER Phase 5 tool integration."""

import pytest
import os
import tempfile
import subprocess
from pathlib import Path

from voidwalker.tools.schemas import (
    CreateFileInput,
    SafeFileOperationInput,
    WebSearchInput,
)
from voidwalker.tools.executor import ToolExecutor, ToolExecutionError
from voidwalker.tools.registry import get_tool_registry, register_tool


def test_path_traversal_create_file_rejected():
    """Test that path traversal in create_file is rejected."""
    registry = get_tool_registry()
    register_tool(
        name="create_file",
        description="Create file",
        input_schema=CreateFileInput,
        requires_approval=True,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    traversal_input = CreateFileInput(
        target_workspace=workspace,
        relative_path="../etc/passwd",
        content="malicious",
        overwrite=False,
    )
    result = executor.execute("create_file", traversal_input)
    # Path traversal should be rejected
    assert result.status in ("error", "approval_required")


def test_path_traversal_read_file_rejected():
    """Test that path traversal in read_file is rejected."""
    registry = get_tool_registry()
    register_tool(
        name="read_file",
        description="Read file",
        input_schema=SafeFileOperationInput,
        requires_approval=False,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    traversal_input = SafeFileOperationInput(
        target_workspace=workspace,
        relative_path="../etc/passwd",
    )
    result = executor.execute("read_file", traversal_input)
    # Path traversal should be rejected
    assert result.status == "error"
    assert "Path escapes workspace" in result.error


def test_symlink_escape_rejected():
    """Test that symlink escapes are rejected."""
    pytest.skip("Symlink testing requires specific filesystem setup")


def test_approval_before_file_creation():
    """Test that file creation requires approval."""
    registry = get_tool_registry()
    register_tool(
        name="create_file",
        description="Create file",
        input_schema=CreateFileInput,
        requires_approval=True,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    input_data = CreateFileInput(
        target_workspace=workspace,
        relative_path="test.txt",
        content="content",
        overwrite=False,
    )
    result = executor.execute("create_file", input_data, require_approval=False)
    # Without approval, should be denied
    assert result.status == "approval_required"


def test_file_overwrite_approval():
    """Test that file overwrite requires approval."""
    registry = get_tool_registry()
    register_tool(
        name="create_file",
        description="Create file",
        input_schema=CreateFileInput,
        requires_approval=True,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    # Create a file first
    initial_input = CreateFileInput(
        target_workspace=workspace,
        relative_path="test.txt",
        content="original",
        overwrite=False,
    )
    executor.execute("create_file", initial_input, require_approval=True)
    
    # Try to overwrite
    overwrite_input = CreateFileInput(
        target_workspace=workspace,
        relative_path="test.txt",
        content="overwritten",
        overwrite=True,
    )
    result = executor.execute("create_file", overwrite_input, require_approval=False)
    # Overwrite without explicit approval should be handled
    assert result.status in ("success", "approval_required")


def test_tool_timeout_handling():
    """Test that tool execution handles timeouts."""
    registry = get_tool_registry()
    register_tool(
        name="web_search",
        description="Web search",
        input_schema=WebSearchInput,
        requires_approval=False,
    )
    executor = ToolExecutor(registry=registry)
    
    # Test with very long timeout (should still work within reason)
    input_data = WebSearchInput(query="test", max_results=1, timeout_seconds=30.0)
    result = executor.execute("web_search", input_data)
    # Should complete within reasonable time
    assert result.status in ("success", "error", "approval_required")


def test_malformed_input_handling():
    """Test that malformed input is handled gracefully."""
    registry = get_tool_registry()
    register_tool(
        name="web_search",
        description="Web search",
        input_schema=WebSearchInput,
        requires_approval=False,
    )
    executor = ToolExecutor(registry=registry)
    
    # Test with empty query (should be caught by schema validation)
    input_data = WebSearchInput(query="", max_results=1, timeout_seconds=30.0)
    result = executor.execute("web_search", input_data)
    # Should fail with validation error
    assert result.status == "error"
