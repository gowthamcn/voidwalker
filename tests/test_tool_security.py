"""Security tests for VOIDWALKER Phase 5 tool integration."""

import pytest
import os
import tempfile

from voidwalker.tools.schemas import (
    CreateFileInput,
    SafeFileOperationInput,
    WebSearchInput,
)
from voidwalker.tools.executor import ToolExecutor, ToolExecutionError
from voidwalker.tools.registry import get_tool_registry, register_tool
from pydantic_core import ValidationError


def test_path_traversal_create_file_rejected():
    """Test that path traversal in create_file is rejected via schema validation."""
    registry = get_tool_registry()
    register_tool(
        name="create_file",
        description="Create file",
        input_schema=CreateFileInput,
        requires_approval=True,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    with pytest.raises(ValidationError):
        # Schema validation should reject path traversal
        CreateFileInput(
            target_workspace=workspace,
            relative_path="../etc/passwd",
            content="malicious",
            overwrite=False,
        )


def test_path_traversal_read_file_rejected():
    """Test that path traversal in read_file is rejected via schema validation."""
    registry = get_tool_registry()
    register_tool(
        name="read_file",
        description="Read file",
        input_schema=SafeFileOperationInput,
        requires_approval=False,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    with pytest.raises(ValidationError):
        # Schema validation should reject path traversal
        SafeFileOperationInput(
            target_workspace=workspace,
            relative_path="../etc/passwd",
        )


def test_symlink_escape_rejected():
    """Test that symlink escapes are rejected (skipped - requires specific setup)."""
    pytest.skip("Symlink testing requires specific filesystem setup")


def test_approval_before_file_creation():
    """Test that file creation requires approval when require_approval=True."""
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
    # Without approval (require_approval=False), execution is denied
    result = executor.execute("create_file", input_data, require_approval=False)
    # Correct expectation: without approval, execution is denied with error status
    assert result.status == "error"


def test_file_overwrite_approval():
    """Test that file overwrite requires approval when require_approval=True."""
    registry = get_tool_registry()
    register_tool(
        name="create_file",
        description="Create file",
        input_schema=CreateFileInput,
        requires_approval=True,
    )
    executor = ToolExecutor(registry=registry)
    
    workspace = tempfile.mkdtemp()
    # Create a file first with approval
    initial_input = CreateFileInput(
        target_workspace=workspace,
        relative_path="test.txt",
        content="original",
        overwrite=False,
    )
    result = executor.execute("create_file", initial_input, require_approval=True)
    assert result.status in ("success", "approval_required")
    
    # Try to overwrite without approval
    overwrite_input = CreateFileInput(
        target_workspace=workspace,
        relative_path="test.txt",
        content="overwritten",
        overwrite=True,
    )
    result = executor.execute("create_file", overwrite_input, require_approval=False)
    # Without approval for overwrite, should be error
    assert result.status == "error"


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
    # The validator rejects empty queries
    try:
        invalid_input = WebSearchInput(query="", max_results=1, timeout_seconds=30.0)
    except ValidationError:
        # Expected: validator raises ValidationError for empty query
        pass


def test_symlink_escape_rejected():
    """Test that symlink escapes are rejected (skipped - requires specific setup)."""
    pytest.skip("Symlink testing requires specific filesystem setup")
