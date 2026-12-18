from collections import Counter

from app.models.policy import PolicyModel, PolicyValidationResult, RuleType, ValidationIssue


SUPPORTED_ORDER = {
    RuleType.EXCLUDED_EXPENSE: 20,
    RuleType.ROOM_RENT_LIMIT: 30,
    RuleType.PROPORTIONATE_DEDUCTION: 40,
    RuleType.TREATMENT_SUBLIMIT: 50,
    RuleType.DEDUCTIBLE: 60,
    RuleType.COPAYMENT: 70,
    RuleType.REMAINING_COVERAGE_LIMIT: 80,
}


def validate_policy(policy: PolicyModel) -> PolicyValidationResult:
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []
    if policy.remaining_sum_insured_paise > policy.total_sum_insured_paise:
        errors.append(ValidationIssue(field_path="remaining_sum_insured_paise", code="REMAINING_EXCEEDS_TOTAL", message="Remaining coverage cannot exceed total sum insured.", severity="error"))
    clause_ids = [str(c.get("id")) for c in policy.clauses if c.get("id")]
    for clause_id, count in Counter(clause_ids).items():
        if count > 1:
            errors.append(ValidationIssue(field_path="clauses", code="DUPLICATE_CLAUSE_ID", message=f"Clause {clause_id} is duplicated.", severity="error"))
    rule_ids = [rule.rule_id for rule in policy.rules]
    for rule_id, count in Counter(rule_ids).items():
        if count > 1:
            errors.append(ValidationIssue(field_path="rules", code="DUPLICATE_RULE_ID", message=f"Rule {rule_id} is duplicated.", severity="error"))
    known_clauses = set(clause_ids)
    for index, rule in enumerate(policy.rules):
        path = f"rules[{index}]"
        if rule.verification_status == "unsupported":
            warnings.append(ValidationIssue(field_path=path, code="UNSUPPORTED_RULE", message=f"{rule.rule_id} requires manual review and will not execute.", severity="warning"))
        for clause_id in rule.source_clause_ids:
            if clause_id not in known_clauses:
                errors.append(ValidationIssue(field_path=f"{path}.source_clause_ids", code="UNKNOWN_CLAUSE_REFERENCE", message=f"Rule {rule.rule_id} references unknown clause {clause_id}.", severity="error"))
        expected = SUPPORTED_ORDER[rule.rule_type]
        if rule.execution_order != expected:
            errors.append(ValidationIssue(field_path=f"{path}.execution_order", code="UNSUPPORTED_ORDER", message=f"{rule.rule_id} must execute at order {expected} for profile {policy.calculation_profile}.", severity="error"))
        if rule.rule_type == RuleType.COPAYMENT:
            percentage = rule.parameters.get("percentage")
            if not isinstance(percentage, (int, float)) or not 0 <= percentage <= 100:
                errors.append(ValidationIssue(field_path=f"{path}.parameters.percentage", code="INVALID_PERCENTAGE", message="Co-payment percentage must be between 0 and 100.", severity="error"))
        if rule.rule_type in {RuleType.ROOM_RENT_LIMIT, RuleType.TREATMENT_SUBLIMIT, RuleType.DEDUCTIBLE}:
            amount = rule.parameters.get("amount_paise")
            if amount is not None and (not isinstance(amount, int) or amount < 0):
                errors.append(ValidationIssue(field_path=f"{path}.parameters.amount_paise", code="INVALID_MONEY", message="Monetary rule parameters must be non-negative integer paise.", severity="error"))
    if policy.unsupported_conditions:
        warnings.append(ValidationIssue(field_path="unsupported_conditions", code="MANUAL_REVIEW_REQUIRED", message="Policy contains conditions outside the deterministic Phase 2 profile.", severity="warning"))
    if errors:
        status = "invalid"
    elif warnings and (policy.unsupported_conditions or any(r.verification_status == "unsupported" for r in policy.rules)):
        status = "manual_review"
    elif warnings:
        status = "valid_with_warnings"
    else:
        status = "valid"
    return PolicyValidationResult(status=status, errors=errors, warnings=warnings)

