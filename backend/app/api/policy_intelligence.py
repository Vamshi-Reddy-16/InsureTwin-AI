from fastapi import APIRouter, HTTPException

from app.models.policy import ValidationIssue
from app.schemas.policy_review import DraftPatch, PolicyDraft
from app.services.document_store import store
from app.services.policy_intelligence_service import validate_draft
from app.services.policy_intelligence_service import map_supported_policy

router = APIRouter(tags=["policy-intelligence"])


@router.get("/v1/policies/drafts/{draft_id}", response_model=PolicyDraft)
def get_draft(draft_id: str):
    draft = store.get_draft(draft_id)
    if not draft: raise HTTPException(status_code=404, detail={"code": "DRAFT_NOT_FOUND", "message": "Policy draft not found."})
    return draft


@router.patch("/v1/policies/drafts/{draft_id}", response_model=PolicyDraft)
def patch_draft(draft_id: str, patch: DraftPatch):
    draft = store.get_draft(draft_id)
    if not draft: raise HTTPException(status_code=404, detail={"code": "DRAFT_NOT_FOUND", "message": "Policy draft not found."})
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
def validate_draft_endpoint(draft_id: str):
    draft = store.get_draft(draft_id)
    if not draft: raise HTTPException(status_code=404, detail={"code": "DRAFT_NOT_FOUND", "message": "Policy draft not found."})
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
def approve_draft(draft_id: str):
    draft = store.get_draft(draft_id)
    if not draft: raise HTTPException(status_code=404, detail={"code": "DRAFT_NOT_FOUND", "message": "Policy draft not found."})
    validation, critical = validate_draft(draft)
    if not validation or validation.status == "invalid" or critical:
        raise HTTPException(status_code=422, detail={"code": "POLICY_NOT_READY", "message": "Resolve validation errors and critical review fields before approval.", "critical": critical, "validation": validation.model_dump() if validation else None})
    draft.validation = validation
    draft.status = "approved"
    draft.change_history.append({"version": draft.version, "summary": "Policy approved by human reviewer", "source": "human_review"})
    store.save_draft(draft)
    store.create_policy_version(draft)
    return draft


@router.get("/v1/policies/{policy_id}/versions")
def policy_versions(policy_id: str):
    return {"policy_id": policy_id, "versions": [version.model_dump(mode="json") for version in store.list_policy_versions(policy_id)]}


@router.get("/v1/policies/approved")
def approved_policies():
    versions = store.list_policy_versions("extracted")
    with store._connect() as db:
        rows = db.execute("SELECT DISTINCT policy_id FROM policy_versions WHERE approval_status = 'approved'").fetchall()
    all_versions = []
    for row in rows:
        all_versions.extend(store.list_policy_versions(row["policy_id"]))
    return {"versions": [version.model_dump(mode="json") for version in all_versions]}


@router.get("/v1/policies/versions/{version_id}")
def approved_policy_version(version_id: str):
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

