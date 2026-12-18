from __future__ import annotations

import csv
import io
import json
from fastapi import APIRouter, File, HTTPException, UploadFile, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.claims.models import ClaimCase, HospitalBill, Settlement
from app.claims.reconciliation_engine import reconcile
from app.claims.store import claim_store
from app.repositories.demo_repository import policy_model, scenarios, estimate_from_scenario
from app.services.simulation_service import simulate
from app.services.document_store import store
from app.services.documents.document_validator import DocumentValidationError, validate_pdf
from app.core.config import settings
from app.auth.ownership import assign, require_owned, session_for
from app.claims.extraction import HospitalBillExtraction, SettlementExtraction
from app.claims.extraction_service import bill_review_model, demo_claim_extraction, extract_claim_document, settlement_review_model
from app.services.ai.provider import ExtractionProviderError

router = APIRouter(prefix="/v1/claims", tags=["claims"])

class ClaimCreate(BaseModel):
    approved_policy_id: str = "insuretwin-demo-policy"
    approved_policy_version_id: str | None = None
    title: str = Field(default="New claim audit", min_length=1, max_length=160)
    claim_reference: str | None = None
    previous_simulation_id: str | None = None

class ClaimReview(BaseModel):
    hospital_bill: HospitalBill | None = None
    settlement: Settlement | None = None
    human_review_status: str = "reviewed"
    manual_override_reason: str | None = None

class ExtractRequest(BaseModel):
    document_type: str
    consent_to_gemini: bool = False
    mode: str = "live"

def _case_or_404(claim_id: str, request: Request | None = None) -> ClaimCase:
    if request is not None: require_owned(request, "claim", claim_id)
    case = claim_store.get_case(claim_id)
    if not case: raise HTTPException(404, {"code":"CLAIM_NOT_FOUND","message":"Claim case not found."})
    return case

@router.post("", response_model=ClaimCase, status_code=201)
def create_claim(request: ClaimCreate, http_request: Request):
    if request.approved_policy_version_id:
        require_owned(http_request, "policy_version", request.approved_policy_version_id)
        version = store.get_policy_version(request.approved_policy_version_id)
        if not version or version.policy_id != request.approved_policy_id:
            raise HTTPException(422, {"code":"POLICY_CLAIM_MISMATCH","message":"The selected approved policy version does not belong to the selected policy."})
    case = ClaimCase(approved_policy_id=request.approved_policy_id, approved_policy_version_id=request.approved_policy_version_id, previous_simulation_id=request.previous_simulation_id, title=request.title, claim_reference=request.claim_reference)
    claim_store.save_case(case)
    if (session := session_for(http_request)): assign("claim", case.claim_id, session["user_id"])
    return case

@router.get("", response_model=list[ClaimCase])
def list_claims(request: Request):
    session=session_for(request)
    cases=claim_store.list_cases()
    if not session: return cases
    from app.auth.ownership import claim_owner
    return [case for case in cases if claim_owner("claim",case.claim_id) in {None,session["user_id"]}]

@router.get("/{claim_id}", response_model=ClaimCase)
def get_claim(claim_id: str, request: Request): return _case_or_404(claim_id,request)

@router.patch("/{claim_id}", response_model=ClaimCase)
def patch_claim(claim_id: str, request: ClaimCreate, http_request: Request):
    case = _case_or_404(claim_id,http_request)
    case.title, case.claim_reference = request.title, request.claim_reference
    claim_store.save_case(case)
    return case

@router.delete("/{claim_id}", status_code=204)
def delete_claim(claim_id: str, request: Request):
    _case_or_404(claim_id,request); claim_store.delete_case(claim_id)

