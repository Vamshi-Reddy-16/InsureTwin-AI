from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.claims.models import ClaimAudit, ClaimCase
from app.core.config import settings

class ClaimStore:
    def __init__(self):
        self.db_path = Path(settings.document_storage_dir).parent / "insuretwin.sqlite3"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self):
        import sqlite3
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def _init(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS claim_cases (claim_id TEXT PRIMARY KEY, payload TEXT NOT NULL, version INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS claim_audits (audit_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, superseded INTEGER NOT NULL DEFAULT 0);
            """)

    def save_case(self, case: ClaimCase, version: int = 1):
        case.modified_at = datetime.now(timezone.utc)
        with self._connect() as db:
            db.execute("INSERT INTO claim_cases(claim_id,payload,version,deleted) VALUES(?,?,?,0) ON CONFLICT(claim_id) DO UPDATE SET payload=excluded.payload,version=excluded.version,deleted=0", (case.claim_id, json.dumps(case.model_dump(mode="json")), version))

    def get_case(self, claim_id: str) -> ClaimCase | None:
        with self._connect() as db: row = db.execute("SELECT payload FROM claim_cases WHERE claim_id=? AND deleted=0", (claim_id,)).fetchone()
        return ClaimCase.model_validate(json.loads(row["payload"])) if row else None

    def list_cases(self) -> list[ClaimCase]:
        with self._connect() as db: rows = db.execute("SELECT payload FROM claim_cases WHERE deleted=0 ORDER BY json_extract(payload,'$.modified_at') DESC").fetchall()
        return [ClaimCase.model_validate(json.loads(row["payload"])) for row in rows]

    def delete_case(self, claim_id: str):
        with self._connect() as db: db.execute("UPDATE claim_cases SET deleted=1 WHERE claim_id=?", (claim_id,))

    def save_audit(self, audit: ClaimAudit):
        with self._connect() as db:
            db.execute("UPDATE claim_audits SET superseded=1 WHERE claim_id=?", (audit.claim_id,))
            db.execute("INSERT INTO claim_audits(audit_id,claim_id,payload,created_at,superseded) VALUES(?,?,?,?,0)", (audit.audit_id, audit.claim_id, json.dumps(audit.model_dump(mode="json")), audit.created_at.isoformat()))

    def supersede_audits(self, claim_id: str):
        with self._connect() as db: db.execute("UPDATE claim_audits SET superseded=1 WHERE claim_id=?", (claim_id,))

    def get_audit(self, claim_id: str, audit_id: str | None = None) -> ClaimAudit | None:
        with self._connect() as db:
            row = db.execute("SELECT payload FROM claim_audits WHERE claim_id=? AND superseded=0 ORDER BY created_at DESC LIMIT 1", (claim_id,)).fetchone() if audit_id is None else db.execute("SELECT payload FROM claim_audits WHERE claim_id=? AND audit_id=?", (claim_id, audit_id)).fetchone()
        return ClaimAudit.model_validate(json.loads(row["payload"])) if row else None

    def list_audits(self, claim_id: str) -> list[ClaimAudit]:
        with self._connect() as db: rows = db.execute("SELECT payload FROM claim_audits WHERE claim_id=? ORDER BY created_at DESC", (claim_id,)).fetchall()
        return [ClaimAudit.model_validate(json.loads(row["payload"])) for row in rows]

claim_store = ClaimStore()
