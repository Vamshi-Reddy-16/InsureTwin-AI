from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.repositories.demo_repository import policy_model
from app.services.document_store import store
from app.services.documents.pdf_processor import extract_page_text


@dataclass
class PolicyChunk:
    chunk_id: str
    policy_id: str
    policy_version_id: str
    document_id: str | None
    document_name: str | None
    clause_id: str | None
    page_number: int | None
    section_heading: str | None
    content: str
    source_type: str
    verification_status: str
    content_hash: str
    created_at: str

    def metadata(self) -> dict[str, Any]:
        return {"chunk_id": self.chunk_id, "policy_id": self.policy_id, "policy_version_id": self.policy_version_id, "document_id": self.document_id, "document_name": self.document_name, "clause_id": self.clause_id, "page_number": self.page_number, "section_heading": self.section_heading, "source_type": self.source_type, "verification_status": self.verification_status, "content_hash": self.content_hash, "created_at": self.created_at}


def _make_chunk(policy_id: str, version_id: str, content: str, *, document_id=None, document_name=None, clause_id=None, page_number=None, section_heading=None, source_type="policy_clause", verification_status="verified") -> PolicyChunk:
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    chunk_id = f"chunk-{digest[:20]}"
    return PolicyChunk(chunk_id, policy_id, version_id, document_id, document_name, clause_id, page_number, section_heading, content, source_type, verification_status, digest, datetime.now(timezone.utc).isoformat())


def chunks_for_policy_version(version_id: str) -> list[PolicyChunk]:
    version = store.get_policy_version(version_id)
    if not version:
        raise ValueError("Approved policy version not found.")
    chunks: list[PolicyChunk] = []
    model = version.structured_policy_data
    document_id = version.source_document_id
    document_name = None
    page_text: list[str] = []
    if document_id:
        document = store.get_document(document_id)
        if document and document[0].status != "deleted" and document[1].exists():
            document_name = document[0].original_filename
            page_text = extract_page_text(document[1].read_bytes())
    for clause in model.clauses:
        text = str(clause.get("source") or clause.get("value") or "").strip()
        if text:
            chunks.append(_make_chunk(model.policy_id, version_id, text, document_id=document_id, document_name=document_name, clause_id=clause.get("id"), page_number=clause.get("page"), section_heading=clause.get("title"), source_type="approved_document" if document_id else "synthetic_fixture", verification_status="verified"))
    # Preserve source page context for uploaded approved documents even where a
    # structured clause did not map to the page text.
    for page_number, text in enumerate(page_text, start=1):
        normalized = text.strip()
        if normalized and not any(chunk.page_number == page_number and chunk.content == normalized for chunk in chunks):
            chunks.append(_make_chunk(model.policy_id, version_id, normalized, document_id=document_id, document_name=document_name, page_number=page_number, source_type="approved_document", verification_status="verified"))
    return chunks


def demo_chunks() -> list[PolicyChunk]:
    model = policy_model()
    chunks = []
    for clause in model.clauses:
        content = str(clause.get("source") or clause.get("value") or "").strip()
        if content:
            chunks.append(_make_chunk(model.policy_id, "demo", content, clause_id=clause.get("id"), page_number=clause.get("page"), section_heading=clause.get("title"), source_type="synthetic_fixture"))
    return chunks