@router.post("/{claim_id}/documents")
async def upload_claim_document(claim_id: str, document_type: str, http_request: Request, file: UploadFile = File(...)):
    case = _case_or_404(claim_id,http_request)
    if document_type not in {"hospital_bill", "settlement_letter", "deduction_statement"}:
        raise HTTPException(422, {"code":"UNSUPPORTED_DOCUMENT_TYPE","message":"Use hospital_bill, settlement_letter or deduction_statement."})
    content = await file.read(settings.document_max_size_bytes + 1)
    try:
        metadata = validate_pdf(content, file.filename or "claim-document.pdf", file.content_type, settings.document_max_size_bytes, settings.document_max_pages)
    except DocumentValidationError as exc:
        raise HTTPException(422, {"code": exc.code, "message": str(exc)}) from exc
    session = session_for(http_request)
    duplicate = store.duplicate_id_for_user(metadata.sha256, session["user_id"] if session else None)
    if duplicate:
        raise HTTPException(409, {"code":"DUPLICATE_DOCUMENT","message":"This document is already in this workspace.","document_id":duplicate})
    document = store.create_document(file.filename or "claim-document.pdf", file.content_type or "application/pdf", content, metadata)
    if session:
        assign("document", document.document_id, session["user_id"])
    if document_type == "hospital_bill": case.hospital_bill_document_id = document.document_id
    elif document_type in {"settlement_letter", "deduction_statement"}: case.settlement_letter_document_id = document.document_id
    case.status = "documents_uploaded"; claim_store.save_case(case)
    return {"document": document.model_dump(mode="json"), "claim_id": claim_id, "document_type": document_type}

@router.delete("/{claim_id}/documents/{document_id}", status_code=204)
def delete_claim_document(claim_id: str, document_id: str, request: Request):
    case = _case_or_404(claim_id,request)
    if document_id not in {case.hospital_bill_document_id, case.settlement_letter_document_id}:
        raise HTTPException(404, {"code":"CLAIM_DOCUMENT_NOT_FOUND","message":"The document is not associated with this claim."})
    if not store.get_document(document_id): raise HTTPException(404, {"code":"DOCUMENT_NOT_FOUND","message":"Document not found."})
    store.mark_deleted(document_id)
    if case.hospital_bill_document_id == document_id: case.hospital_bill_document_id = None; case.hospital_bill = None; case.extracted_hospital_bill = None
    if case.settlement_letter_document_id == document_id: case.settlement_letter_document_id = None; case.settlement = None; case.extracted_settlement = None
    case.status = "draft"; case.human_review_status = "unreviewed"; case.audit_status = "superseded"; claim_store.supersede_audits(claim_id); claim_store.save_case(case)

@router.post("/{claim_id}/extract")
def extract_claim(claim_id: str, request: ExtractRequest, http_request: Request):
    case = _case_or_404(claim_id,http_request)
    document_id = case.hospital_bill_document_id if request.document_type == "hospital_bill" else case.settlement_letter_document_id
    if not document_id: raise HTTPException(422, {"code":"CLAIM_DOCUMENT_REQUIRED","message":"Upload the requested claim document first."})
    record = store.get_document(document_id)
    if not record or record[0].status == "deleted" or not record[1].exists(): raise HTTPException(404, {"code":"DOCUMENT_NOT_FOUND","message":"The associated document is unavailable."})
    if request.mode != "demo" and not request.consent_to_gemini: raise HTTPException(422, {"code":"GEMINI_CONSENT_REQUIRED","message":"Explicit consent is required before document content is sent to Gemini."})
    try:
        value, raw = demo_claim_extraction(record[1], request.document_type) if request.mode == "demo" else extract_claim_document(record[1], request.document_type)
    except ExtractionProviderError as exc:
        case.extraction_status[request.document_type] = f"failed:{exc.code}"; claim_store.save_case(case)
        raise HTTPException(503, {"code": exc.code, "message": str(exc)}) from exc
    if request.document_type == "hospital_bill":
        case.extracted_hospital_bill = raw; case.hospital_bill = bill_review_model(value, document_id); case.extraction_status[request.document_type] = "complete"
    else:
        case.extracted_settlement = raw; case.settlement = settlement_review_model(value, document_id); case.extraction_status[request.document_type] = "complete"
    case.status = "extraction_complete"; claim_store.save_case(case)
    return {"claim_id":claim_id,"document_type":request.document_type,"provider":"demo" if request.mode == "demo" else "gemini","raw_extraction":raw,"reviewed_input":case.hospital_bill.model_dump(mode="json") if request.document_type == "hospital_bill" else case.settlement.model_dump(mode="json")}

