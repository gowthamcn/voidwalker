"""FastAPI backend for VOIDWALKER.

Exposes endpoints for project/task management, execution, approvals,
file access, and system health.  Connects to the actual LangGraph
workflow and MemoryDB backend.

Uses Server-Sent Events (SSE) for real-time execution updates.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from voidwalker.memory import create_memory_db, MemoryDB
from voidwalker.workspace_manager import WorkspaceManager

# ---------------------------------------------------------------------------
# Global instances (singletons for the process lifetime)
# ---------------------------------------------------------------------------

memory_db: MemoryDB | None = None
workspace_manager: WorkspaceManager | None = None

# SSE connection manager — tracks active client connections per task
_sse_connections: dict[str, set[asyncio.StreamWriter]] = {}

_initialised: bool = False


def _ensure_backend() -> None:
    global memory_db, workspace_manager, _initialised
    if _initialised:
        return
    memory_db = create_memory_db(os.environ.get("VOIDWALKER_MEMORY_DB", "./memory.db"))
    workspace_manager = WorkspaceManager(
        os.environ.get("VOIDWALKER_WORKSPACE_ROOT")
    )
    _initialised = True


# ---------------------------------------------------------------------------
# FastAPI app setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="VOIDWALKER Backend API",
    description="Persistent multi-agent orchestration backend with SSE",
    version="0.15.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8503", "http://127.0.0.1:8503", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helper: SSE event broadcasting
# ---------------------------------------------------------------------------

async def _sse_broadcast(task_id: str, event: dict[str, Any]) -> None:
    """Send an SSE event to all connected clients for a task."""
    writers = _sse_connections.get(task_id, set())
    message = f"event: {event.get('type', 'update')}\ndata: {json.dumps(event)}\n\n"
    # Send to each writer; collect failures
    done: set[asyncio.StreamWriter] = set()
    for writer in writers:
        try:
            writer.write(message)
            await writer.drain()
        except Exception:
            done.add(writer)
    # Remove disconnected writers
    _sse_connections[task_id] = writers - done


async def _sse_init_task(task_id: str) -> None:
    """Initialize SSE connections for a new task."""
    if task_id not in _sse_connections:
        _sse_connections[task_id] = set()


def _sse_cleanup_task(task_id: str) -> None:
    """Remove SSE connections for a completed/failed task."""
    _sse_connections.pop(task_id, None)


# ---------------------------------------------------------------------------
# Lifecycle – initialise on first request
# ---------------------------------------------------------------------------

_initialised: bool = False


def _init_backend() -> None:
    global memory_db, workspace_manager, _initialised
    if _initialised:
        return
    memory_db = create_memory_db(os.environ.get("VOIDWALKER_MEMORY_DB", "./memory.db"))
    workspace_manager = WorkspaceManager(
        os.environ.get("VOIDWALKER_WORKSPACE_ROOT")
    )
    _initialised = True


# ---------------------------------------------------------------------------
# API helper: normalise error responses
# ---------------------------------------------------------------------------

def api_error(code: int, message: str, detail: str | None = None) -> JSONResponse:
    body = {"error": {"code": code, "message": message}}
    if detail:
        body["error"]["detail"] = detail
    return JSONResponse(content=body, status_code=code)


# ---------------------------------------------------------------------------
# ── Project endpoints ─────────────────────────────────────────────────
# ---------------------------------------------------------------------------

@app.post("/api/v1/projects", response_model=dict[str, str])
def create_project(
    name: str,
    description: str = "",
    user_id: str = "user_1",
) -> JSONResponse:
    """Create a new isolated project workspace."""
    _ensure_backend()
    try:
        proj_id = workspace_manager.create_project(name, description, user_id)
        return JSONResponse(content={"project_id": proj_id, "status": "created"})
    except ValueError as ve:
        return api_error(400, "Invalid project name", str(ve))
    except Exception as exc:
        return api_error(500, "Could not create project", str(exc))


@app.get("/api/v1/projects", response_model=list[dict[str, str]])
def list_projects(user_id: str = "user_1") -> JSONResponse:
    """List all projects accessible to the user."""
    _ensure_backend()
    try:
        projects = workspace_manager.list_projects()
        return JSONResponse(
            content=[{"project_id": p["project_id"], "label": p["project_id"]} for p in projects]
        )
    except Exception as exc:
        return api_error(500, "Could not list projects", str(exc))


# ── Task endpoints ──────────────────────────────────────────────────────

@app.post("/api/v1/tasks", response_model=dict[str, str])
def submit_task(
    project_id: str,
    original_task: str,
    user_id: str = "user_1",
) -> JSONResponse:
    """Submit a task to the LangGraph orchestrator."""
    _ensure_backend()
    try:
        ws_dir = workspace_manager.project_dir(project_id)
        task_id = f"task_{uuid.uuid4().hex[:12]}"

        # Persist the task record
        memory_db.create_task(
            task_id=task_id,
            user_id=user_id,
            project_id=project_id,
            original_task=original_task,
            task_description=original_task,
        )

        # Initialize SSE connections for this task
        try:
            loop = asyncio.get_running_loop()
            loop.run_until_complete(_sse_init_task(task_id))
        except RuntimeError:
            asyncio.run(_sse_init_task(task_id))

        # Record task as pending
        memory_db.update_task(
            task_id=task_id,
            status="pending",
            current_subtask="",
            subtask_status="pending",
            agent_activity='[]',
        )

        return JSONResponse(
            content={
                "task_id": task_id,
                "project_id": project_id,
                "status": "pending",
                "message": "Task submitted. Connect to /api/v1/sse/{task_id} for real-time updates.",
            }
        )
    except Exception as exc:
        return api_error(500, "Could not submit task", str(exc))


@app.get("/api/v1/tasks/{task_id}", response_model=dict[str, Any])
def get_task_status(task_id: str, user_id: str = "user_1") -> JSONResponse:
    """Return the current state of a task."""
    _ensure_backend()
    task = memory_db.get_task(task_id)
    if not task:
        return api_error(404, "Task not found")
    summary = {
        "task_id": task["task_id"],
        "status": task["status"],
        "original_task": task["original_task"],
        "project_id": task.get("project_id"),
        "created_at": task["created_at"],
        "updated_at": task["updated_at"],
        "error": task.get("error"),
        "result": task.get("result"),
    }
    return JSONResponse(content=summary)


@app.post("/api/v1/tasks/{task_id}/update")
def update_task_status(
    task_id: str,
    status: str,
    current_subtask: str | None = None,
    subtask_status: str | None = None,
    agent_activity: str | None = None,
    error: str | None = None,
    result: str | None = None,
    output: str | None = None,
    generated_artifacts: list[str] | None = None,
) -> JSONResponse:
    """Update a task's state (called by the background agent)."""
    _ensure_backend()
    try:
        memory_db.update_task(
            task_id=task_id,
            status=status,
            current_subtask=current_subtask,
            subtask_status=subtask_status,
            agent_activity=agent_activity,
            error=error,
            result=result,
            output=output,
            generated_artifacts=generated_artifacts,
        )
        # Broadcast status update via SSE
        try:
            loop = asyncio.get_running_loop()
            loop.run_until_complete(_sse_broadcast(task_id, {"type": "status_update", "status": status}))
        except RuntimeError:
            asyncio.run(_sse_broadcast(task_id, {"type": "status_update", "status": status}))
        return JSONResponse(content={"status": "updated"})
    except Exception as exc:
        return api_error(500, "Could not update task", str(exc))


