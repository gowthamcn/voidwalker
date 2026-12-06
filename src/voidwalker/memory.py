from __future__ import annotations

import os
import json
import sqlite3
import threading
import time
import uuid
from typing import Any, Optional


class MemoryError(Exception):
    pass


class MemoryDB:
    """Persistent SQLite-backed task and conversation memory with crash recovery.

    Features:
    - Task lifecycle tracking (creation -> running -> completion/failure).
    - Conversation history per task (agent activity).
    - Survival across application restarts (WAL mode + checkpoint).
    - User-scoped project isolation.
    - Corrupted-state detection and recovery.
    - No ORM dependency — pure SQL over sqlite3.
    - Configurable synchronous mode (NORMAL/FAST/FULL).
    """

    def __init__(self, db_path: str = "./memory.db", sync_mode: str = "NORMAL"):
        self._db_path = db_path
        self._sync_mode = sync_mode
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None
        self._init_db(db_path)

    def _init_db(self, db_path: str) -> None:
        db_dir = os.path.dirname(os.path.abspath(db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        # WAL mode provides concurrent read safety and crash recovery
        self._conn.execute("PRAGMA journal_mode=WAL")
        # sync_mode: NORMAL=fast, FULL=safe, FAST=off
        if self._sync_mode == "FULL":
            self._conn.execute("PRAGMA synchronous=FULL")
        elif self._sync_mode == "FAST":
            self._conn.execute("PRAGMA synchronous=OFF")
        else:
            self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(
            "CREATE TABLE IF NOT EXISTS conversations ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "task_id TEXT NOT NULL, "
            "user_id TEXT NOT NULL, "
            "agent_name TEXT NOT NULL, "
            "role TEXT, "
            "content TEXT NOT NULL, "
            "timestamp REAL NOT NULL, "
            "turn_number INTEGER NOT NULL)"
        )
        self._conn.executescript(
            "CREATE TABLE IF NOT EXISTS tasks ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "task_id TEXT UNIQUE NOT NULL, "
            "user_id TEXT NOT NULL, "
            "project_id TEXT, "
            "original_task TEXT NOT NULL, "
            "task_description TEXT, "
            "status TEXT NOT NULL DEFAULT 'pending', "
            "execution_plan TEXT, "
            "current_subtask TEXT, "
            "subtask_status TEXT DEFAULT 'pending', "
            "agent_activity TEXT DEFAULT '[]', "
            "started_at REAL, "
            "completed_at REAL, "
            "error TEXT, "
            "result TEXT, "
            "output TEXT, "
            "generated_artifacts TEXT DEFAULT '[]', "
            "created_at REAL NOT NULL, "
            "updated_at REAL NOT NULL)"
        )
        # Detect and recover from interrupted states
        self._recover_interrupted_states()

    def _recover_interrupted_states(self) -> None:
        """Detect tasks that were interrupted (e.g., status 'running' without completion)
        and mark them appropriately for recovery."""
        try:
            # Find tasks that might be stuck: status 'running' or 'executing' without completed_at
            cursor = self._conn.execute(
                "SELECT task_id, status, started_at, completed_at FROM tasks "
                "WHERE status IN ('running', 'executing') AND completed_at IS NULL"
            )
            stuck_rows = cursor.fetchall()
            for row in stuck_rows:
                task_id = row[0]
                # Mark as failed with error: "Interrupted — restart detected"
                self._conn.execute(
                    "UPDATE tasks SET status = ?, error = ?, updated_at = ? "
                    "WHERE task_id = ?",
                    ("failed", "Interrupted task detected on restart", time.time(), task_id),
                )
            # Also reset any tasks with status 'running' that have no agent activity
            cursor2 = self._conn.execute(
                "SELECT task_id FROM tasks WHERE status = 'running'"
            )
            stuck2 = cursor2.fetchall()
            for row in stuck2:
                task_id = row[0]
                self._conn.execute(
                    "UPDATE tasks SET status = ?, updated_at = ? WHERE task_id = ?",
                    ("pending", time.time(), task_id),
                )
        except sqlite3.Error:
            pass  # Best-effort recovery; don't crash on corruption

    def close(self) -> None:
        with self._lock:
            if self._conn:
                self._conn.close()
                self._conn = None

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor | None:
        with self._lock:
            if self._conn is None:
                return None
            cursor = self._conn.cursor()
            try:
                cursor.execute(sql, params)
                self._conn.commit()
                return cursor
            except sqlite3.Error:
                self._conn.rollback()
                return None

    # ── Task lifecycle ────────────────────────────────────────────────

    def create_task(
        self,
        task_id: str,
        user_id: str,
        project_id: str | None,
        original_task: str,
        task_description: str,
    ) -> None:
        """Register a new task in the persistent store."""
        self._execute(
            (
                "INSERT INTO tasks "
                "(task_id, user_id, project_id, original_task, "
                 "task_description, status, created_at, updated_at) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            ),
            (
                task_id,
                user_id,
                project_id,
                original_task,
                task_description,
                "pending",
                time.time(),
                time.time(),
            ),
        )

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        """Retrieve a task by its unique ID."""
        cursor = self._execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
        if cursor is None:
            return None
        row = cursor.fetchone()
        if row is None:
            return None
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row, strict=False))

    def update_task(
        self,
        task_id: str,
        *,
        status: str | None = None,
        current_subtask: str | None = None,
        subtask_status: str | None = None,
        agent_activity: str | None = None,
        error: str | None = None,
        result: str | None = None,
        output: str | None = None,
        generated_artifacts: list[str] | None = None,
        updated_at: bool = True,
    ) -> None:
        """Incrementally update a task's state."""
        sets: list[str] = []
        params: list[Any] = []

        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if current_subtask is not None:
            sets.append("current_subtask = ?")
            params.append(current_subtask)
        if subtask_status is not None:
            sets.append("subtask_status = ?")
            params.append(subtask_status)
        if agent_activity is not None:
            sets.append("agent_activity = ?")
            params.append(agent_activity)
        if error is not None:
            sets.append("error = ?")
            params.append(error)
        if result is not None:
            sets.append("result = ?")
            params.append(result)
        if output is not None:
            sets.append("output = ?")
            params.append(output)
        if generated_artifacts is not None:
            sets.append("generated_artifacts = ?")
            params.append(generated_artifacts)
        if updated_at:
            sets.append("updated_at = ?")
            params.append(time.time())

        if not sets:
            return

        params.append(task_id)
        sql = f"UPDATE tasks SET {', '.join(sets)} WHERE task_id = ?"
        self._execute(sql, tuple(params))

    # ── Conversation history ──────────────────────────────────────────

    def record_conversation(
        self,
        task_id: str,
        user_id: str,
        agent_name: str,
        role: str,
        content: str,
        turn_number: int = 1,
    ) -> None:
        """Record an agent's turn in a task's conversation history."""
        self._execute(
            (
                "INSERT INTO conversations "
                "(task_id, user_id, agent_name, role, content, timestamp, turn_number) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)"
            ),
            (task_id, user_id, agent_name, role, content, time.time(), turn_number),
        )

    def get_conversations(
        self,
        task_id: str | None = None,
        user_id: str | None = None,
        agent_name: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Retrieve conversation history, scoped by task and/or agent."""
        base = "SELECT * FROM conversations WHERE 1=1"
        params: list[Any] = []

        if task_id:
            base += " AND task_id = ?"
            params.append(task_id)
        if user_id:
            base += " AND user_id = ?"
            params.append(user_id)
        if agent_name:
            base += " AND agent_name = ?"
            params.append(agent_name)

        base += " ORDER BY turn_number LIMIT ?"
        params.append(limit)

        cursor = self._execute(base, tuple(params))
        if cursor is None:
            return []
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]

    # ── Project-scoped task queries ──────────────────────────────────

    def get_tasks_by_project(self, project_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """Return tasks belonging to a project, most recent first."""
        cursor = self._execute(
            "SELECT * FROM tasks WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
            (project_id, limit),
        )
        if cursor is None:
            return []
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]

    def get_recent_tasks(self, user_id: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        """Return recent tasks, optionally filtered by user."""
        base = "SELECT * FROM tasks WHERE 1=1"
        params: list[Any] = []

        if user_id:
            base += " AND user_id = ?"
            params.append(user_id)

        base += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        cursor = self._execute(base, tuple(params))
        if cursor is None:
            return []
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]

    # ── Utility ──────────────────────────────────────────────────────

    @staticmethod
    def _normalize_artifacts(val: Any) -> str:
        """Serialize artifacts list to JSON string for SQLite storage."""
        import json
        if isinstance(val, list):
            return json.dumps(val)
        return json.dumps(val) if val else "[]"

    @staticmethod
    def _parse_artifacts(val: str) -> list[str]:
        """Deserialize JSON string from SQLite back to list."""
        import json
        try:
            return json.loads(val) if val else []
        except (json.JSONDecodeError, TypeError):
            return []


def create_memory_db(db_path: str = "./memory.db", sync_mode: str = "NORMAL") -> MemoryDB:
    return MemoryDB(db_path, sync_mode=sync_mode)