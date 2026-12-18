from fastapi import APIRouter, HTTPException, Request

from app.models.policy import ValidationIssue
from app.schemas.policy_review import DraftPatch, PolicyDraft
from app.services.document_store import store
from app.services.policy_intelligence_service import validate_draft
from app.services.policy_intelligence_service import map_supported_policy
from app.auth.ownership import assign, require_owned, session_for, claim_owner

router = APIRouter(tags=["policy-intelligence"])


def _draft_or_404(draft_id: str, request: Request):
    draft = store.get_draft(draft_id)
    if not draft: raise HTTPException(status_code=404, detail={"code": "DRAFT_NOT_FOUND", "message": "Policy draft not found."})
    require_owned(request,"draft",draft_id)
    return draft

@router.get("/v1/policies/drafts/{draft_id}", response_model=PolicyDraft)
def get_draft(draft_id: str, request: Request): return _draft_or_404(draft_id,request)


@router.patch("/v1/policies/drafts/{draft_id}", response_model=PolicyDraft)
def patch_draft(draft_id: str, patch: DraftPatch, request: Request):
    draft = _draft_or_404(draft_id,request)
    if patch.extraction is not None:
        before = draft.extraction
        draft.extraction = patch.extraction
        draft.executable_policy = map_supported_policy(draft.extraction)
        changed = []
        for field in ("sum_insured_paise", "policy_name", "policy_type", "policy_period"):
            old, new = getattr(before, field), getattr(draft.extraction, field)
            if old.value != new.value:
                changed.append({"field": field, "original_value": old.value, "manual_value": new.value})
        for old_rule in before.rules:
            new_rule = next((rule for rule in draft.extraction.rules if rule.rule_id == old_rule.rule_id), None)
            if new_rule and old_rule.value.value != new_rule.value.value:
                changed.append({"field": f"rules.{old_rule.rule_id}", "original_value": old_rule.value.value, "manual_value": new_rule.value.value})
                new_rule.value.requires_human_review = True
                if new_rule.value.status == "extracted":
                    new_rule.value.status = "manually_verified"
        draft.manual_edits.extend(changed)
    if patch.executable_policy is not None: draft.executable_policy = patch.executable_policy
    draft.version += 1
    draft.status = "needs_review"
    draft.change_history.append({"version": draft.version, "summary": patch.change_summary, "source": "human_review"})
    store.save_draft(draft)
    return draft


@router.post("/v1/policies/drafts/{draft_id}/validate", response_model=PolicyDraft)
def validate_draft_endpoint(draft_id: str, request: Request):
    draft = _draft_or_404(draft_id,request)
    validation, critical = validate_draft(draft)
    if validation:
        if critical: validation.errors.extend([ValidationIssue(field_path="extraction", code="CRITICAL_FIELD_REVIEW", message=message, severity="error") for message in critical])
        draft.validation = validation
        draft.status = "validated" if validation.status != "invalid" and not critical else "needs_review"
    else:
        draft.status = "needs_review"
    store.save_draft(draft)
    return draft


@router.post("/v1/policies/drafts/{draft_id}/approve", response_model=PolicyDraft)
def approve_draft(draft_id: str, request: Request):
    draft = _draft_or_404(draft_id,request)
    validation, critical = validate_draft(draft)
    if not validation or validation.status == "invalid" or critical:
        raise HTTPException(status_code=422, detail={"code": "POLICY_NOT_READY", "message": "Resolve validation errors and critical review fields before approval.", "critical": critical, "validation": validation.model_dump() if validation else None})
    draft.validation = validation
    draft.status = "approved"
    draft.change_history.append({"version": draft.version, "summary": "Policy approved by human reviewer", "source": "human_review"})
    store.save_draft(draft)
    version=store.create_policy_version(draft)
    if (session:=session_for(request)):
        assign("policy_version",version.version_id,session["user_id"]); assign("draft",draft_id,session["user_id"])
    return draft


@router.get("/v1/policies/{policy_id}/versions")
def policy_versions(policy_id: str, request: Request):
    versions=store.list_policy_versions(policy_id)
    versions=[v for v in versions if not claim_owner("policy_version",v.version_id) or (session_for(request) and claim_owner("policy_version",v.version_id)==session_for(request)["user_id"])]
    return {"policy_id": policy_id, "versions": [version.model_dump(mode="json") for version in versions]}


@router.get("/v1/policies/approved")
def approved_policies(request: Request):
    versions = store.list_policy_versions("extracted")
    with store._connect() as db:
        rows = db.execute("SELECT DISTINCT policy_id FROM policy_versions WHERE approval_status = 'approved'").fetchall()
    all_versions = []
    for row in rows:
        all_versions.extend(store.list_policy_versions(row["policy_id"]))
    session=session_for(request)
    visible=[version for version in all_versions if not claim_owner("policy_version",version.version_id) or (session and claim_owner("policy_version",version.version_id)==session["user_id"])]
    return {"versions": [version.model_dump(mode="json") for version in visible]}


@router.get("/v1/policies/versions/{version_id}")
def approved_policy_version(version_id: str, request: Request):
    require_owned(request,"policy_version",version_id)
    version = store.get_policy_version(version_id)
    if not version:
        raise HTTPException(status_code=404, detail={"code": "POLICY_VERSION_NOT_FOUND", "message": "Approved policy version not found."})
    return version


@router.get("/v1/ai/capabilities")
def ai_capabilities():
    from app.core.config import settings
    model_status = "not_checked"
    if settings.gemini_api_key:
        try:
            from app.services.ai.gemini_provider import GeminiProvider
            GeminiProvider().check_model_available()
            model_status = "available"
        except Exception:
            model_status = "unavailable"
    return {"provider": "gemini", "configured": bool(settings.gemini_api_key), "model": settings.gemini_model, "model_status": model_status, "structured_output": True, "document_pdf_support": True, "demo_extraction": True, "live_request_verified": False, "notes": "Live extraction requires GEMINI_API_KEY and explicit user consent. Demo extraction is clearly labelled and uses the synthetic fixture."}

