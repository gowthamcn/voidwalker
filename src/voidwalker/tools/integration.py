"""Tool Integration Layer for VOIDWALKER Phase 5.

Connects tools to the LangGraph orchestrator architecture.
Agents can invoke tools through the orchestrator's reducer pattern.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any, Dict, Optional, Type, get_type_hints

from pydantic import BaseModel, ValidationError

from voidwalker.agents.base import BaseAgent, BaseAgentInput, BaseAgentOutput
from voidwalker.orchestrator.state import OrchestratorState, _merge_results
from voidwalker.tools.registry import get_tool_registry, register_tool, list_tools
from voidwalker.tools.schemas import (
    WebSearchInput,
    WebSearchOutput,
    PDFFextractInput,
    PDFExtractionOutput,
    SafeFileOperationInput,
    CreateFileInput,
    ReadFileInput,
    ReadFileOutput,
    ToolResult,
)


class ToolIntegrationError(Exception):
    """Raised when tool integration fails."""

    def __init__(self, message: str, tool_name: str, detail: Optional[str] = None):
        self.message = message
        self.tool_name = tool_name
        self.detail = detail
        super().__init__(f"Tool integration error for '{tool_name}': {message}")


class ToolExecutionContext:
    """Context passed to tool executors from the LangGraph orchestrator."""

    def __init__(
        self,
        agent_name: str,
        workflow_state: dict[str, Any],
        subtask_id: str | None = None,
        approval_gate: bool = False,
    ):
        self.agent_name = agent_name
        self.workflow_state = workflow_state
        self.subtask_id = subtask_id
        self.approval_gate = approval_gate


class ToolInvoker:
    """Invokes tools within the LangGraph workflow context."""

    def __init__(self, registry=None):
        self.registry = get_tool_registry() if registry is None else registry

    def invoke(
        self,
        tool_name: str,
        input_data: BaseModel,
        context: ToolExecutionContext,
        require_approval: bool | None = None,
    ) -> ToolResult:
        """Invoke a tool within the workflow context.

        Args:
            tool_name: Name of the tool to invoke
            input_data: Validated input Pydantic model
            context: Execution context from the orchestrator
            require_approval: Override approval requirement

        Returns:
            ToolResult with execution status and output
        """
        # Get tool configuration
        tool_config = self.registry.get(tool_name)
        if tool_config is None:
            return ToolResult(
                status="error",
                tool_name=tool_name,
                error=f"Unknown tool: {tool_name}",
            )

        # Determine approval requirement
        needs_approval = (
            require_approval
            if require_approval is not None
            else tool_config["requires_approval"] or context.approval_gate
        )

        # Validate input schema
        try:
            validated_input = tool_config["input_schema"](**input_data.model_dump())
        except ValidationError as e:
            return ToolResult(
                status="error",
                tool_name=tool_name,
                error=f"Input validation failed: {str(e)}",
            )

        # Approval gate check
        if needs_approval and not context.approval_gate:
            # In production, this would integrate with an approval UI
            # For now, simulate denial for safety tools
            if tool_name in ("create_file", "write_file"):
                return ToolResult(
                    status="approval_required",
                    tool_name=tool_name,
                    error="File operation requires human approval",
                    approval_required=True,
                )

        # Execute the tool
        try:
            result = self._execute_tool(tool_name, validated_input)
            return ToolResult(
                status="success",
                tool_name=tool_name,
                result=result.model_dump() if hasattr(result, "model_dump") else result,
            )
        except Exception as e:
            return ToolResult(
                status="error",
                tool_name=tool_name,
                error=f"Tool execution failed: {str(e)}",
            )

    def _execute_tool(self, tool_name: str, input_data: BaseModel) -> Any:
        """Dispatch to the appropriate tool executor."""
        from voidwalker.tools.executor import ToolExecutor as TE

        executer = TE()
        method_name = f"_execute_{tool_name}"
        if hasattr(executer, method_name):
            return getattr(executer, method_name)(input_data)
        else:
            # Generic fallback - return the input validated
            return input_data


# Register default tools during module import
def _register_default_tools():
    """Register default tools available to all agents."""
    from voidwalker.tools.schemas import (
        WebSearchInput,
        WebSearchOutput,
        PDFFextractInput,
        PDFExtractionOutput,
        SafeFileOperationInput,
        CreateFileInput,
        ReadFileInput,
        ReadFileOutput,
    )

    register_tool(
        name="web_search",
        description="Search the web for information and articles",
        input_schema=WebSearchInput,
        output_schema=WebSearchOutput,
        requires_approval=False,
    )

    register_tool(
        name="pdf_extract",
        description="Extract text content from PDF documents",
        input_schema=PDFFextractInput,
        output_schema=PDFExtractionOutput,
        requires_approval=False,
    )

    register_tool(
        name="create_file",
        description="Create a new file in the configured workspace",
        input_schema=CreateFileInput,
        requires_approval=True,  # File creation requires approval
    )

    register_tool(
        name="read_file",
        description="Read a file from the configured workspace",
        input_schema=SafeFileOperationInput,
        requires_approval=False,
    )


# Register tools on import
_register_default_tools()
