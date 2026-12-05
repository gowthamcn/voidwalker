from __future__ import annotations

import os
import sqlite3
import threading
import time
from typing import Any


class MemoryError(Exception):
    pass


class MemoryDB:
    def __init__(self, db_path: str = "./memory.db"):
        self._db_path = db_path
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None
        self._init_db(db_path)

    def _init_db(self, db_path: str) -> None:
        db_dir = os.path.dirname(os.path.abspath(db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(
            "CREATE TABLE IF NOT EXISTS conversations "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "task_id TEXT NOT NULL, "
            "agent_name TEXT NOT NULL, "
            "role TEXT, "
            "content TEXT NOT NULL, "
            "timestamp REAL NOT NULL, "
            "turn_number INTEGER NOT NULL);"
        )
        self._conn.executescript(
            "CREATE TABLE IF NOT EXISTS tasks "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "task_id TEXT UNIQUE NOT NULL, "
            "status TEXT NOT NULL DEFAULT 'pending', "
            "result TEXT, "
            "error TEXT, "
            "output TEXT, "
            "created_at REAL NOT NULL, "
            "updated_at REAL NOT NULL);"
        )
    def close(self) -> None:
        with self._lock:
            if self._conn:
                self._conn.close()
                self._conn = None

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            if self._conn is None:
                return None
            cursor = self._conn.cursor()
            try:
                cursor.execute(sql, params)
                self._conn.commit()
            except sqlite3.Error:
                self._conn.rollback()
            else:
                return cursor

    def record_conversation(
        self,
        task_id: str,
        agent_name: str,
        role: str,
        content: str,
        turn_number: int = 1,
    ) -> None:
        self._execute(
            "INSERT INTO conversations (task_id, agent_name, role, content, timestamp, turn_number) VALUES (?, ?, ?, ?, ?, ?)",
            (task_id, agent_name, role, content, time.time(), turn_number),
        )

    def get_conversations(
        self,
        task_id: str | None = None,
        agent_name: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if task_id and agent_name:
            cursor = self._execute(
                "SELECT * FROM conversations WHERE task_id = ? AND agent_name = ? ORDER BY turn_number LIMIT ?",
                (task_id, agent_name, limit),
            )
        elif task_id:
            cursor = self._execute(
                "SELECT * FROM conversations WHERE task_id = ? ORDER BY turn_number LIMIT ?",
                (task_id, limit),
            )
        elif agent_name:
            cursor = self._execute(
                "SELECT * FROM conversations WHERE agent_name = ? ORDER BY turn_number LIMIT ?",
                (agent_name, limit),
            )
        else:
            cursor = self._execute(
                "SELECT * FROM conversations ORDER BY turn_number DESC LIMIT ?",
                (limit,),
            )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]

    def record_task(
        self,
        task_id: str,
        status: str = "pending",
        result: str | None = None,
        error: str | None = None,
        output: str | None = None,
    ) -> None:
        self._execute(
            "INSERT INTO tasks (task_id, status, result, error, output, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task_id, status, result, error, output, time.time(), time.time()),
        )

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        cursor = self._execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
        row = cursor.fetchone()
        if row is None:
            return None
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row, strict=False))

    def get_recent_tasks(self, limit: int = 20) -> list[dict[str, Any]]:
        cursor = self._execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,))
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]


def create_memory_db(db_path: str = "./memory.db") -> MemoryDB:
    return MemoryDB(db_path)
