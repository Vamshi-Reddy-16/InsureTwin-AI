from __future__ import annotations

from app.claims.models import ClaimAudit, ClaimCase, AuditFinding
from app.engine.calculator import ENGINE_VERSION, calculate

AUDIT_ENGINE_VERSION = "phase5-claim-audit-v1"

def reconcile(claim: ClaimCase, policy) -> ClaimAudit:
    audit = ClaimAudit(claim_id=claim.claim_id, audit_engine_version=AUDIT_ENGINE_VERSION, policy_version_id=claim.approved_policy_version_id, input_bill_version=claim.hospital_bill_version, input_settlement_version=claim.settlement_version)
    bill, settlement = claim.hospital_bill, claim.settlement
    if getattr(policy, "unsupported_conditions", []):
        audit.findings.append(AuditFinding(finding_id="finding-unsupported-policy", category="UNSUPPORTED_POLICY_CONDITION", description="The selected policy contains financially significant conditions outside the supported calculation profile.", severity="high", suggested_clarification_question="Confirm the unsupported policy condition with a human reviewer."))
        audit.calculation_completeness = "unsupported"
        return audit
    if not bill or not settlement:
        audit.findings.append(AuditFinding(finding_id="finding-incomplete-input", category="INSUFFICIENT_INFORMATION", description="A reviewed hospital bill and settlement record are both required before reconciliation.", severity="high", suggested_clarification_question="Please provide the missing reviewed claim document."))
        return audit
    if bill.final_net_bill_paise is None or settlement.approved_amount_paise is None:
        audit.findings.append(AuditFinding(finding_id="finding-missing-amount", category="MISSING_DOCUMENTATION", description="The final bill total or approved settlement amount is missing.", severity="high", suggested_clarification_question="Please confirm the final net bill and insurer-approved amount."))
        return audit
    declared = bill.final_net_bill_paise
    computed = sum(x.amount_paise or 0 for x in bill.line_items)
    computed = computed - bill.discounts_paise + bill.taxes_paise
    audit.total_hospital_bill_paise = declared
    if computed != declared:
        audit.findings.append(AuditFinding(finding_id="finding-bill-total", category="BILL_TOTAL_MISMATCH", description="Bill line items, discounts and taxes do not reconcile to the declared final bill.", expected_amount_paise=computed, actual_amount_paise=declared, difference_paise=declared-computed, severity="high", contributes_to_reconciliation=True, hospital_bill_evidence=bill.evidence))
        return audit
    try:
        result = calculate(policy, bill.to_estimate())
    except ValueError as exc:
        audit.findings.append(AuditFinding(finding_id="finding-unsupported", category="UNSUPPORTED_POLICY_CONDITION", description=str(exc), severity="high", suggested_clarification_question="Review the policy version and confirm whether this condition is supported."))
        audit.calculation_completeness = "unsupported"
        return audit
    audit.calculation_result = result.model_dump(mode="json")
    audit.expected_insurer_contribution_paise = result.estimated_insurer_contribution_paise
    audit.expected_patient_contribution_paise = result.estimated_patient_expense_paise
    audit.expected_total_deductions_paise = result.estimated_patient_expense_paise
    audit.actual_approved_insurer_amount_paise = settlement.approved_amount_paise
    audit.actual_paid_insurer_amount_paise = settlement.paid_amount_paise
    audit.documented_patient_contribution_paise = settlement.patient_contribution_paise
    unique_deductions = {}
    duplicate_ids = []
    for deduction in settlement.deductions:
        if deduction.deduction_id in unique_deductions:
            duplicate_ids.append(deduction.deduction_id)
        else:
            unique_deductions[deduction.deduction_id] = deduction
    audit.actual_documented_deductions_paise = sum(x.amount_paise for x in unique_deductions.values())
    audit.unexplained_deduction_paise = max(0, result.estimated_insurer_contribution_paise - settlement.approved_amount_paise)
    audit.settlement_difference_paise = result.estimated_insurer_contribution_paise - settlement.approved_amount_paise
    audit.unreconciled_balance_paise = declared - settlement.approved_amount_paise - (settlement.patient_contribution_paise or declared - settlement.approved_amount_paise)
    audit.calculation_completeness = "complete"
    if duplicate_ids:
        audit.findings.append(AuditFinding(finding_id="finding-duplicate-deductions", category="DUPLICATE_DEDUCTION_CANDIDATE", description="Duplicate deduction identifiers were detected and counted once for reconciliation.", severity="medium", contributes_to_reconciliation=False, suggested_clarification_question="Please confirm whether the repeated deduction rows represent one aggregate deduction or separate deductions."))
    if settlement.payment_status in {"partial", "pending"} and settlement.paid_amount_paise is not None and settlement.paid_amount_paise < settlement.approved_amount_paise:
        remaining = settlement.approved_amount_paise - settlement.paid_amount_paise
        audit.findings.append(AuditFinding(finding_id="finding-payment-pending", category="PAYMENT_PENDING", description="The approved amount exceeds the amount paid so far; the remaining amount is documented as pending.", expected_amount_paise=settlement.approved_amount_paise, actual_amount_paise=settlement.paid_amount_paise, difference_paise=remaining, severity="medium", settlement_evidence=settlement.evidence))
    if audit.settlement_difference_paise:
        audit.findings.append(AuditFinding(finding_id="finding-settlement-difference", category="AMOUNT_MISMATCH", description="The documented approved settlement differs from the deterministic estimate under the supported policy profile.", expected_amount_paise=result.estimated_insurer_contribution_paise, actual_amount_paise=settlement.approved_amount_paise, difference_paise=audit.settlement_difference_paise, relevant_financial_rule=result.calculation_trace[-1].explanation if result.calculation_trace else None, policy_clause_evidence=result.policy_clause_references, severity="high", contributes_to_reconciliation=True, suggested_clarification_question="Please provide an itemized explanation for the difference between the documented approved amount and the supported estimate."))
    elif not any(f.category == "PAYMENT_PENDING" for f in audit.findings):
        audit.findings.append(AuditFinding(finding_id="finding-reconciled", category="MATCHED_DEDUCTION", description="The documented approved insurer amount matches the deterministic estimate under the supported policy profile.", expected_amount_paise=result.estimated_insurer_contribution_paise, actual_amount_paise=settlement.approved_amount_paise, difference_paise=0, policy_clause_evidence=result.policy_clause_references, severity="info"))
    return audit