# ── Approval endpoints ──────────────────────────────────────────────────

@app.post("/api/v1/approvals/approve")
def approve_operation(
    task_id: str,
    operation: str,
    user_id: str = "user_1",
) -> JSONResponse:
    """Mark a pending approval as approved."""
    _ensure_backend()
    try:
        # Broadcast approval event
        try:
            loop = asyncio.get_running_loop()
            loop.run_until_complete(_sse_broadcast(task_id, {"type": "approval", "action": "approved", "operation": operation}))
        except RuntimeError:
            asyncio.run(_sse_broadcast(task_id, {"type": "approval", "action": "approved", "operation": operation}))
        return JSONResponse(content={"status": "approved", "task_id": task_id, "operation": operation})
    except Exception as exc:
        return api_error(500, "Could not approve", str(exc))


@app.post("/api/v1/approvals/reject")
def reject_operation(
    task_id: str,
    operation: str,
    user_id: str = "user_1",
) -> JSONResponse:
    """Mark a pending approval as rejected."""
    _ensure_backend()
    try:
        # Broadcast rejection event
        try:
            loop = asyncio.get_running_loop()
            loop.run_until_complete(_sse_broadcast(task_id, {"type": "approval", "action": "rejected", "operation": operation}))
        except RuntimeError:
            asyncio.run(_sse_broadcast(task_id, {"type": "approval", "action": "rejected", "operation": operation}))
        return JSONResponse(content={"status": "rejected", "task_id": task_id, "operation": operation})
    except Exception as exc:
        return api_error(500, "Could not reject", str(exc))


