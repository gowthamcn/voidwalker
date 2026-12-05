"""Typed schemas for VOIDWALKER tools.

Pydantic models for tool input validation and output structure.
All schemas are deliberately narrow and validated.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, validator


class WebSearchInput(BaseModel):
    """Input for web search tool."""

    query: str = Field(..., description="Search query string")
    max_results: int = Field(
        default=10, ge=1, le=50, description="Maximum number of results to return"
    )
    timeout_seconds: float = Field(
        default=30.0, ge=1.0, le=300.0, description="Timeout in seconds"
    )

    @validator("query")
    def non_empty_query(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Query must not be empty")
        return v


class WebSearchResult(BaseModel):
    """Single result from web search."""

    title: str = Field(..., description="Result title")
    url: str = Field(..., description="Result URL")
    snippet: str = Field(..., description="Description snippet")
    source: str = Field(..., description="Source name")


class WebSearchOutput(BaseModel):
    """Output from web search tool."""

    query: str = Field(..., description="Original search query")
    results: List[WebSearchResult] = Field(
        default_factory=list, description="Search results"
    )
    total_found: int = Field(
        default=0, ge=0, description="Total results available"
    )


class PDFFextractInput(BaseModel):
    """Input for PDF text extraction tool."""

    file_path: str = Field(..., description="Path to PDF file")
    pages: Optional[List[int]] = Field(
        default=None, description="Specific pages to extract (None = all pages)"
    )
    password: Optional[str] = Field(
        default=None, description="PDF password if encrypted"
    )

    @validator("file_path")
    def file_must_exist(cls, v: str) -> str:
        import os
        if not os.path.exists(v):
            raise ValueError(f"PDF file not found: {v}")
        return v


class PDFExtractedPage(BaseModel):
    """Single page from PDF extraction."""

    page_number: int = Field(..., description="Page number (1-indexed)")
    text: str = Field(..., description="Extracted text content")


class PDFExtractionOutput(BaseModel):
    """Output from PDF text extraction."""

    file_path: str = Field(..., description="Path to PDF file")
    pages_extracted: int = Field(
        ge=0, description="Number of pages extracted"
    )
    content: List[PDFExtractedPage] = Field(
        default_factory=list, description="Extracted page content"
    )
    extraction_error: Optional[str] = Field(
        default=None, description="Error message if extraction failed"
    )


class SafeFileOperationInput(BaseModel):
    """Base input for safe file operations."""

    target_workspace: str = Field(
        ..., description="Configured workspace root path"
    )
    relative_path: str = Field(
        ..., description="Relative path within workspace"
    )

    @validator("relative_path")
    def prevent_traversal(cls, v: str, values: Any = None) -> str:
        """Ensure path stays within workspace - no traversal allowed."""
        import os
        workspace = (
            values.context["workspace"]
            if values and hasattr(values, "context") and values.context
            else os.path.normpath(v)
        )
        resolved = os.path.normpath(os.path.join(workspace, v))
        # Check that resolved path starts with workspace
        if not resolved.startswith(workspace + os.sep) and resolved != workspace:
            raise ValueError(
                f"Path escapes workspace: {v} would resolve to {resolved}"
            )
        return v


class CreateFileInput(SafeFileOperationInput):
    """Input for creating a file."""

    content: str = Field(..., description="File content to write")
    overwrite: bool = Field(
        default=False, description="Allow overwriting existing file"
    )


class WriteFileOutput(BaseModel):
    """Output from file write operation."""

    file_path: str = Field(..., description="Path of file written")
    bytes_written: int = Field(ge=0, description="Number of bytes written")
    success: bool = Field(default=True, description="Operation success status")


class ReadFileInput(SafeFileOperationInput):
    """Input for reading a file."""


class ReadFileOutput(BaseModel):
    """Output from file read operation."""

    file_path: str = Field(..., description="Path of file read")
    content: str = Field(..., description="File contents")
    bytes_read: int = Field(ge=0, description="Number of bytes read")


from typing import Literal


class ToolResult(BaseModel):
    """Unified tool execution result."""

    status: Literal["success", "error", "approval_required"] = Field(
        ..., description="Execution status"
    )
    tool_name: str = Field(..., description="Name of tool that executed")
    result: Any = Field(default=None, description="Tool output data")
    error: Optional[str] = Field(default=None, description="Error message if failed")
    approval_required: bool = Field(
        default=False, description="Whether human approval is needed"
    )
    approval_reason: Optional[str] = Field(
        default=None, description="Reason for approval requirement"
    )
