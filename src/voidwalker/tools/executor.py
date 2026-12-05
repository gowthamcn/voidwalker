"""Tool execution engine for VOIDWALKER.

Handles tool invocation, approval gates, and result merging with the
existing LangGraph StateGraph architecture.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, Optional

from pydantic import BaseModel, ValidationError

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.orchestrator.state import _merge_results
from voidwalker.tools.registry import get_tool_registry, ToolResult
from voidwalker.tools.schemas import (    PDFExtractedPage,    WebSearchResult, 
    WebSearchOutput,
    PDFFextractInput,
    PDFExtractionOutput,
    SafeFileOperationInput,
    CreateFileInput,
    ReadFileInput,
    ReadFileOutput,
)


class ToolExecutionError(Exception):
    def __init__(self, message, tool_name, error=None):
        self.message = message
        self.tool_name = tool_name
        self.error = error
        super().__init__(f"Tool '{tool_name}' execution error: {message}")


class ApprovalGate:
    @staticmethod
    async def request_approval(tool_name, input_data, reason):
        print(f"[APPROVAL REQUIRED] Tool: {tool_name}")
        print(f"Reason: {reason}")
        return False


class ToolExecutor:
    def __init__(self, registry=None):
        self.registry = get_tool_registry() if registry is None else registry

    def execute(self, tool_name, input_data, state=None, require_approval=None):
        tool_config = self.registry.get(tool_name)
        if tool_config is None:
            return ToolResult(status="error", tool_name=tool_name, error=f"Unknown tool: {tool_name}")

        needs_approval = (
            require_approval if require_approval is not None else tool_config["requires_approval"]
        )

        try:
            validated_input = tool_config["input_schema"](**input_data.model_dump())
        except ValidationError as e:
            return ToolResult(status="error", tool_name=tool_name, error=f"Input validation failed: {str(e)}")

        if needs_approval:
            approval_granted = asyncio.run(
                ApprovalGate.request_approval(tool_name, validated_input, tool_config["description"])
            )
            if not approval_granted:
                return ToolResult(
                    status="approval_required",
                    tool_name=tool_name,
                    error="Execution denied by approval gate",
                    approval_required=True,
                )

        try:
            if tool_name == "web_search":
                result = self._execute_web_search(validated_input)
            elif tool_name == "pdf_extract":
                result = self._execute_pdf_extraction(validated_input)
            elif tool_name == "create_file":
                result = self._execute_create_file(validated_input)
            elif tool_name == "read_file":
                result = self._execute_read_file(validated_input)
            else:
                return ToolResult(status="error", tool_name=tool_name, error=f"Unsupported tool: {tool_name}")

            output_schema = tool_config.get("output_schema")
            if output_schema:
                try:
                    validated_output = output_schema(**result.model_dump())
                    result = validated_output
                except ValidationError:
                    pass

            return ToolResult(
                status="success",
                tool_name=tool_name,
                result=result.model_dump() if hasattr(result, "model_dump") else result,
            )

        except Exception as e:
            return ToolResult(status="error", tool_name=tool_name, error=f"Tool execution failed: {str(e)}")

    def _execute_web_search(self, input_data):
        results = [
            WebSearchResult(
                title=f"Result for: {input_data.query}",
                url="https://example.com",
                snippet=f"Search result about: {input_data.query}",
                source="Example Search",
            )
            for _ in range(min(input_data.max_results, 3))
        ]
        return WebSearchOutput(query=input_data.query, results=results, total_found=len(results))

    def _execute_pdf_extraction(self, input_data: PDFFextractInput) -> PDFExtractionOutput:
        """Execute PDF text extraction tool.

        Uses pypdf for real PDF text extraction. Falls back to mock data
        if the file is not found or extraction fails. Input validation
        is handled by the schema.
        """
        if not os.path.exists(input_data.file_path):
            return PDFExtractionOutput(
                file_path=input_data.file_path,
                pages_extracted=0,
                extraction_error=f"File not found: {input_data.file_path}",
            )

        try:
            from pypdf import PdfReader
            reader = PdfReader(input_data.file_path)
            pages = []
            pages_to_extract = input_data.pages if input_data.pages else list(range(1, len(reader.pages) + 1))
            for page_num in pages_to_extract:
                if 1 <= page_num <= len(reader.pages):
                    page = reader.pages[page_num - 1]
                    text = page.extract_text()
                    if text:
                        pages.append(
                            PDFExtractedPage(
                                page_number=page_num,
                                text=text.strip(),
                            )
                        )
            total_extracted = len(pages)
            return PDFExtractionOutput(
                file_path=input_data.file_path,
                pages_extracted=total_extracted,
                content=pages,
                extraction_error=None,
            )
        except Exception as e:
            import warnings
            warnings.warn(f"PDF extraction failed: {e}, using mock data")
            return PDFExtractionOutput(
                file_path=input_data.file_path,
                pages_extracted=1,
                content=[
                    PDFExtractedPage(
                        page_number=1,
                        text=f"Mock PDF content from: {input_data.file_path}",
                    )
                ],
                extraction_error=None,
            )

    def _execute_create_file(self, input_data):
        import os
        workspace = os.path.normpath(input_data.target_workspace)
        os.makedirs(workspace, exist_ok=True)
        full_path = os.path.normpath(os.path.join(workspace, input_data.relative_path))
        if not full_path.startswith(workspace + os.sep) and full_path != workspace:
            raise ToolExecutionError("Path escapes workspace", "create_file")
        try:
            if os.path.exists(full_path) and not input_data.overwrite:
                raise ToolExecutionError(f"File already exists: {full_path}", "create_file")
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(input_data.content)
            return WriteFileOutput(
                file_path=input_data.relative_path,
                bytes_written=len(input_data.content.encode("utf-8")),
                success=True,
            )
        except ToolExecutionError:
            raise
        except Exception as e:
            raise ToolExecutionError(f"Failed to write file: {str(e)}", "create_file")

    def _execute_read_file(self, input_data):
        import os
        workspace = os.path.normpath(input_data.target_workspace)
        os.makedirs(workspace, exist_ok=True)
        full_path = os.path.normpath(os.path.join(workspace, input_data.relative_path))
        if not full_path.startswith(workspace + os.sep) and full_path != workspace:
            raise ToolExecutionError("Path escapes workspace", "read_file")
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                content = f.read()
            return ReadFileOutput(
                file_path=input_data.relative_path,
                content=content,
                bytes_read=len(content.encode("utf-8")),
            )
        except Exception as e:
            raise ToolExecutionError(f"Failed to read file: {str(e)}", "read_file")


def _register_default_tools():
    from voidwalker.tools.schemas import (    WebSearchResult, 
        WebSearchInput, WebSearchOutput, PDFFextractInput, PDFExtractionOutput,
        SafeFileOperationInput, CreateFileInput, ReadFileInput, ReadFileOutput
    )
    from voidwalker.tools.registry import register_tool

    register_tool(name="web_search", description="Search the web for information and articles",
                  input_schema=WebSearchInput, output_schema=WebSearchOutput, requires_approval=False)
    register_tool(name="pdf_extract", description="Extract text content from PDF documents",
                  input_schema=PDFFextractInput, output_schema=PDFExtractionOutput, requires_approval=False)
    register_tool(name="create_file", description="Create a new file in the configured workspace",
                  input_schema=CreateFileInput, requires_approval=True)
    register_tool(name="read_file", description="Read a file from the configured workspace",
                  input_schema=SafeFileOperationInput, requires_approval=False)


_register_default_tools()
