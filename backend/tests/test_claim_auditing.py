from app.claims.models import ClaimCase, HospitalBill, Settlement
from app.claims.reconciliation_engine import reconcile
from app.repositories.demo_repository import policy_model
from app.repositories.demo_repository import scenarios
from app.models.policy import PolicyRule, RuleType
from app.engine.calculator import calculate
from app.repositories.demo_repository import estimate_from_scenario

def deluxe_bill():
    return HospitalBill(room_category="Deluxe Room", daily_room_tariff_paise=800000, chargeable_days=5, line_items=[
        {"line_item_id":"room","description":"Room charges","category":"room","amount_paise":4000000,"review_status":"approved"},
        {"line_item_id":"treatment","description":"Treatment charges","category":"treatment","amount_paise":12000000,"review_status":"approved"},
        {"line_item_id":"consumables","description":"Non-covered consumables","category":"consumables","amount_paise":1000000,"review_status":"approved"}], gross_bill_paise=17000000, final_net_bill_paise=17000000, review_status="approved")

def test_fully_reconciled_deluxe_case():
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=deluxe_bill(), settlement=Settlement(approved_amount_paise=7200000, paid_amount_paise=7200000, payment_status="paid", patient_contribution_paise=9800000, review_status="approved"), human_review_status="approved")
    audit = reconcile(case, policy_model())
    assert audit.calculation_completeness == "complete"
    assert audit.expected_insurer_contribution_paise == 7200000
    assert audit.settlement_difference_paise == 0
    assert audit.findings[0].category == "MATCHED_DEDUCTION"

def test_additional_deduction_is_neutral_finding():
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=deluxe_bill(), settlement=Settlement(approved_amount_paise=5200000, paid_amount_paise=5200000, payment_status="paid", review_status="approved"), human_review_status="approved")
    audit = reconcile(case, policy_model())
    assert audit.unexplained_deduction_paise == 2000000
    assert any(x.category == "AMOUNT_MISMATCH" and x.difference_paise == 2000000 for x in audit.findings)

def test_pending_payment_is_not_rejection():
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=deluxe_bill(), settlement=Settlement(approved_amount_paise=7200000, paid_amount_paise=4000000, payment_status="pending", review_status="approved"), human_review_status="approved")
    audit = reconcile(case, policy_model())
    assert audit.settlement_difference_paise == 0
    assert any(x.category == "PAYMENT_PENDING" for x in audit.findings)

def test_inconsistent_bill_abstains_before_calculation():
    bill = deluxe_bill(); bill.final_net_bill_paise = 16900000
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=bill, settlement=Settlement(approved_amount_paise=7200000, review_status="approved"), human_review_status="approved")
    audit = reconcile(case, policy_model())
    assert audit.calculation_completeness == "incomplete"
    assert audit.findings[0].category == "BILL_TOTAL_MISMATCH"

def test_fully_reconciled_standard_room_case():
    raw = scenarios()["scenarios"][1]
    bill = HospitalBill(room_category=raw["name"], daily_room_tariff_paise=raw["daily_room_rent_paise"], chargeable_days=raw["hospitalization_days"], line_items=[
        {"line_item_id":"room","description":"Room charges","category":"room","amount_paise":raw["actual_room_charges_paise"],"review_status":"approved"},
        {"line_item_id":"treatment","description":"Treatment charges","category":"treatment","amount_paise":raw["treatment_charges_paise"],"review_status":"approved"},
        {"line_item_id":"consumables","description":"Consumables","category":"consumables","amount_paise":raw["non_covered_consumables_paise"],"review_status":"approved"}], final_net_bill_paise=raw["total_hospital_bill_paise"], review_status="approved")
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=bill, settlement=Settlement(approved_amount_paise=12600000, paid_amount_paise=12600000, payment_status="paid", review_status="approved"), human_review_status="approved")
    audit = reconcile(case, policy_model())
    assert audit.expected_insurer_contribution_paise == 12600000
    assert audit.settlement_difference_paise == 0

def test_deductible_is_applied_without_breaking_reconciliation():
    policy = policy_model().model_copy(deep=True)
    policy.rules.append(PolicyRule(rule_id="R-DED-01", rule_type=RuleType.DEDUCTIBLE, applicable_expense_categories=["room","treatment"], source_clause_ids=["P-08"], explanation="Synthetic deductible", execution_order=60, parameters={"amount_paise":100000}))
    result = calculate(policy, estimate_from_scenario(scenarios()["scenarios"][0]))
    assert result.deductible_amount_paise == 100000
    assert result.estimated_insurer_contribution_paise + result.estimated_patient_expense_paise == result.total_hospital_expenses_paise

def test_treatment_sublimit_and_coverage_exhaustion_are_bounded():
    policy = policy_model().model_copy(deep=True)
    policy.rules.append(PolicyRule(rule_id="R-SUB-01", rule_type=RuleType.TREATMENT_SUBLIMIT, applicable_expense_categories=["treatment"], source_clause_ids=["P-08"], explanation="Synthetic treatment sub-limit", execution_order=50, parameters={"amount_paise":1000000}))
    policy.remaining_sum_insured_paise = 500000
    result = calculate(policy, estimate_from_scenario(scenarios()["scenarios"][0]))
    assert result.treatment_sublimit_deductions_paise >= 0
    assert result.estimated_insurer_contribution_paise <= 500000

def test_duplicate_deductions_are_flagged_and_counted_once():
    bill = deluxe_bill()
    settlement = Settlement(approved_amount_paise=7200000, paid_amount_paise=7200000, payment_status="paid", review_status="approved", deductions=[
        {"deduction_id":"dup","description":"Room deduction","amount_paise":2000000},
        {"deduction_id":"dup","description":"Room deduction repeated","amount_paise":2000000}])
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=bill, settlement=settlement, human_review_status="approved")
    audit = reconcile(case, policy_model())
    assert audit.actual_documented_deductions_paise == 2000000
    assert sum(x.contributes_to_reconciliation for x in audit.findings) == 0
    assert any(x.category == "DUPLICATE_DEDUCTION_CANDIDATE" for x in audit.findings)

def test_unsupported_policy_condition_abstains():
    policy = policy_model().model_copy(deep=True)
    policy.unsupported_conditions = ["Synthetic restoration condition"]
    case = ClaimCase(approved_policy_id="insuretwin-demo-policy", hospital_bill=deluxe_bill(), settlement=Settlement(approved_amount_paise=7200000, review_status="approved"), human_review_status="approved")
    audit = reconcile(case, policy)
    assert audit.calculation_completeness == "unsupported"
    assert audit.findings[0].category == "UNSUPPORTED_POLICY_CONDITION"