@router.patch("/{claim_id}/review", response_model=ClaimCase)
def review_claim(claim_id: str, request: ClaimReview, http_request: Request):
    case = _case_or_404(claim_id,http_request)
    changed = False
    if request.hospital_bill is not None:
        if case.hospital_bill_version == 0 and case.extracted_hospital_bill is None: case.extracted_hospital_bill = request.hospital_bill.model_dump(mode="json")
        case.hospital_bill = request.hospital_bill; case.hospital_bill_version += 1; changed = True
        case.review_history.append({"document_type":"hospital_bill","version":case.hospital_bill_version,"reason":request.manual_override_reason,"original_extraction_preserved":case.extracted_hospital_bill is not None})
    if request.settlement is not None:
        if case.settlement_version == 0 and case.extracted_settlement is None: case.extracted_settlement = request.settlement.model_dump(mode="json")
        case.settlement = request.settlement; case.settlement_version += 1; changed = True
        case.review_history.append({"document_type":"settlement","version":case.settlement_version,"reason":request.manual_override_reason,"original_extraction_preserved":case.extracted_settlement is not None})
    if changed: claim_store.supersede_audits(claim_id)
    case.human_review_status = request.human_review_status
    case.status = "human_review"
    claim_store.save_case(case)
    return case

@router.post("/{claim_id}/validate", response_model=ClaimCase)
def validate_claim(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request)
    if not case.hospital_bill or not case.settlement: raise HTTPException(422, {"code":"CLAIM_INPUTS_REQUIRED","message":"Reviewed bill and settlement are required."})
    errors=[]
    if case.hospital_bill.review_status != "approved": errors.append("Hospital bill must be approved.")
    if case.settlement.review_status != "approved": errors.append("Settlement must be approved.")
    if any(x.amount_paise is None or x.category is None or x.review_status != "approved" for x in case.hospital_bill.line_items): errors.append("Every bill line item needs a reviewed amount, supported category and approval.")
    if case.hospital_bill.final_net_bill_paise is None or case.settlement.approved_amount_paise is None: errors.append("Final bill and approved settlement amounts are required.")
    if errors: raise HTTPException(422, {"code":"CLAIM_REVIEW_ERRORS","message":"Resolve financial review errors before approval.","errors":errors})
    case.status = "validated"; case.human_review_status = "approved"
    claim_store.save_case(case); return case

@router.post("/{claim_id}/approve", response_model=ClaimCase)
def approve_claim(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request)
    if case.human_review_status != "approved": raise HTTPException(422, {"code":"HUMAN_REVIEW_REQUIRED","message":"Approve reviewed financial inputs before auditing."})
    case.status = "validated"; claim_store.save_case(case); return case

@router.post("/{claim_id}/audit")
def audit_claim(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request)
    if case.human_review_status != "approved": raise HTTPException(422, {"code":"HUMAN_REVIEW_REQUIRED","message":"Approve reviewed financial inputs before auditing."})
    policy = policy_model()
    if case.approved_policy_version_id:
        version = store.get_policy_version(case.approved_policy_version_id)
        if not version: raise HTTPException(422, {"code":"POLICY_VERSION_NOT_FOUND","message":"Approved policy version not found."})
        policy = version.structured_policy_data
    audit = reconcile(case, policy)
    claim_store.save_audit(audit)
    case.status = "audited" if audit.calculation_completeness == "complete" else "validated"
    case.audit_status = "complete" if audit.calculation_completeness == "complete" else "incomplete"
    claim_store.save_case(case)
    return audit

