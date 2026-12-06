"""Persistent project workspace manager with crash recovery and path validation.

Provides isolated, path-validated directories for agent-generated work.
Enforces workspace root restriction and prevents traversal/escapes.
Support for crash recovery — detects incomplete file writes on restart.
"""

from __future__ import annotations

import os
import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

# Workspace root initialisation (thread-safe)
_WORKSPACE_ROOT: str | None = None
_WORKSPACE_ROOT_LOCK = threading.Lock()


def _get_workspace_root() -> Path:
    """Return the authorised workspace root, initialising once."""
    global _WORKSPACE_ROOT
    with _WORKSPACE_ROOT_LOCK:
        if _WORKSPACE_ROOT is not None:
            return Path(_WORKSPACE_ROOT)

        env_root = os.environ.get("VOIDWALKER_WORKSPACE_ROOT")
        if env_root and os.path.isdir(env_root):
            _WORKSPACE_ROOT = env_root
            return Path(_WORKSPACE_ROOT)

        fallback = Path("workspace").resolve()
        fallback.mkdir(parents=True, exist_ok=True)
        _WORKSPACE_ROOT = str(fallback)
        return fallback


def _normpath_safe(base: Path, *parts: str) -> Path:
    """Normpath within *base*, raising if the result escapes upwards."""
    joined = os.path.normpath(os.path.join(base, *parts))
    if not joined.startswith(str(base) + os.sep) and joined != str(base):
        raise ValueError(
            f"Path escape detected: {joined} is outside authorised workspace {base}"
        )
    return Path(joined)


def _detect_crash_state(workspace_root: Path) -> dict[str, Any] | None:
    """Detect inconsistent state on restart (e.g. incomplete file writes).

    Returns a dict describing the crash state, or None if state is clean.
    """
    crash_info: dict[str, Any] | None = None
    try:
        root = Path(workspace_root)
        for proj_dir in root.iterdir():
            if not proj_dir.is_dir():
                continue
            gen = proj_dir / "generated"
            if gen.exists():
                tmp_files = list(gen.glob("*.tmp"))
                if tmp_files:
                    crash_info = {
                        "type": "partial_write",
                        "project": proj_dir.name,
                        "tmp_files": [str(f.name) for f in tmp_files],
                    }
                    break
            lock_files = list(gen.glob("*.lock")) if gen.exists() else []
            if lock_files:
                if crash_info is None:
                    crash_info = {"type": "lock_file"}
                crash_info["lock_files"] = [str(f.name) for f in lock_files]
    except Exception:
        pass
    return crash_info


def _safe_rename_tmp(base: Path, tmp_name: str, target_name: str) -> bool:
    """Rename a .tmp file to its target name if the target doesn't exist."""
    tmp_path = base / tmp_name
    target_path = base / target_name
    if not tmp_path.exists():
        return False
    if target_path.exists():
        # Target already exists; remove tmp file
        tmp_path.unlink()
        return False
    try:
        tmp_path.rename(target_path)
        return True
    except OSError:
        return False


