import json
from pathlib import Path

from app.schemas.extraction import EvidenceReference, ExtractedRule, ExtractedValue, PolicyExtraction
from app.services.policy_intelligence_service import map_supported_policy, verify_evidence


def test_offline_evaluation_cases_are_explicit_and_schema_valid():
    cases = json.loads((Path(__file__).parent / "fixtures/extraction_evaluation.json").read_text())
    assert len(cases) == 5
    for case in cases:
        extraction = PolicyExtraction(policy_name=ExtractedValue(value=case["name"], status="extracted", requires_human_review=False))
        assert extraction.model_validate(extraction.model_dump()) == extraction
        if case["expected"]["sum_insured_paise"] is None:
            assert map_supported_policy(extraction) is None


def test_evidence_consistency_downgrades_unverifiable_quotes():
    extraction = PolicyExtraction(sum_insured_paise=ExtractedValue(value=50000000, status="extracted", evidence=[EvidenceReference(quote="₹5,00,000", page_number=1, verification_status="verified")], requires_human_review=False), rules=[ExtractedRule(rule_id="R-ROOM", rule_type="ROOM_RENT_LIMIT", value=ExtractedValue(value={"daily_limit_paise": 400000}, status="extracted", evidence=[EvidenceReference(quote="not in source", page_number=1, verification_status="verified")], requires_human_review=False))])
    checked = verify_evidence(extraction, ["The total sum insured is ₹5,00,000."])
    assert checked.sum_insured_paise.evidence[0].verification_status == "verified"
    assert checked.rules[0].value.evidence[0].verification_status == "not_found"
    assert checked.rules[0].value.status == "ambiguous"
    assert checked.rules[0].value.requires_human_review is True
