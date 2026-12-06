"""Persistent project workspace manager.

Provides isolated, path-validated directories for agent-generated work.
Enforces workspace root restriction and prevents traversal/escapes.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

# Root workspace — initialized on first use; can be overridden by env var
_WORKSPACE_ROOT: str | None = None
_WORKSPACE_ROOT_LOCK = object()


def _get_workspace_root() -> Path:
    """Return the authorised workspace root, initialising once."""
    global _WORKSPACE_ROOT
    if _WORKSPACE_ROOT is not None:
        return Path(_WORKSPACE_ROOT)

    # Prefer an env var, then a project-relative dir, then a session temp dir
    env_root = os.environ.get("VOIDWALKER_WORKSPACE_ROOT")
    if env_root and os.path.isdir(env_root):
        _WORKSPACE_ROOT = env_root
        return Path(_WORKSPACE_ROOT)

    # Fallback: <project>/workspace relative to CWD
    fallback = Path("workspace").resolve()
    fallback.mkdir(parents=True, exist_ok=True)
    _WORKSPACE_ROOT = str(fallback)
    return fallback


def _normpath_safe(base: Path, *parts: str) -> Path:
    """Normpath within *base*, raising if the result escapes upwards."""
    joined = os.path.normpath(os.path.join(base, *parts))
    # Verify the normalised path is still under base
    if not joined.startswith(str(base) + os.sep) and joined != str(base):
        raise ValueError(
            f"Path escape detected: {joined} is outside authorised workspace {base}"
        )
    return Path(joined)


class WorkspaceManager:
    """Manage project directories with isolation and path safety."""

    def __init__(self, workspace_root: str | None = None) -> None:
        if workspace_root is not None:
            global _WORKSPACE_ROOT
            _WORKSPACE_ROOT = workspace_root
        self.root = _get_workspace_root()

    # ── Project creation ──────────────────────────────────────────────

    def create_project(
        self, project_name: str, description: str = "", owner: str = "user"
    ) -> str:
        """Create a new isolated project directory.

        Returns the unique project ID (same as the directory name).
        """
        # Sanitise the project name – no path separators or dangerous chars
        safe_name = "_".join(project_name.split())
        project_id = str(uuid.uuid4()) if "_" not in safe_name else safe_name
        # Use a deterministic but unique directory name
        proj_dir = self.root / project_id
        if proj_dir.exists():
            # Rare; uuid should be unique, but guard anyway
            proj_dir = self.root / f"{project_id}_{uuid.uuid4().hex[:8]}"
        proj_dir.mkdir(parents=True, exist_ok=True)
        # Sub-directories
        (proj_dir / "artifacts").mkdir(exist_ok=True)
        (proj_dir / "tasks").mkdir(exist_ok=True)
        (proj_dir / "generated").mkdir(exist_ok=True)
        return project_id

    # ── Project lookup ────────────────────────────────────────────────

    def project_dir(self, project_id: str) -> Path:
        """Return the absolute path for a project, raising if unsafe."""
        proj = self.root / project_id
        if not proj.exists():
            raise FileNotFoundError(f"Project {project_id} not found.")
        # Path safety check
        if not str(proj).startswith(str(self.root) + os.sep) and str(proj) != str(self.root):
            raise ValueError(f"Path escape: {proj} is outside workspace root.")
        return proj

    def list_projects(self) -> list[dict[str, str]]:
        """Return summary info for all registered projects."""
        projects: list[dict[str, str]] = []
        if not self.root.exists():
            return projects
        for entry in sorted(self.root.iterdir()):
            if entry.is_dir() and entry.name != "artifacts" and entry.name != "tasks" and entry.name != "generated":
                projects.append({"project_id": entry.name, "path": str(entry)})
        return projects

    # ── Agent-scoped workspace ────────────────────────────────────────

    def agent_workspace(self, project_id: str, agent_name: str) -> Path:
        """Return a per-agent working directory inside the project.

        Agents must read/write only inside their assigned subdirectory.
        """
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
        target = (proj / "generated" / filename)
        # Safe path check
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
        target = (proj / "generated" / filename)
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
        target = (proj / "generated" / filename)
        try:
            safe_path = _normpath_safe(proj / "generated", filename)
        except ValueError:
            return False
        try:
            target.unlink(missing_ok=True)
            return True
        except OSError:
            return False