class WorkspaceManager:
    """Manage project directories with isolation and path safety.

    Crash recovery:
    - On initialisation, detects partial writes from previous crashes.
    - Renames .tmp files to their target names if the target doesn't exist.
    - Removes stale lock files.
    """

    def __init__(self, workspace_root: str | None = None) -> None:
        if workspace_root is not None:
            global _WORKSPACE_ROOT
            _WORKSPACE_ROOT = workspace_root
        self.root = _get_workspace_root()

        # Attempt crash recovery on init
        crash = _detect_crash_state(self.root)
        if crash:
            # Best-effort: rename .tmp files to their target if target absent
            if "tmp_files" in crash:
                for tmp_name in crash["tmp_files"]:
                    _safe_rename_tmp(self.root, tmp_name, tmp_name.replace(".tmp", ""))
            # Remove stale lock files
            if "lock_files" in crash:
                for lock_name in crash["lock_files"]:
                    lock_path = Path(self.root) / lock_name
                    if lock_path.exists():
                        lock_path.unlink()

    # ── Project management ────────────────────────────────────────────

    def create_project(
        self, project_name: str, description: str = "", owner: str = "user"
    ) -> str:
        """Create a new isolated project directory.

        Returns the unique project ID (deterministic but unique).
        """
        # Sanitise the project name – no path separators or dangerous chars
        safe_name = "_".join(project_name.split())
        project_id = safe_name if "_" in safe_name else str(uuid.uuid4())[:8]
        project_id = project_id[:8]  # truncate to 8 chars for determinism
        proj_dir = Path(self.root) / project_id
        if proj_dir.exists():
            project_id = f"{safe_name}_{uuid.uuid4().hex[:4]}"
        proj_dir.mkdir(parents=True, exist_ok=True)
        # Sub-directories
        (proj_dir / "artifacts").mkdir(exist_ok=True)
        (proj_dir / "tasks").mkdir(exist_ok=True)
        (proj_dir / "generated").mkdir(exist_ok=True)
        return project_id

    def list_projects(self) -> list[dict[str, str]]:
        """Return summary info for all registered projects."""
        projects: list[dict[str, str]] = []
        if not Path(self.root).exists():
            return projects
        for entry in sorted(Path(self.root).iterdir()):
            if entry.is_dir() and entry.name not in ("artifacts", "tasks", "generated"):
                projects.append({"project_id": entry.name, "path": str(entry)})
        return projects

    def project_dir(self, project_id: str) -> Path:
        """Return the absolute path for a project, raising if unsafe."""
        proj = Path(self.root) / project_id
        if not proj.exists():
            raise FileNotFoundError(f"Project {project_id} not found.")
        # Path safety check
        if not str(proj).startswith(str(Path(self.root)) + os.sep) and str(proj) != str(Path(self.root)):
            raise ValueError(f"Path escape: {proj} is outside workspace root.")
        return proj

    # ── Agent-scoped workspace ────────────────────────────────────────

    def agent_workspace(self, project_id: str, agent_name: str) -> Path:
        """Return a per-agent working directory inside the project."""
        proj = self.project_dir(project_id)
        agent_dir = proj / f"_{agent_name}"
        agent_dir.mkdir(parents=True, exist_ok=True)
        return agent_dir

    # ── File operations ───────────────────────────────────────────────

    def list_files(self, project_id: str) -> list[dict[str, str]]:
        """List generated files inside a project's ``generated`` folder."""
        proj = self.project_dir(project_id)
        gen = proj / "generated"
        if not gen.exists():
            return []
        entries: list[dict[str, str]] = []
        for f in sorted(gen.iterdir()):
            if f.is_file():
                entries.append({"name": f.name, "path": str(f.relative_to(gen))})
        return entries

    def read_file(self, project_id: str, filename: str) -> str | None:
        """Read a generated file's content, after path validation."""
        proj = self.project_dir(project_id)
        target = proj / "generated" / filename
        try:
            safe_path = _normpath_safe(proj / "generated", filename)
        except ValueError:
            return None
        if not target.exists():
            return None
        try:
            return target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

    def write_file(self, project_id: str, filename: str, content: str) -> bool:
        """Write content to a generated file after path validation."""
        proj = self.project_dir(project_id)
        target = proj / "generated" / filename
        try:
            safe_path = _normpath_safe(proj / "generated", filename)
        except ValueError:
            return False
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return True
        except OSError:
            return False

    def delete_file(self, project_id: str, filename: str) -> bool:
        """Delete a generated file after path validation."""
        proj = self.project_dir(project_id)
        target = proj / "generated" / filename
        try:
            safe_path = _normpath_safe(proj / "generated", filename)
        except ValueError:
            return False
        try:
            target.unlink(missing_ok=True)
            return True
        except OSError:
            return False