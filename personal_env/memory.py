"""Channel memory stored in a local SQLite file."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from personal_env.config import DATA, ensure_runtime_dirs


def _connect() -> sqlite3.Connection:
    ensure_runtime_dirs()
    connection = sqlite3.connect(DATA / "memory.sqlite")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS turns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    return connection


def remember(channel_id: str, role: str, content: str) -> None:
    text = (content or "").strip()
    if not text:
        return
    with _connect() as connection:
        connection.execute(
            "INSERT INTO turns (channel_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (str(channel_id), role, text[:8000], datetime.now(timezone.utc).isoformat()),
        )


def recent(channel_id: str, limit: int = 8) -> list[tuple[str, str]]:
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT role, content FROM turns
            WHERE channel_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (str(channel_id), limit),
        ).fetchall()
    rows.reverse()
    return [(role, content) for role, content in rows]


def format_history(channel_id: str, limit: int = 6) -> str:
    lines = [f"{role}: {content}" for role, content in recent(channel_id, limit)]
    return "\n".join(lines)
