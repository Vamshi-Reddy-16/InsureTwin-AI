from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
class ConversationStore:
    def __init__(self):
        self.db_path = Path(settings.document_storage_dir).parent / "insuretwin.sqlite3"
        self._initialize()

    def _connect(self):
        import sqlite3

        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS conversations (conversation_id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, context_payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS conversation_messages (message_id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL, metadata_payload TEXT NOT NULL)")

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def create(self, title: str, context: dict) -> dict:
        conversation_id = f"conv-{uuid4().hex[:12]}"
        now = self._now()
        with self._connect() as db:
            db.execute("INSERT INTO conversations VALUES (?, ?, ?, ?, ?)", (conversation_id, title, now, now, json.dumps(context)))
        return {"conversation_id": conversation_id, "title": title, "created_at": now, "updated_at": now, "message_count": 0, "context": context}

    def get(self, conversation_id: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM conversations WHERE conversation_id = ?", (conversation_id,)).fetchone()
            if not row:
                return None
            count = db.execute("SELECT COUNT(*) AS count FROM conversation_messages WHERE conversation_id = ?", (conversation_id,)).fetchone()["count"]
        return {"conversation_id": row["conversation_id"], "title": row["title"], "created_at": row["created_at"], "updated_at": row["updated_at"], "message_count": count, "context": json.loads(row["context_payload"])}

    def list(self) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT conversation_id FROM conversations ORDER BY updated_at DESC").fetchall()
        return [item for item in (self.get(row["conversation_id"]) for row in rows) if item]

    def update_context(self, conversation_id: str, context: dict):
        with self._connect() as db:
            db.execute("UPDATE conversations SET context_payload = ?, updated_at = ? WHERE conversation_id = ?", (json.dumps(context), self._now(), conversation_id))

    def add_message(self, conversation_id: str, role: str, text: str, metadata: dict | None = None) -> dict:
        message_id = f"msg-{uuid4().hex[:12]}"
        now = self._now()
        with self._connect() as db:
            db.execute("INSERT INTO conversation_messages VALUES (?, ?, ?, ?, ?, ?)", (message_id, conversation_id, role, text, now, json.dumps(metadata or {})))
            db.execute("UPDATE conversations SET updated_at = ? WHERE conversation_id = ?", (now, conversation_id))
        return {"message_id": message_id, "role": role, "text": text, "created_at": now, "metadata": metadata or {}}

    def messages(self, conversation_id: str, limit: int = 20) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM conversation_messages WHERE conversation_id = ? ORDER BY created_at DESC LIMIT ?", (conversation_id, limit)).fetchall()
        return [{"message_id": row["message_id"], "role": row["role"], "text": row["text"], "created_at": row["created_at"], "metadata": json.loads(row["metadata_payload"])} for row in reversed(rows)]

    def delete(self, conversation_id: str) -> bool:
        with self._connect() as db:
            found = db.execute("SELECT 1 FROM conversations WHERE conversation_id = ?", (conversation_id,)).fetchone()
            if not found:
                return False
            db.execute("DELETE FROM conversation_messages WHERE conversation_id = ?", (conversation_id,))
            db.execute("DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,))
        return True


conversation_store = ConversationStore()

