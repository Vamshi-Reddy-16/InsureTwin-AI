from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.core.migrations import connect as identity_connect
from app.schemas.document import DocumentMetadata
from app.schemas.extraction import ExtractionJob, PolicyExtraction
from app.schemas.policy_review import PolicyDraft, PolicyVersion


class DocumentStore:
    def __init__(self, root: str | None = None):
        self.root = Path(root or settings.document_storage_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root.parent / "insuretwin.sqlite3"
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (document_id TEXT PRIMARY KEY, original_filename TEXT NOT NULL, content_type TEXT NOT NULL, size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, page_count INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, extraction_id TEXT, file_path TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS extractions (extraction_id TEXT PRIMARY KEY, document_id TEXT NOT NULL, status TEXT NOT NULL, provider TEXT NOT NULL, model TEXT, draft_id TEXT, error_code TEXT, error_message TEXT, payload TEXT);
            CREATE TABLE IF NOT EXISTS drafts (draft_id TEXT PRIMARY KEY, document_id TEXT, status TEXT NOT NULL, provider TEXT NOT NULL, payload TEXT NOT NULL, version INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS policy_versions (version_id TEXT PRIMARY KEY, policy_id TEXT NOT NULL, source_document_id TEXT, created_at TEXT NOT NULL, policy_payload TEXT NOT NULL, provenance_payload TEXT NOT NULL, manual_edits_payload TEXT NOT NULL, review_status TEXT NOT NULL, approval_status TEXT NOT NULL);
            """)
            unique_hash_index = False
            for index in db.execute("PRAGMA index_list(documents)").fetchall():
                if index[2]:
                    columns = [item[2] for item in db.execute(f"PRAGMA index_info('{index[1]}')").fetchall()]
                    unique_hash_index = columns == ["sha256"]
                    if unique_hash_index:
                        break
            if unique_hash_index:
                db.executescript("""
                CREATE TABLE documents_without_global_hash_unique (document_id TEXT PRIMARY KEY, original_filename TEXT NOT NULL, content_type TEXT NOT NULL, size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, page_count INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, extraction_id TEXT, file_path TEXT NOT NULL);
                INSERT INTO documents_without_global_hash_unique SELECT document_id,original_filename,content_type,size_bytes,sha256,page_count,status,created_at,extraction_id,file_path FROM documents;
                DROP TABLE documents;
                ALTER TABLE documents_without_global_hash_unique RENAME TO documents;
                """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_documents_sha256 ON documents(sha256)")

    def create_document(self, filename: str, content_type: str, content: bytes, metadata) -> DocumentMetadata:
        document_id = f"doc-{uuid4().hex[:12]}"
        path = self.root / f"{document_id}.pdf"
        path.write_bytes(content)
        created_at = datetime.now(timezone.utc)
        safe_filename = Path(filename).name or "policy.pdf"
        try:
            with self._connect() as db:
                db.execute("INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (document_id, safe_filename, content_type, metadata.size_bytes, metadata.sha256, metadata.page_count, "ready", created_at.isoformat(), None, str(path)))
        except Exception:
            if path.exists():
                path.unlink()
            raise
        return DocumentMetadata(document_id=document_id, original_filename=safe_filename, content_type=content_type, size_bytes=metadata.size_bytes, sha256=metadata.sha256, page_count=metadata.page_count, status="ready", created_at=created_at)

    def duplicate_id(self, digest: str) -> str | None:
        return self.duplicate_id_for_user(digest, None)

    def duplicate_id_for_user(self, digest: str, user_id: str | None) -> str | None:
        with self._connect() as db:
            if user_id:
                row = db.execute("""SELECT d.document_id FROM documents d
                    JOIN resource_ownership o ON o.resource_type='document' AND o.resource_id=d.document_id
                    WHERE d.sha256 = ? AND d.status != 'deleted' AND o.user_id=?""", (digest, user_id)).fetchone()
            else:
                row = db.execute("""SELECT d.document_id FROM documents d
                    WHERE d.sha256 = ? AND d.status != 'deleted'
                    AND NOT EXISTS (SELECT 1 FROM resource_ownership o WHERE o.resource_type='document' AND o.resource_id=d.document_id)""", (digest,)).fetchone()
        return row["document_id"] if row else None

    def list_documents(self, user_id: str | None) -> list[dict]:
        with self._connect() as db:
            if user_id:
                rows = db.execute("""SELECT d.* FROM documents d
                    JOIN resource_ownership o ON o.resource_type='document' AND o.resource_id=d.document_id
                    WHERE o.user_id=? AND d.status != 'deleted' ORDER BY d.created_at DESC""", (user_id,)).fetchall()
            else:
                rows = db.execute("""SELECT d.* FROM documents d
                    WHERE d.status != 'deleted' AND NOT EXISTS (SELECT 1 FROM resource_ownership o WHERE o.resource_type='document' AND o.resource_id=d.document_id)
                    ORDER BY d.created_at DESC""").fetchall()
            return [self._document_state(db, row) for row in rows]

    def document_state(self, document_id: str, user_id: str | None) -> dict | None:
        with self._connect() as db:
            if user_id:
                row = db.execute("""SELECT d.* FROM documents d JOIN resource_ownership o
                    ON o.resource_type='document' AND o.resource_id=d.document_id
                    WHERE d.document_id=? AND d.status != 'deleted' AND o.user_id=?""", (document_id, user_id)).fetchone()
            else:
                row = db.execute("""SELECT d.* FROM documents d WHERE d.document_id=? AND d.status != 'deleted'
                    AND NOT EXISTS (SELECT 1 FROM resource_ownership o WHERE o.resource_type='document' AND o.resource_id=d.document_id)""", (document_id,)).fetchone()
            return self._document_state(db, row) if row else None

    def _document_state(self, db, row) -> dict:
        extraction = db.execute("SELECT * FROM extractions WHERE document_id=? ORDER BY rowid DESC LIMIT 1", (row["document_id"],)).fetchone()
        draft = db.execute("SELECT draft_id,status,version FROM drafts WHERE document_id=? ORDER BY rowid DESC LIMIT 1", (row["document_id"],)).fetchone()
        metadata = DocumentMetadata(document_id=row["document_id"], original_filename=row["original_filename"], content_type=row["content_type"], size_bytes=row["size_bytes"], sha256=row["sha256"], page_count=row["page_count"], status=row["status"], created_at=datetime.fromisoformat(row["created_at"]), extraction_id=extraction["extraction_id"] if extraction else row["extraction_id"])
        return {"document": metadata.model_dump(mode="json"), "extraction": self._extraction_summary(extraction), "draft": dict(draft) if draft else None}

    @staticmethod
    def _extraction_summary(row):
        if not row:
            return None
        return {"extraction_id": row["extraction_id"], "status": row["status"], "provider": row["provider"], "model": row["model"], "draft_id": row["draft_id"], "error_code": row["error_code"], "error_message": row["error_message"]}

    def reset_unowned_demo_documents(self) -> int:
        with self._connect() as db:
            rows = db.execute("""SELECT d.document_id,d.file_path FROM documents d
                WHERE d.status != 'deleted' AND NOT EXISTS (SELECT 1 FROM resource_ownership o WHERE o.resource_type='document' AND o.resource_id=d.document_id)""").fetchall()
            for row in rows:
                Path(row["file_path"]).unlink(missing_ok=True)
                db.execute("DELETE FROM extractions WHERE document_id=?", (row["document_id"],))
                db.execute("DELETE FROM drafts WHERE document_id=?", (row["document_id"],))
                db.execute("DELETE FROM policy_versions WHERE source_document_id=?", (row["document_id"],))
                db.execute("DELETE FROM documents WHERE document_id=?", (row["document_id"],))
            return len(rows)

    def get_document(self, document_id: str) -> tuple[DocumentMetadata, Path] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM documents WHERE document_id = ?", (document_id,)).fetchone()
        if not row:
            return None
        return DocumentMetadata(document_id=row["document_id"], original_filename=row["original_filename"], content_type=row["content_type"], size_bytes=row["size_bytes"], sha256=row["sha256"], page_count=row["page_count"], status=row["status"], created_at=datetime.fromisoformat(row["created_at"]), extraction_id=row["extraction_id"]), Path(row["file_path"])

    def mark_deleted(self, document_id: str):
        document = self.get_document(document_id)
        if document:
            _, path = document
            if path.exists(): path.unlink()
            with self._connect() as db: db.execute("UPDATE documents SET status = 'deleted' WHERE document_id = ?", (document_id,))

    def create_extraction(self, document_id: str, provider: str, model: str | None) -> ExtractionJob:
        extraction_id = f"ext-{uuid4().hex[:12]}"
        with self._connect() as db:
            db.execute("INSERT INTO extractions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (extraction_id, document_id, "queued", provider, model, None, None, None, None))
            db.execute("UPDATE documents SET extraction_id=?, status='extracting' WHERE document_id=?", (extraction_id, document_id))
        return ExtractionJob(extraction_id=extraction_id, document_id=document_id, status="queued", provider=provider, model=model)

    def update_extraction(self, extraction_id: str, **fields):
        allowed = {"status", "draft_id", "error_code", "error_message", "payload", "provider", "model"}
        fields = {key: value for key, value in fields.items() if key in allowed}
        if not fields: return
        query = ", ".join(f"{key} = ?" for key in fields)
        with self._connect() as db: db.execute(f"UPDATE extractions SET {query} WHERE extraction_id = ?", (*fields.values(), extraction_id))
        if fields.get("status") in {"succeeded", "failed", "incomplete"}:
            with self._connect() as db:
                db.execute("UPDATE documents SET status=? WHERE extraction_id=?", ("extracted" if fields["status"] == "succeeded" else "failed", extraction_id))

    def get_extraction(self, extraction_id: str) -> ExtractionJob | None:
        with self._connect() as db: row = db.execute("SELECT * FROM extractions WHERE extraction_id = ?", (extraction_id,)).fetchone()
        if not row: return None
        payload = json.loads(row["payload"]) if row["payload"] else None
        return ExtractionJob(extraction_id=row["extraction_id"], document_id=row["document_id"], status=row["status"], provider=row["provider"], model=row["model"], draft_id=row["draft_id"], error_code=row["error_code"], error_message=row["error_message"], extraction=PolicyExtraction.model_validate(payload) if payload else None)

    def create_draft(self, document_id: str | None, provider: str, extraction: PolicyExtraction, executable_policy=None) -> PolicyDraft:
        draft_id = f"draft-{uuid4().hex[:12]}"
        draft = PolicyDraft(draft_id=draft_id, document_id=document_id, status="needs_review", extraction_provider=provider, extraction=extraction, executable_policy=executable_policy, version=1, change_history=[], original_extraction=extraction.model_copy(deep=True), manual_edits=[])
        with self._connect() as db: db.execute("INSERT INTO drafts VALUES (?, ?, ?, ?, ?, ?)", (draft_id, document_id, draft.status, provider, json.dumps(draft.model_dump(mode="json")), 1))
        return draft

    def get_draft(self, draft_id: str) -> PolicyDraft | None:
        with self._connect() as db: row = db.execute("SELECT payload FROM drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        return PolicyDraft.model_validate(json.loads(row["payload"])) if row else None

    def save_draft(self, draft: PolicyDraft):
        with self._connect() as db: db.execute("UPDATE drafts SET status = ?, payload = ?, version = ? WHERE draft_id = ?", (draft.status, json.dumps(draft.model_dump(mode="json")), draft.version, draft.draft_id))

    def create_policy_version(self, draft: PolicyDraft) -> PolicyVersion:
        if not draft.executable_policy:
            raise ValueError("An executable policy is required for approval.")
        version_id = f"version-{uuid4().hex[:12]}"
        created_at = datetime.now(timezone.utc).isoformat()
        provenance = {"provider": draft.extraction_provider, "draft_id": draft.draft_id, "document_id": draft.document_id, "model": draft.extraction.provider.value}
        version = PolicyVersion(policy_id=draft.executable_policy.policy_id, version_id=version_id, source_document_id=draft.document_id, created_at=created_at, structured_policy_data=draft.executable_policy, extraction_provenance=provenance, manual_edits=draft.manual_edits, review_status="approved")
        with self._connect() as db:
            db.execute("INSERT INTO policy_versions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (version.version_id, version.policy_id, version.source_document_id, version.created_at, json.dumps(version.structured_policy_data.model_dump(mode="json")), json.dumps(version.extraction_provenance), json.dumps(version.manual_edits), version.review_status, version.approval_status))
        return version

    def list_policy_versions(self, policy_id: str) -> list[PolicyVersion]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM policy_versions WHERE policy_id = ? AND approval_status = 'approved' ORDER BY created_at DESC", (policy_id,)).fetchall()
        return [PolicyVersion(policy_id=row["policy_id"], version_id=row["version_id"], source_document_id=row["source_document_id"], created_at=row["created_at"], structured_policy_data=json.loads(row["policy_payload"]), extraction_provenance=json.loads(row["provenance_payload"]), manual_edits=json.loads(row["manual_edits_payload"]), review_status=row["review_status"]) for row in rows]

    def get_policy_version(self, version_id: str) -> PolicyVersion | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM policy_versions WHERE version_id = ? AND approval_status = 'approved'", (version_id,)).fetchone()
        if not row:
            return None
        return PolicyVersion(policy_id=row["policy_id"], version_id=row["version_id"], source_document_id=row["source_document_id"], created_at=row["created_at"], structured_policy_data=json.loads(row["policy_payload"]), extraction_provenance=json.loads(row["provenance_payload"]), manual_edits=json.loads(row["manual_edits_payload"]), review_status=row["review_status"])


store = DocumentStore()

