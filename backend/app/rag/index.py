from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from typing import Any

from app.rag.chunking import PolicyChunk, chunks_for_policy_version, demo_chunks
from app.rag.embeddings import EMBEDDING_MODEL, EmbeddingProvider
from app.services.document_store import store


class LocalPolicyIndex:
    def __init__(self):
        self._initialize()

    def _initialize(self):
        with store._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS rag_chunks (
                chunk_id TEXT PRIMARY KEY,
                policy_id TEXT NOT NULL,
                policy_version_id TEXT NOT NULL,
                document_id TEXT,
                document_name TEXT,
                clause_id TEXT,
                page_number INTEGER,
                section_heading TEXT,
                content TEXT NOT NULL,
                source_type TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                embedding_model TEXT,
                embedding_dimensions INTEGER,
                embedding_json TEXT,
                indexed_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_rag_scope ON rag_chunks(policy_id, policy_version_id);
            CREATE INDEX IF NOT EXISTS idx_rag_clause ON rag_chunks(clause_id);
            CREATE TABLE IF NOT EXISTS rag_embedding_cache (
                content_hash TEXT NOT NULL,
                embedding_model TEXT NOT NULL,
                embedding_dimensions INTEGER NOT NULL,
                embedding_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (content_hash, embedding_model)
            );
            """)
            try:
                db.execute("ALTER TABLE rag_chunks ADD COLUMN owner_user_id TEXT")
            except Exception:
                pass

    def _stored(self, version_id: str, owner_user_id: str | None = None) -> list[dict[str, Any]]:
        with store._connect() as db:
            rows = db.execute("SELECT * FROM rag_chunks WHERE policy_version_id = ?", (version_id,)).fetchall()
        active = []
        for row in rows:
            if row["document_id"]:
                document = store.get_document(row["document_id"])
                if not document or document[0].status == "deleted" or not document[1].exists():
                    continue
            value=dict(row)
            if owner_user_id is not None and value.get("owner_user_id") not in {None, owner_user_id}: continue
            active.append(value)
        return active

    def index(self, version_id: str, use_embeddings: bool = True, owner_user_id: str | None = None) -> dict[str, Any]:
        chunks = demo_chunks() if version_id == "demo" else chunks_for_policy_version(version_id)
        provider = EmbeddingProvider() if use_embeddings else None
        live = bool(provider and provider.configured)
        embedding_model = None
        dimensions = None
        with store._connect() as db:
            db.execute("DELETE FROM rag_chunks WHERE policy_version_id = ? AND (owner_user_id IS ? OR owner_user_id = ?)", (version_id, owner_user_id, owner_user_id))
            for chunk in chunks:
                vector = None
                if provider and live:
                    cached = db.execute("SELECT embedding_json, embedding_dimensions FROM rag_embedding_cache WHERE content_hash = ? AND embedding_model = ?", (chunk.content_hash, provider.model)).fetchone()
                    if cached:
                        vector = json.loads(cached["embedding_json"])
                        embedding_model = provider.model
                        dimensions = cached["embedding_dimensions"]
                    else:
                        try:
                            embedded = provider.embed(chunk.content)
                            vector = embedded.vector
                            embedding_model = embedded.model
                            dimensions = embedded.dimensions
                            db.execute("INSERT OR REPLACE INTO rag_embedding_cache VALUES (?, ?, ?, ?, ?)", (chunk.content_hash, embedded.model, embedded.dimensions, json.dumps(vector), datetime.now(timezone.utc).isoformat()))
                        except Exception:
                            live = False
                db.execute("INSERT OR REPLACE INTO rag_chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (chunk.chunk_id, chunk.policy_id, chunk.policy_version_id, chunk.document_id, chunk.document_name, chunk.clause_id, chunk.page_number, chunk.section_heading, chunk.content, chunk.source_type, chunk.verification_status, chunk.content_hash, embedding_model, dimensions, json.dumps(vector) if vector else None, datetime.now(timezone.utc).isoformat(), owner_user_id))
        return {"policy_version_id": version_id, "chunk_count": len(chunks), "embedding_model": embedding_model, "dimensions": dimensions, "provider_status": "live" if live and embedding_model else "lexical_only", "indexed_at": datetime.now(timezone.utc).isoformat()}

    @staticmethod
    def _tokens(value: str) -> set[str]:
        return {token for token in re.findall(r"[a-z0-9₹]+", value.lower()) if len(token) > 1}

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        dot = sum(a * b for a, b in zip(left, right))
        norm_left = math.sqrt(sum(a * a for a in left))
        norm_right = math.sqrt(sum(b * b for b in right))
        return dot / (norm_left * norm_right) if norm_left and norm_right else 0.0

    def search(self, query: str, *, version_id: str = "demo", policy_id: str | None = None, limit: int = 5, owner_user_id: str | None = None) -> dict[str, Any]:
        if limit < 1 or limit > 10:
            raise ValueError("Retrieval limit must be between 1 and 10.")
        rows = self._stored(version_id, owner_user_id)
        if not rows:
            if owner_user_id is not None and version_id != "demo":
                return {"provider_status":"lexical_only","results":[]}
            self.index(version_id, use_embeddings=False, owner_user_id=owner_user_id)
            rows = self._stored(version_id, owner_user_id)
        if policy_id:
            rows = [row for row in rows if row["policy_id"] == policy_id]
        query_tokens = self._tokens(query)
        lexical: list[tuple[float, dict[str, Any]]] = []
        for row in rows:
            text_tokens = self._tokens(row["content"])
            overlap = len(query_tokens & text_tokens)
            requested_clauses = {match.upper() for match in re.findall(r"\bP-\d{2}\b", query.upper())}
            exact_bonus = 20 if row.get("clause_id") in requested_clauses else 0
            lexical.append((overlap + exact_bonus, row))
        lexical.sort(key=lambda item: (-item[0], item[1]["chunk_id"]))
        semantic: list[tuple[float, dict[str, Any]]] = []
        provider_status = "lexical_only"
        stored_with_vectors = [row for row in rows if row["embedding_json"]]
        if stored_with_vectors:
            try:
                query_vector = EmbeddingProvider().embed(query).vector
                semantic = sorted(((self._cosine(query_vector, json.loads(row["embedding_json"])), row) for row in stored_with_vectors), key=lambda item: (-item[0], item[1]["chunk_id"]))
                provider_status = "hybrid"
            except Exception:
                provider_status = "lexical_only"
        lexical_rank = {row["chunk_id"]: index + 1 for index, (_, row) in enumerate(lexical)}
        semantic_rank = {row["chunk_id"]: index + 1 for index, (_, row) in enumerate(semantic)}
        combined = []
        for row in rows:
            score = (1 / (60 + lexical_rank[row["chunk_id"]])) + (1 / (60 + semantic_rank[row["chunk_id"]])) if row["chunk_id"] in semantic_rank else 1 / (60 + lexical_rank[row["chunk_id"]])
            combined.append((score, row))
        combined.sort(key=lambda item: (-item[0], item[1]["chunk_id"]))
        return {"provider_status": provider_status, "results": [{"chunk_id": row["chunk_id"], "policy_id": row["policy_id"], "policy_version_id": row["policy_version_id"], "document_id": row["document_id"], "document_name": row["document_name"], "clause_id": row["clause_id"], "page_number": row["page_number"], "section_heading": row["section_heading"], "excerpt": row["content"], "source_type": row["source_type"], "verification_status": row["verification_status"], "retrieval_rank": index + 1} for index, (_, row) in enumerate(combined[:limit])]}

    def delete(self, version_id: str):
        with store._connect() as db:
            db.execute("DELETE FROM rag_chunks WHERE policy_version_id = ?", (version_id,))

    def status(self, version_id: str) -> dict[str, Any]:
        rows = self._stored(version_id)
        first = rows[0] if rows else None
        return {"policy_version_id": version_id, "chunk_count": len(rows), "embedding_model": first["embedding_model"] if first else None, "dimensions": first["embedding_dimensions"] if first else None, "provider_status": "live" if first and first["embedding_model"] else "lexical_only", "indexed_at": first["indexed_at"] if first else None}


index = LocalPolicyIndex()