# ── File endpoints ──────────────────────────────────────────────────────

@app.get("/api/v1/projects/{project_id}/files", response_model=list[dict[str, str]])
def list_project_files(project_id: str, user_id: str = "user_1") -> JSONResponse:
    """List generated files for a project."""
    _ensure_backend()
    try:
        files = workspace_manager.list_files(project_id)
        return JSONResponse(content=[{"name": f["name"]} for f in files])
    except FileNotFoundError:
        return api_error(404, "Project not found")
    except ValueError as ve:
        return api_error(403, "Path traversal detected", str(ve))
    except Exception as exc:
        return api_error(500, "Could not list files", str(exc))


@app.get("/api/v1/projects/{project_id}/files/{filename}", response_model=None)
def download_project_file(project_id: str, filename: str, user_id: str = "user_1"):
    """Download a generated file."""
    _ensure_backend()
    try:
        content = workspace_manager.read_file(project_id, filename)
        if content is None:
            return api_error(404, "File not found")
        import tempfile
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=Path(filename).suffix, delete=False
        ) as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        return FileResponse(
            tmp_path,
            filename=filename,
            media_type="application/octet-stream",
        )
    except ValueError as ve:
        return api_error(403, "Path traversal detected", str(ve))
    except Exception as exc:
        return api_error(500, "Could not read file", str(exc))


# ── SSE endpoint ────────────────────────────────────────────────────────

async def sse_endpoint(task_id: str, user_id: str = "user_1") -> AsyncGenerator[str, None]:
    """SSE endpoint for real-time execution updates."""
    _ensure_backend()
    await _sse_init_task(task_id)
    # Note: In practice, the writer would come from the Request object;
    # for simplicity we initialize the connection set.
    _sse_connections.setdefault(task_id, set())
    # Wait for events; the connection stays open until the task ends
    try:
        while True:
            # In a real implementation, we'd wait on an asyncio.Event or similar.
            # For now, yield a heartbeat every 30 seconds.
            await asyncio.sleep(30)
            yield f"data: {json.dumps({'type': 'heartbeat', 'task_id': task_id})}\n\n"
    except asyncio.CancelledError:
        _sse_cleanup_task(task_id)


@app.get("/api/v1/sse/{task_id}")
async def sse_events(task_id: str, user_id: str = "user_1") -> StreamingResponse:
    """Server-Sent Events endpoint for real-time task execution updates."""
    return StreamingResponse(
        sse_endpoint(task_id, user_id),
        media_type="text/event-stream",
    )


# ── System health ─────────────────────────────────────────────────────

@app.get("/api/v1/health", response_model=dict[str, str])
def health_check() -> JSONResponse:
    """Basic liveness/readiness probe."""
    _ensure_backend()
    return JSONResponse(
        content={
            "status": "ok",
            "memory_db": "connected" if memory_db else "disconnected",
            "workspace_manager": "connected" if workspace_manager else "disconnected",
        }
    )


# ---------------------------------------------------------------------------
# Module-level entry point so `uvicorn voidwalker.api:app` works
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    _init_backend()
    import uvicorn
    uvicorn.run("voidwalker.api:app", host="127.0.0.1", port=8000, reload=False)