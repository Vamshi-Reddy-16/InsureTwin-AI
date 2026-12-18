from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from app.engine.calculation_trace import trace_entry
from app.engine.policy_validator import validate_policy
from app.engine.rule_engine import copayment_amount, deductible_amount, eligible_room, excluded_amount, proportionate_amount, rule, treatment_sublimit_amount
from app.models.estimate import HospitalEstimate
from app.models.policy import PolicyModel, RuleType
from app.models.result import CalculationResult, LineItemCalculation


DISCLAIMER = "Estimated financial simulation based on supplied policy conditions and hospital expenses. Actual coverage and claim payments depend on applicable policy terms and insurer confirmation. Not financial or medical advice."
ENGINE_VERSION = "phase2-deterministic-v1"


def calculate(policy: PolicyModel, estimate: HospitalEstimate, simulation_id: str | None = None) -> CalculationResult:
    validation = validate_policy(policy)
    if validation.status == "invalid":
        raise ValueError("Policy validation failed: " + "; ".join(issue.message for issue in validation.errors))
    gross = sum(item.amount_paise for item in estimate.line_items)
    traces = []
    warnings = [issue.message for issue in validation.warnings]
    excluded_rule = rule(policy, RuleType.EXCLUDED_EXPENSE)
    excluded_categories = set(excluded_rule.applicable_expense_categories) if excluded_rule else set()
    excluded = excluded_amount(policy, estimate)
    traces.append(trace_entry(1, excluded_rule.rule_id if excluded_rule else "EXCLUSIONS_NONE", RuleType.EXCLUDED_EXPENSE.value, excluded_rule.source_clause_ids if excluded_rule else [], sorted(excluded_categories), gross, excluded, gross - excluded, {}, f"gross expenses − excluded line items = {gross} − {excluded}", "Explicitly excluded line items are not eligible for insurer contribution.", "applied" if excluded_rule else "skipped"))
    eligible_room_paise, room_deduction, ratio = eligible_room(policy, estimate)
    room_rule = rule(policy, RuleType.ROOM_RENT_LIMIT)
    traces.append(trace_entry(2, room_rule.rule_id if room_rule else "ROOM_LIMIT_NONE", RuleType.ROOM_RENT_LIMIT.value, room_rule.source_clause_ids if room_rule else [], ["room"], sum(item.amount_paise for item in estimate.line_items if item.category == "room"), room_deduction, eligible_room_paise, {"ratio": str(ratio)}, f"min(actual room expenses, eligible daily rent × days) = {eligible_room_paise}", "Room expenses are capped by the configured eligible daily room-rent limit." if room_rule else "No room-rent cap is configured.", "applied" if room_rule else "skipped"))
    proportionate_rule = rule(policy, RuleType.PROPORTIONATE_DEDUCTION)
    proportionate = proportionate_amount(policy, estimate, ratio, excluded_categories)
    traces.append(trace_entry(3, proportionate_rule.rule_id if proportionate_rule else "PROPORTIONATE_NONE", RuleType.PROPORTIONATE_DEDUCTION.value, proportionate_rule.source_clause_ids if proportionate_rule else [], proportionate_rule.applicable_expense_categories if proportionate_rule else [], gross - excluded, proportionate, gross - excluded - proportionate, {"eligibility_ratio": str(ratio)}, f"configured category expenses × (1 − {ratio}) = {proportionate}", "The configured proportionate deduction applies only to its listed categories." if proportionate_rule else "No proportionate deduction is configured.", "applied" if proportionate else "skipped"))
    sublimit_rule = rule(policy, RuleType.TREATMENT_SUBLIMIT)
    sublimit, treatment_after_sublimit = treatment_sublimit_amount(policy, estimate, ratio, excluded_categories)
    traces.append(trace_entry(4, sublimit_rule.rule_id if sublimit_rule else "SUBLIMIT_NONE", RuleType.TREATMENT_SUBLIMIT.value, sublimit_rule.source_clause_ids if sublimit_rule else [], sublimit_rule.applicable_expense_categories if sublimit_rule else [], gross - excluded - proportionate, sublimit, gross - excluded - proportionate - sublimit, {"limit_paise": sublimit_rule.parameters.get("amount_paise") if sublimit_rule else None}, f"max(0, configured category subtotal − sub-limit) = {sublimit}", "Configured treatment categories are limited to the supported fixed monetary sub-limit." if sublimit_rule else "No treatment sub-limit is configured.", "applied" if sublimit else "skipped"))
    eligible_before = max(0, eligible_room_paise + max(0, gross - excluded - room_deduction - proportionate - sublimit - sum(item.amount_paise for item in estimate.line_items if item.category == "room")))
    # Non-room eligible categories are gross less exclusions and their configured deductions.
    non_room_gross = sum(item.amount_paise for item in estimate.line_items if item.category != "room")
    non_room_eligible = max(0, non_room_gross - excluded - proportionate - sublimit)
    eligible_before = eligible_room_paise + non_room_eligible
    deductible_rule = rule(policy, RuleType.DEDUCTIBLE)
    deductible = deductible_amount(policy, eligible_before)
    after_deductible = eligible_before - deductible
    traces.append(trace_entry(5, deductible_rule.rule_id if deductible_rule else "DEDUCTIBLE_NONE", RuleType.DEDUCTIBLE.value, deductible_rule.source_clause_ids if deductible_rule else [], deductible_rule.applicable_expense_categories if deductible_rule else [], eligible_before, deductible, after_deductible, {"amount_paise": deductible_rule.parameters.get("amount_paise") if deductible_rule else 0}, f"eligible expenses − deductible = {eligible_before} − {deductible}", "The supported fixed deductible is applied once to eligible expenses." if deductible_rule else "No deductible is configured.", "applied" if deductible else "skipped"))
    copay_rule = rule(policy, RuleType.COPAYMENT)
    copay = copayment_amount(policy, after_deductible)
    after_copay = after_deductible - copay
    traces.append(trace_entry(6, copay_rule.rule_id if copay_rule else "COPAY_NONE", RuleType.COPAYMENT.value, copay_rule.source_clause_ids if copay_rule else [], copay_rule.applicable_expense_categories if copay_rule else [], after_deductible, copay, after_copay, {"percentage": copay_rule.parameters.get("percentage") if copay_rule else 0}, f"eligible expenses × co-payment percentage = {copay}", "Co-payment is applied after eligible expenses, deductible and sub-limits." if copay_rule else "No co-payment is configured.", "applied" if copay else "skipped"))
    ceiling_rule = rule(policy, RuleType.REMAINING_COVERAGE_LIMIT)
    insurer = min(after_copay, policy.remaining_sum_insured_paise)
    ceiling_deduction = after_copay - insurer
    traces.append(trace_entry(7, ceiling_rule.rule_id if ceiling_rule else "COVERAGE_LIMIT_NONE", RuleType.REMAINING_COVERAGE_LIMIT.value, ceiling_rule.source_clause_ids if ceiling_rule else [], [], after_copay, ceiling_deduction, insurer, {"remaining_coverage_paise": policy.remaining_sum_insured_paise}, f"min(eligible after co-payment, remaining coverage) = {insurer}", "Insurer contribution is capped by remaining available coverage." if ceiling_rule else "No coverage ceiling is configured.", "applied" if ceiling_deduction else "skipped"))
    patient = gross - insurer
    if patient < 0 or insurer < 0 or insurer > gross:
        raise ValueError("Calculation invariant failed: contributions must be non-negative and cannot exceed gross expenses.")
    deductions = excluded + room_deduction + proportionate + sublimit + deductible + copay + ceiling_deduction
    if insurer + patient != gross or deductions != patient:
        raise ValueError(f"Calculation reconciliation failed: deductions={deductions}, patient={patient}, gross={gross}, insurer={insurer}")
    item_calcs = []
    for item in estimate.line_items:
        excluded_item = item.amount_paise if item.category in excluded_categories else 0
        item_calcs.append(LineItemCalculation(line_item_id=item.line_item_id, category=item.category, gross_amount_paise=item.amount_paise, excluded_amount_paise=excluded_item, eligible_amount_paise=0 if excluded_item else item.amount_paise, deductions_paise=excluded_item))
    references = sorted({clause for trace in traces for clause in trace.source_clause_ids})
    return CalculationResult(simulation_id=simulation_id or f"sim-{uuid4().hex[:12]}", policy_id=policy.policy_id, policy_schema_version=policy.schema_version, calculation_engine_version=ENGINE_VERSION, currency=policy.currency, total_hospital_expenses_paise=gross, eligible_room_expenses_paise=eligible_room_paise, eligible_treatment_expenses_paise=treatment_after_sublimit, eligible_expenses_before_copay_paise=eligible_before, exclusion_deductions_paise=excluded, room_rent_deductions_paise=room_deduction, proportionate_deductions_paise=proportionate, treatment_sublimit_deductions_paise=sublimit, deductible_amount_paise=deductible, copayment_amount_paise=copay, coverage_ceiling_deductions_paise=ceiling_deduction, estimated_insurer_contribution_paise=insurer, estimated_patient_expense_paise=patient, coverage_percentage_bps=(insurer * 10000 // gross if gross else 0), remaining_coverage_after_hypothetical_claim_paise=policy.remaining_sum_insured_paise, line_item_calculations=item_calcs, calculation_trace=traces, policy_clause_references=references, warnings=warnings, assumptions=policy.assumptions, result_status="requires_manual_review" if validation.status == "manual_review" else "complete", disclaimer=DISCLAIMER)