@router.get("/{claim_id}/audits")
def list_audits(claim_id: str, request: Request): _case_or_404(claim_id,request); return {"audits":[x.model_dump(mode="json") for x in claim_store.list_audits(claim_id)]}

@router.get("/{claim_id}/audits/{audit_id}")
def get_audit(claim_id: str, audit_id: str, request: Request):
    _case_or_404(claim_id,request); audit = claim_store.get_audit(claim_id, audit_id)
    if not audit: raise HTTPException(404, {"code":"AUDIT_NOT_FOUND","message":"Audit not found."})
    return audit

@router.get("/{claim_id}/report")
def claim_report(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request); audit = claim_store.get_audit(claim_id)
    if not audit: raise HTTPException(404, {"code":"AUDIT_NOT_FOUND","message":"Run an audit before exporting a report."})
    return {"report_type":"claim_audit","brand":"InsureTwin AI","claim":case.model_dump(mode="json"),"audit":audit.model_dump(mode="json"),"disclaimer":audit.disclaimer}

@router.get("/{claim_id}/simulation-comparison")
def simulation_comparison(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request); audit = claim_store.get_audit(claim_id)
    if not case.previous_simulation_id: return {"available":False,"message":"No previous simulation is associated with this claim."}
    raw = next((x for x in scenarios()["scenarios"] if x["id"] == case.previous_simulation_id), None)
    if not raw: raise HTTPException(422, {"code":"SIMULATION_NOT_FOUND","message":"The associated simulation is unavailable."})
    estimate = simulate(policy_model(), estimate_from_scenario(raw))
    return {"available":True,"simulation_id":raw["id"],"estimated_total_hospital_bill_paise":estimate.total_hospital_expenses_paise,"final_total_hospital_bill_paise":audit.total_hospital_bill_paise if audit else None,"estimated_insurer_contribution_paise":estimate.estimated_insurer_contribution_paise,"recalculated_expected_insurer_contribution_paise":audit.expected_insurer_contribution_paise if audit else None,"actual_insurer_settlement_paise":audit.actual_approved_insurer_amount_paise if audit else None,"estimated_patient_expense_paise":estimate.estimated_patient_expense_paise,"documented_patient_expense_paise":audit.documented_patient_contribution_paise if audit else None,"interpretation":"Forecast-versus-final cost changes are separate from settlement differences and do not establish insurer error."}

def _csv_safe(value: object) -> str:
    text = "" if value is None else str(value)
    if text[:1] in {"=", "+", "-", "@"}: return "'" + text
    return text

@router.get("/{claim_id}/report.csv")
def claim_report_csv(claim_id: str, request: Request):
    _case_or_404(claim_id,request); audit = claim_store.get_audit(claim_id)
    if not audit: raise HTTPException(404, {"code":"AUDIT_NOT_FOUND","message":"Run an audit before exporting a report."})
    buffer = io.StringIO(); writer = csv.writer(buffer)
    writer.writerow(["finding_id","category","description","expected_amount_paise","actual_amount_paise","difference_paise","currency","relevant_rule","evidence_reference","review_status","contributes_to_reconciliation"])
    for finding in audit.findings:
        evidence = "; ".join(f"{item.document_id or 'unknown'} p.{item.page_number or '?'}" for item in finding.hospital_bill_evidence + finding.settlement_evidence)
        writer.writerow([_csv_safe(finding.finding_id),_csv_safe(finding.category),_csv_safe(finding.description),finding.expected_amount_paise,finding.actual_amount_paise,finding.difference_paise,"INR",_csv_safe(finding.relevant_financial_rule),_csv_safe(evidence),finding.review_status,finding.contributes_to_reconciliation])
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{claim_id}-audit.csv"'})

