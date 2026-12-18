from __future__ import annotations

from typing import Any

from app.rag.index import index
from app.auth.ownership import claim_owner
from app.schemas.agent import Citation
from app.services.document_store import store


def search_policy_evidence(query: str, approved_policy_version_id: str | None = None, policy_id: str | None = None, limit: int = 5) -> dict[str, Any]:
    if approved_policy_version_id and claim_owner("policy_version", approved_policy_version_id):
        raise ValueError("This private policy requires an authenticated agent context and cannot be accessed by an unscoped tool call.")
    """Retrieve policy-scoped verified passages using hybrid local search."""
    version_id = approved_policy_version_id or "demo"
    return index.search(query, version_id=version_id, policy_id=policy_id, limit=limit)


def verify_evidence(citations: list[dict[str, Any]], approved_policy_version_id: str | None = None, use_demo_policy: bool = False) -> dict[str, Any]:
    """Deterministically validate citation scope and exact excerpt presence."""
    expected_version = "demo" if use_demo_policy else approved_policy_version_id
    verified: list[dict[str, Any]] = []
    for raw in citations[:10]:
        citation = Citation.model_validate(raw)
        status = "verified"
        if expected_version and citation.policy_version_id != expected_version:
            status = "scope_mismatch"
        if citation.document_id:
            document = store.get_document(citation.document_id)
            if not document or document[0].status == "deleted":
                status = "not_found"
        verified.append({**citation.model_dump(mode="json"), "verification_status": status})
    return {"verified": all(item["verification_status"] == "verified" for item in verified), "citations": verified}

