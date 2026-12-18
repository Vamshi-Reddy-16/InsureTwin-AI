from __future__ import annotations

import re
from pathlib import Path

from app.engine.policy_validator import validate_policy
from app.models.policy import PolicyModel
from app.repositories.demo_repository import policy_model
from app.schemas.extraction import PolicyExtraction
from app.schemas.policy_review import PolicyDraft
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.policy_extractor import demo_extraction
from app.services.ai.provider import ExtractionProviderError
from app.services.document_store import DocumentStore
from app.services.documents.pdf_processor import extract_page_text


def verify_evidence(extraction: PolicyExtraction, page_text: list[str]) -> PolicyExtraction:
    """Downgrade claims whose quoted evidence is not present in the source PDF."""
    checked = extraction.model_copy(deep=True)
    for value in [checked.provider, checked.policy_name, checked.sum_insured_paise, *[rule.value for rule in checked.rules], *checked.unsupported_conditions]:
        for evidence in value.evidence:
            quote = (evidence.quote or "").strip()
            page = page_text[evidence.page_number - 1] if evidence.page_number and evidence.page_number <= len(page_text) else ""
            normalized_quote = re.sub(r"\s+", " ", quote).strip()
            normalized_page = re.sub(r"\s+", " ", page).strip()
            if normalized_quote and normalized_quote in normalized_page:
                evidence.verification_status = "verified"
                evidence.evidence_type = "text_verified"
            else:
                evidence.verification_status = "not_found"
                evidence.evidence_type = "unverified"
                value.requires_human_review = True
                if value.status == "extracted":
                    value.status = "ambiguous"
    return checked


def map_supported_policy(extraction: PolicyExtraction) -> PolicyModel | None:
    # A Gemini draft becomes executable only when the required financial model is complete.
    if extraction.sum_insured_paise.status not in {"extracted", "manually_verified"} or not isinstance(extraction.sum_insured_paise.value, int):
        return None
    base = policy_model().model_copy(deep=True)
    base.policy_id = f"extracted-{extraction.policy_name.value or 'policy'}".lower().replace(" ", "-")[:120]
    base.policy_name = str(extraction.policy_name.value or "Extracted health policy")
    base.provenance = "document_extracted"
    base.total_sum_insured_paise = extraction.sum_insured_paise.value
    base.remaining_sum_insured_paise = extraction.sum_insured_paise.value
    mapped_rules = []
    for extracted in extraction.rules:
        matching = next((rule for rule in base.rules if rule.rule_type.value == extracted.rule_type), None)
        if matching and not extracted.unsupported and extracted.value.status in {"extracted", "manually_verified"}:
            matching.rule_id = extracted.rule_id
            matching.enabled = extracted.enabled
            matching.applicable_expense_categories = [category for category in extracted.applicable_expense_categories if category in {"room", "treatment", "doctor_fees", "diagnostics", "medicines", "consumables", "other"}]
            matching.source_clause_ids = extracted.source_clause_ids
            matching.explanation = extracted.explanation or matching.explanation
            if isinstance(extracted.value.value, dict):
                matching.parameters.update(extracted.value.value)
            mapped_rules.append(matching.rule_id)
    if not mapped_rules:
        return None
    return base


def run_extraction(store: DocumentStore, extraction_id: str, document_id: str, mode: str = "auto"):
    document = store.get_document(document_id)
    if not document:
        store.update_extraction(extraction_id, status="failed", error_code="DOCUMENT_NOT_FOUND", error_message="Document was deleted or does not exist.")
        return
    metadata, path = document
    store.update_extraction(extraction_id, status="running")
    try:
        if mode == "demo":
            extraction = demo_extraction()
            provider, model = "demo", "synthetic-fixture"
        else:
            provider_instance = GeminiProvider()
            page_text = extract_page_text(path.read_bytes())
            extraction = verify_evidence(provider_instance.extract(path, page_text), page_text)
            provider, model = "gemini", provider_instance.model_name
        draft = store.create_draft(document_id=document_id, provider=provider, extraction=extraction, executable_policy=map_supported_policy(extraction))
        # Carry authenticated document ownership into the reviewable draft. The
        # lookup is server-side; document contents cannot supply an owner.
        from app.auth.ownership import claim_owner, assign
        if (owner := claim_owner("document", document_id)):
            assign("draft", draft.draft_id, owner)
        store.update_extraction(extraction_id, status="succeeded", provider=provider, model=model, draft_id=draft.draft_id, payload=extraction.model_dump_json())
    except ExtractionProviderError as exc:
        store.update_extraction(extraction_id, status="failed", error_code=exc.code, error_message=str(exc))
    except Exception as exc:
        store.update_extraction(extraction_id, status="failed", error_code="EXTRACTION_FAILED", error_message="The document could not be extracted safely.")


def validate_draft(draft: PolicyDraft):
    if draft.executable_policy is None:
        return None, ["A complete supported policy model is required before approval."]
    result = validate_policy(draft.executable_policy)
    critical = []
    for field_name in ("sum_insured_paise", "currency"):
        field = getattr(draft.extraction, field_name, None)
        if field and field.status in {"missing", "ambiguous", "conflicting"}:
            critical.append(f"{field_name} is {field.status}.")
    if draft.extraction.conflicts or draft.extraction.unsupported_conditions:
        critical.append("Unsupported or conflicting conditions require human review.")
    for rule in draft.extraction.rules:
        if rule.value.requires_human_review or any(e.verification_status != "verified" for e in rule.value.evidence):
            critical.append(f"{rule.rule_id} requires evidence review.")
    return result, critical

