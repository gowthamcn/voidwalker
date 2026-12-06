"""FastAPI backend for VOIDWALKER.

Exposes endpoints for project/task management, execution, approvals,
file access, and system health.  All operations delegate to the
persistent ``MemoryDB`` and ``WorkspaceManager`` so no data is lost
across restarts.

Long-running LangGraph execution runs outside the request cycle; the
API only polls or SSE-pushes state changes.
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
from typing import Any

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from voidwalker.memory import create_memory_db, MemoryDB
from voidwalker.workspace_manager import WorkspaceManager

# ---------------------------------------------------------------------------
# Global instances (singletons for the process lifetime)
# ---------------------------------------------------------------------------

memory_db: MemoryDB | None = None
workspace_manager: WorkspaceManager | None = None

# ---------------------------------------------------------------------------
# Lifecycle – initialise on first request (so imports never block)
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
# FastAPI app setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="VOIDWALKER Backend API",
    description="Persistent multi-agent orchestration backend",
    version="0.14.0",
)

# Allow the dashboard (Streamlit) on localhost to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8503", "http://127.0.0.1:8503"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Dependency: get the current backend initialised
# ---------------------------------------------------------------------------

def _ensure_backend() -> None:
    if not _initialised:
        _init_backend()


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
    except Exception as exc:  # pylint: disable=broad-except
        return api_error(500, "Could not create project", str(exc))


@app.get("/api/v1/projects", response_model=list[dict[str, str]])
def list_projects(user_id: str = "user_1") -> JSONResponse:
    """List all projects accessible to the user."""
    _ensure_backend()
    try:
        projects = workspace_manager.list_projects()
        # Omit full paths for brevity
        return JSONResponse(
            content=[
                {"project_id": p["project_id"], "label": p["project_id"]}
                for p in projects
            ]
        )
    except Exception as exc:
        return api_error(500, "Could not list projects", str(exc))


# ── Task endpoints ──────────────────────────────────────────────────────

@app.post("/api/v1/tasks", response_model=dict[str, str])
def submit_task(
    project_id: str,
    original_task: str,
    user_id: str = "user_1",
    background: BackgroundTasks = ...,  # noqa: B008
) -> JSONResponse:
    """Submit a natural-language task into the LangGraph orchestrator."""
    _ensure_backend()
    try:
        ws_dir = workspace_manager.project_dir(project_id)
        # Generate a deterministic-ish task ID
        task_id = f"task_{uuid.uuid4().hex[:12]}"

        # Persist the task record
        memory_db.create_task(
            task_id=task_id,
            user_id=user_id,
            project_id=project_id,
            original_task=original_task,
            task_description=original_task,
        )

        # TODO: In a full integration the graph would be invoked here.
        # For this demo we just record it as pending and return immediately.
        memory_db.update_task(
            task_id=task_id,
            status="pending",
            current_subtask="",
            subtask_status="pending",
            agent_activity="[]",
        )

        return JSONResponse(
            content={
                "task_id": task_id,
                "project_id": project_id,
                "status": "pending",
                "message": "Task submitted; begin polling /ws for status.",
            }
        )
    except ValueError as ve:
        return api_error(400, "Invalid project", str(ve))
    except Exception as exc:
        return api_error(500, "Could not submit task", str(exc))


@app.get("/api/v1/tasks/{task_id}", response_model=dict[str, Any])
def get_task_status(task_id: str, user_id: str = "user_1") -> JSONResponse:
    """Return the current state of a task."""
    _ensure_backend()
    task = memory_db.get_task(task_id)
    if not task:
        return api_error(404, "Task not found")
    # Omit large payloads from the public summary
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
    user_id: str = "user_1",
) -> JSONResponse:
    """Imperatively update a task's state (called by the background agent)."""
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
        return JSONResponse(content={"status": "updated"})
    except Exception as exc:
        return api_error(500, "Could not update task", str(exc))


# ── Approval endpoints ────────────────────────────────────────────────

@app.post("/api/v1/approvals/approve")
def approve_operation(
    task_id: str,
    operation: str,
    user_id: str = "user_1",
) -> JSONResponse:
    """Mark a pending approval as approved.

    In a production system this would resume the LangGraph checkpoint
    with an interrupt payload.  Here we simply record the decision.
    """
    _ensure_backend()
    try:
        # Placeholder – real implementation would signal the graph.
        return JSONResponse(
            content={"status": "approved", "task_id": task_id, "operation": operation}
        )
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
        return JSONResponse(
            content={"status": "rejected", "task_id": task_id, "operation": operation}
        )
    except Exception as exc:
        return api_error(500, "Could not reject", str(exc))


# ── File endpoints ────────────────────────────────────────────────────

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


@app.get("/api/v1/projects/{project_id}/files/{filename}")
def download_project_file(project_id: str, filename: str, user_id: str = "user_1") -> FileResponse | JSONResponse:
    """Download a generated file."""
    _ensure_backend()
    try:
        content = workspace_manager.read_file(project_id, filename)
        if content is None:
            return api_error(404, "File not found")
        # Write to a temp file for download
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
    import uvicorn

    _init_backend()
    uvicorn.run("voidwalker.api:app", host="127.0.0.1", port=8000, reload=False)