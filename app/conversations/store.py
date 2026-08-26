from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from app.config import settings

DEFAULT_TITLE = "New conversation"
TITLE_MAX_LEN = 60


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _truncate_title(text: str) -> str:
    text = " ".join(text.split())
    if len(text) <= TITLE_MAX_LEN:
        return text
    return text[:TITLE_MAX_LEN].rstrip() + "…"


class ConversationStore:
    """SQLite-backed store for conversations and their messages."""

    def __init__(self, db_path: str | None = None) -> None:
        path = Path(db_path or settings.conversations_db_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = Lock()

        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations TEXT,
                    refused INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)
            self._conn.commit()

    def create(self) -> dict:
        conv_id = str(uuid.uuid4())
        now = _now()
        with self._lock:
            self._conn.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, DEFAULT_TITLE, now, now),
            )
            self._conn.commit()
        return {"id": conv_id, "title": DEFAULT_TITLE, "created_at": now, "updated_at": now}

    def list(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get(self, conversation_id: str) -> dict | None:
        with self._lock:
            conv = self._conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if conv is None:
                return None
            msg_rows = self._conn.execute(
                "SELECT id, role, content, citations, refused, created_at FROM messages "
                "WHERE conversation_id = ? ORDER BY rowid ASC",
                (conversation_id,),
            ).fetchall()

        messages = [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "citations": json.loads(m["citations"]) if m["citations"] else None,
                "refused": bool(m["refused"]),
                "created_at": m["created_at"],
            }
            for m in msg_rows
        ]
        result = dict(conv)
        result["messages"] = messages
        return result

    def rename(self, conversation_id: str, title: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (title, _now(), conversation_id),
            )
            self._conn.commit()
        return cur.rowcount > 0

    def delete(self, conversation_id: str) -> bool:
        with self._lock:
            self._conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            cur = self._conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            self._conn.commit()
        return cur.rowcount > 0

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        citations: list[dict] | None = None,
        refused: bool = False,
    ) -> dict:
        msg_id = str(uuid.uuid4())
        now = _now()
        citations_json = json.dumps(citations) if citations else None

        with self._lock:
            existing_count = self._conn.execute(
                "SELECT COUNT(*) FROM messages WHERE conversation_id = ?", (conversation_id,)
            ).fetchone()[0]

            self._conn.execute(
                "INSERT INTO messages (id, conversation_id, role, content, citations, refused, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (msg_id, conversation_id, role, content, citations_json, int(refused), now),
            )

            if existing_count == 0 and role == "user":
                self._conn.execute(
                    "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                    (_truncate_title(content), now, conversation_id),
                )
            else:
                self._conn.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (now, conversation_id),
                )
            self._conn.commit()

        return {
            "id": msg_id,
            "role": role,
            "content": content,
            "citations": citations,
            "refused": refused,
            "created_at": now,
        }
