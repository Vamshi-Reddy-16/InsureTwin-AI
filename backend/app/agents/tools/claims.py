from __future__ import annotations

from typing import Any

from app.claims.reconciliation_engine import reconcile
from app.claims.store import claim_store
from app.repositories.demo_repository import policy_model
from app.services.document_store import store
from app.auth.ownership import claim_owner

def _claim(claim_id: str):
    if claim_owner("claim", claim_id):
        raise ValueError("This private claim requires an authenticated agent context and cannot be accessed by an unscoped tool call.")
    case = claim_store.get_case(claim_id)
    if not case: raise ValueError("The active claim was not found or has been deleted.")
    return case

def get_claim_case(claim_id: str) -> dict[str, Any]: return _claim(claim_id).model_dump(mode="json")
def get_reviewed_hospital_bill(claim_id: str) -> dict[str, Any]:
    case = _claim(claim_id)
    if not case.hospital_bill: raise ValueError("No reviewed hospital bill is available for this claim.")
    return case.hospital_bill.model_dump(mode="json")
def get_reviewed_settlement(claim_id: str) -> dict[str, Any]:
    case = _claim(claim_id)
    if not case.settlement: raise ValueError("No reviewed settlement is available for this claim.")
    return case.settlement.model_dump(mode="json")
def get_claim_audit(claim_id: str) -> dict[str, Any]:
    _claim(claim_id)
    audit = claim_store.get_audit(claim_id)
    if not audit: raise ValueError("No audit has been run for this claim.")
    return audit.model_dump(mode="json")
def run_claim_reconciliation(claim_id: str) -> dict[str, Any]:
    case = _claim(claim_id)
    if case.human_review_status != "approved": raise ValueError("Human approval is required before reconciliation.")
    policy = policy_model()
    if case.approved_policy_version_id:
        version = store.get_policy_version(case.approved_policy_version_id)
        if not version: raise ValueError("The approved policy version is unavailable.")
        policy = version.structured_policy_data
    audit = reconcile(case, policy); claim_store.save_audit(audit)
    return audit.model_dump(mode="json")
def get_discrepancy_findings(claim_id: str) -> list[dict[str, Any]]:
    _claim(claim_id)
    audit=claim_store.get_audit(claim_id)
    return [x.model_dump(mode="json") for x in audit.findings] if audit else []
def compare_expected_actual_settlement(claim_id: str) -> dict[str, Any]:
    _claim(claim_id)
    audit = claim_store.get_audit(claim_id)
    if not audit: raise ValueError("No audit has been run for this claim.")
    return {"expected_insurer_contribution_paise": audit.expected_insurer_contribution_paise, "actual_approved_insurer_amount_paise": audit.actual_approved_insurer_amount_paise, "actual_paid_insurer_amount_paise": audit.actual_paid_insurer_amount_paise, "settlement_difference_paise": audit.settlement_difference_paise}
def get_missing_claim_information(claim_id: str) -> list[str]:
    case = _claim(claim_id); missing=[]
    if not case.hospital_bill: missing.append("reviewed hospital bill")
    if not case.settlement: missing.append("reviewed settlement")
    if case.human_review_status != "approved": missing.append("human approval")
    return missing

def retrieve_claim_evidence(claim_id: str, query: str = "") -> list[dict[str, Any]]:
    """Lexically retrieve only evidence attached to the active claim's reviewed inputs."""
    case = _claim(claim_id)
    q = query.lower().strip()
    results=[]
    for source_name, source in (("hospital_bill", case.hospital_bill), ("settlement", case.settlement)):
        if not source: continue
        evidence = list(source.evidence)
        if hasattr(source, "line_items"):
            evidence += [item.evidence for item in source.line_items if item.evidence]
        if hasattr(source, "deductions"):
            evidence += [item.evidence for item in source.deductions if item.evidence]
        for group in evidence:
            if isinstance(group, list):
                for item in group:
                    if item.document_id and (not store.get_document(item.document_id) or store.get_document(item.document_id)[0].status == "deleted"): continue
                    if not q or q in (item.quotation or "").lower(): results.append({"source_type":source_name, **item.model_dump(mode="json")})
            elif (not group.document_id or (store.get_document(group.document_id) and store.get_document(group.document_id)[0].status != "deleted")) and (not q or q in (group.quotation or "").lower()): results.append({"source_type":source_name, **group.model_dump(mode="json")})
    return results[:10]
