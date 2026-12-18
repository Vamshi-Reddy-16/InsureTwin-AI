from app.schemas.extraction import EvidenceReference, ExtractedRule, ExtractedValue, PolicyExtraction
from app.repositories.demo_repository import policy_model


def demo_extraction() -> PolicyExtraction:
    policy = policy_model()
    rules = []
    for rule in policy.rules:
        clause = next((c for c in policy.clauses if c.get("id") in rule.source_clause_ids), {})
        rules.append(ExtractedRule(rule_id=rule.rule_id, rule_type=rule.rule_type.value, enabled=rule.enabled, value=ExtractedValue(value=rule.parameters, status="extracted", evidence=[EvidenceReference(quote=clause.get("source"), page_number=clause.get("page"), section_heading=clause.get("title"), evidence_type="text_verified", verification_status="verified")], requires_human_review=False), applicable_expense_categories=rule.applicable_expense_categories, source_clause_ids=rule.source_clause_ids, explanation=rule.explanation))
    return PolicyExtraction(provider=ExtractedValue(value="Synthetic demonstration provider", status="extracted", requires_human_review=False), policy_name=ExtractedValue(value=policy.policy_name, status="extracted", requires_human_review=False), policy_type=ExtractedValue(value="fictional demo", status="extracted", requires_human_review=False), sum_insured_paise=ExtractedValue(value=policy.total_sum_insured_paise, status="extracted", evidence=[EvidenceReference(quote="The total sum insured available under this demonstration policy is ₹5,00,000.", page_number=1, section_heading="Total sum insured", evidence_type="text_verified", verification_status="verified")], requires_human_review=False), rules=rules, warnings=["Synthetic demonstration extraction; not a Gemini result."])