@router.get("/{claim_id}/report/print", response_class=HTMLResponse)
def printable_claim_report(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request); audit = claim_store.get_audit(claim_id)
    if not audit: raise HTTPException(404, {"code":"AUDIT_NOT_FOUND","message":"Run an audit before printing a report."})
    def money(p): return f"₹{(p or 0)/100:,.2f}"
    findings = "".join(f"<tr><td>{f.category}</td><td>{f.description}</td><td>{money(f.difference_paise)}</td></tr>" for f in audit.findings)
    return HTMLResponse(f"""<!doctype html><html><head><meta charset='utf-8'><title>InsureTwin AI Claim Audit</title><style>body{{font:14px Arial;color:#111c2e;margin:40px;max-width:900px}}h1{{color:#0b1220}}.eyebrow{{color:#2563eb;text-transform:uppercase;font-size:11px;letter-spacing:.12em}}.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.card{{border:1px solid #dbe3ef;border-radius:8px;padding:14px}}strong{{display:block;font-size:20px;margin-top:6px}}table{{width:100%;border-collapse:collapse;margin-top:20px}}th,td{{padding:10px;border-bottom:1px solid #dbe3ef;text-align:left}}.disclaimer{{margin-top:28px;color:#526176;font-size:11px;line-height:1.5}}@media print{{body{{margin:20mm}}.no-print{{display:none}}}}</style></head><body><div class='eyebrow'>InsureTwin AI · Claim audit</div><h1>{case.title}</h1><p>Claim reference: {case.claim_reference or case.claim_id} · Audit: {audit.audit_id}</p><div class='grid'><div class='card'>Final bill<strong>{money(audit.total_hospital_bill_paise)}</strong></div><div class='card'>Expected insurer<strong>{money(audit.expected_insurer_contribution_paise)}</strong></div><div class='card'>Actual approved<strong>{money(audit.actual_approved_insurer_amount_paise)}</strong></div><div class='card'>Difference<strong>{money(abs(audit.settlement_difference_paise or 0))}</strong></div></div><h2>Findings</h2><table><thead><tr><th>Category</th><th>Description</th><th>Difference</th></tr></thead><tbody>{findings}</tbody></table><p>Engine: {audit.audit_engine_version} · Policy version: {audit.policy_version_id or 'synthetic demo'} · Generated: {audit.created_at.isoformat()}</p><p class='disclaimer'>{audit.disclaimer}</p><button class='no-print' onclick='window.print()'>Print / Save as PDF</button></body></html>""")

@router.post("/{claim_id}/grievance-draft")
def grievance_draft(claim_id: str, request: Request):
    case = _case_or_404(claim_id,request); audit = claim_store.get_audit(claim_id)
    if not audit: raise HTTPException(404, {"code":"AUDIT_NOT_FOUND","message":"Run an audit before drafting clarification."})
    ref = case.claim_reference or case.claim_id
    diff = audit.settlement_difference_paise or 0
    def rupees(p): return f"₹{p/100:,.2f}"
    return {"draft": {"subject":f"Request for itemized clarification — claim {ref}","body":f"Dear Claims Team,\n\nI am requesting a review of claim {ref}. The final documented hospital bill is {rupees(audit.total_hospital_bill_paise or 0)}. Under the supplied approved policy profile and supported calculation rules, the expected insurer contribution is {rupees(audit.expected_insurer_contribution_paise or 0)}, while the documented approved amount is {rupees(audit.actual_approved_insurer_amount_paise or 0)}.\n\nPlease provide an itemized explanation for the documented difference of {rupees(abs(diff))}, including the policy clause and calculation used for each deduction. This is a clarification request for my review; it is not an allegation or a claim of guaranteed reimbursement.\n\nRegards,\nClaim holder"},"requires_user_review":True,"evidence_finding_ids":[x.finding_id for x in audit.findings if x.contributes_to_reconciliation]}
