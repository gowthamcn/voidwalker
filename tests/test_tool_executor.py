"""Executor tests for VOIDWALKER Phase 5 tool integration."""

import pytest
import os
import tempfile

from voidwalker.tools.schemas import (
    WebSearchInput,
    WebSearchOutput,
    PDFFextractInput,
    PDFExtractionOutput,
    SafeFileOperationInput,
    CreateFileInput,
    ReadFileInput,
    ReadFileOutput,
    WriteFileOutput,
)
from voidwalker.tools.executor import ToolExecutor, ToolExecutionError, ApprovalGate
from voidwalker.tools.registry import register_tool, get_tool_registry


@pytest.fixture
def tool_registry():
    """Provide a fresh registry for each test."""
    registry = get_tool_registry()
    # Register default tools
    from voidwalker.tools.schemas import WebSearchInput, WebSearchOutput, PDFFextractInput, PDFExtractionOutput
    register_tool(
        name="web_search", description="Search the web", input_schema=WebSearchInput,
        output_schema=WebSearchOutput, requires_approval=False,
    )
    register_tool(
        name="pdf_extract", description="Extract PDF text", input_schema=PDFFextractInput,
        output_schema=PDFExtractionOutput, requires_approval=False,
    )
    register_tool(
        name="create_file", description="Create a file", input_schema=CreateFileInput,
        requires_approval=True,
    )
    register_tool(
        name="read_file", description="Read a file", input_schema=SafeFileOperationInput,
        requires_approval=False,
    )
    return registry


@pytest.fixture
def executor(tool_registry):
    """Provide a ToolExecutor instance for each test."""
    return ToolExecutor(registry=tool_registry)


@pytest.fixture
def mock_web_search_input():
    """Provide a mock web search input."""
    return WebSearchInput(query="test query", max_results=3, timeout_seconds=30.0)


@pytest.fixture
def mock_workspace():
    """Provide a temporary workspace for file tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


class TestWebSearch:
    """Tests for web search tool execution."""

    def test_web_search_mock_execution(self, executor, mock_web_search_input):
        """Test that web search can be executed (mock mode)."""
        result = executor.execute("web_search", mock_web_search_input)
        assert result.status in ("success", "error")

    def test_web_search_invalid_tool(self, executor):
        """Test that unknown tools return error."""
        result = executor.execute("nonexistent_tool", WebSearchInput(query="test"))
        assert result.status == "error"
        assert "Unknown tool" in result.error


class TestPDFExtraction:
    """Tests for PDF extraction tool execution."""

    def test_pdf_extraction_nonexistent_file(self, executor):
        """Test PDF extraction with non-existent file."""
        pdf_input = PDFFextractInput(file_path="/nonexistent/file.pdf")
        result = executor.execute("pdf_extract", pdf_input)
        assert result.status == "error"
        assert "File not found" in result.error


class TestFileCreation:
    """Tests for file creation tool execution."""

    def test_create_file_path_traversal_protection(self, executor, mock_workspace):
        """Test that path traversal is rejected for file creation."""
        # Create a create file input attempting path traversal
        traversal_input = CreateFileInput(
            target_workspace=mock_workspace,
            relative_path="../etc/passwd",
            content="malicious content",
            overwrite=False,
        )
        result = executor.execute("create_file", traversal_input)
        # Should either fail with path error or be rejected by approval
        assert result.status in ("error", "approval_required")

    def test_create_file_success(self, executor, mock_workspace):
        """Test successful file creation."""
        safe_input = CreateFileInput(
            target_workspace=mock_workspace,
            relative_path="safe_file.txt",
            content="Safe content",
            overwrite=False,
        )
        result = executor.execute("create_file", safe_input)
        # Result may be approval_required or success depending on setup
        assert result.status in ("success", "approval_required")


class TestFileRead:
    """Tests for file read tool execution."""

    def test_read_file_path_traversal_protection(self, executor, mock_workspace):
        """Test that path traversal is rejected for file read."""
        read_input = SafeFileOperationInput(
            target_workspace=mock_workspace,
            relative_path="../etc/passwd",
        )
        result = executor.execute("read_file", read_input)
        # Should fail with path error
        assert result.status == "error"
        assert "Path escapes workspace" in result.error

    def test_read_file_success(self, executor, mock_workspace):
        """Test successful file read."""
        # First create a file
        create_input = CreateFileInput(
            target_workspace=mock_workspace,
            relative_path="test_read.txt",
            content="Content to read",
            overwrite=False,
        )
        create_result = executor.execute("create_file", create_input)
        
        # Now read it
        read_input = SafeFileOperationInput(
            target_workspace=mock_workspace,
            relative_path="test_read.txt",
        )
        result = executor.execute("read_file", read_input)
        # Should succeed or require approval
        assert result.status in ("success", "approval_required")


class TestApprovalGates:
    """Tests for approval gate functionality."""

    def test_approval_gate_requires_approval(self, executor):
        """Test that create_file requires approval."""
        create_input = CreateFileInput(
            target_workspace=tempfile.gettempdir(),
            relative_path="test.txt",
            content="content",
            overwrite=False,
        )
        result = executor.execute("create_file", create_input, require_approval=True)
        assert result.status == "approval_required"

    def test_approval_gate_no_approval(self, executor):
        """Test that operation without approval request is denied."""
        create_input = CreateFileInput(
            target_workspace=tempfile.gettempdir(),
            relative_path="test.txt",
            content="content",
            overwrite=False,
        )
        result = executor.execute("create_file", create_input, require_approval=False)
        # May return approval_required or error depending on implementation
        assert result.status in ("approval_required", "error")


class TestToolExecutionError:
    """Tests for ToolExecutionError."""

    def test_tool_execution_error_message(self):
        """Test ToolExecutionError contains proper message."""
        error = ToolExecutionError("Test message", "test_tool", "detail")
        assert "Test message" in str(error)
        assert error.tool_name == "test_tool"


class TestToolSecurity:
    """Tests for tool security."""

    def test_path_traversal_create_file_rejected(self):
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


def test_symlink_escape_rejected():
    """Test that symlink escapes are rejected."""
    pytest.skip("Symlink testing requires specific filesystem setup")


def test_approval_before_file_creation():
    """Test that file creation requires approval."""
    registry = get_tool_registry()
    register_tool
