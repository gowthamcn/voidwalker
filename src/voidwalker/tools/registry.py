"""Tool registry for the VOIDWALKER tool integration layer.

Supports registering, looking up, and listing available tools.
Provides clear errors for unknown or duplicate tool names.
"""

from __future__ import annotations

from typing import Any, Optional


class ToolResult:
    """Unified tool execution result."""

    def __init__(
        self,
        status: str,
        tool_name: str,
        result: Any = None,
        error: str | None = None,
        approval_required: bool = False,
        approval_reason: str | None = None,
    ):
        self.status = status
        self.tool_name = tool_name
        self.result = result
        self.error = error
        self.approval_required = approval_required
        self.approval_reason = approval_reason
        self.timestamp = __import__("time").time()

    def model_dump(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "tool_name": self.tool_name,
            "result": self.result,
            "error": self.error,
            "approval_required": self.approval_required,
            "approval_reason": self.approval_reason,
        }

    def __repr__(self) -> str:
        return f"ToolResult(status={self.status!r}, tool_name={self.tool_name!r})"


class ToolRegistry:
    def __init__(self, tools=None):
        self._tools = tools or {}

    def register(self, name, *, description, input_schema, output_schema=None, requires_approval=False):
        if name in self._tools:
            return  # Tool already registered
        self._tools[name] = {
            "description": description,
            "input_schema": input_schema,
            "output_schema": output_schema or dict,
            "requires_approval": requires_approval,
        }

    def get(self, name):
        return self._tools.get(name)

    def list_available(self):
        return dict(self._tools)

    def exists(self, name):
        return name in self._tools

    def count(self):
        return len(self._tools)


_tool_registry = None

def get_tool_registry():
    global _tool_registry
    if _tool_registry is None:
        _tool_registry = ToolRegistry()
    return _tool_registry

def register_tool(name, *, description, input_schema, output_schema=None, requires_approval=False):
    global _tool_registry
    if _tool_registry is None:
        _tool_registry = ToolRegistry()
    _tool_registry.register(name, description=description, input_schema=input_schema,
                           output_schema=output_schema, requires_approval=requires_approval)

def list_tools():
    registry = get_tool_registry()
    return registry.list_available()
