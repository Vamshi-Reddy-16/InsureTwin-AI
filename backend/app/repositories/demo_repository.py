import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

def _load(name: str):
    return json.loads((ROOT / "data" / "synthetic" / name).read_text())

def policy(): return _load("policy.json")
def scenarios(): return _load("scenarios.json")
def digital_twin(): return _load("digital_twin.json")

def policy_model():
    from app.models.policy import PolicyModel, PolicyRule, RuleType
    raw = policy()
    clauses = raw["clauses"]
    rules = [
        PolicyRule(rule_id="R-ROOM-01", rule_type=RuleType.ROOM_RENT_LIMIT, applicable_expense_categories=["room"], source_clause_ids=["P-03"], explanation="Room expenses are limited to the eligible daily room-rent amount.", execution_order=30, parameters={"daily_limit_paise": raw["eligible_daily_room_rent_paise"]}),
        PolicyRule(rule_id="R-PROP-01", rule_type=RuleType.PROPORTIONATE_DEDUCTION, applicable_expense_categories=["treatment"], source_clause_ids=["P-04"], explanation="The room eligibility ratio applies to specified treatment charges when the room exceeds the limit.", execution_order=40, parameters={"trigger": "room_exceeds_limit"}),
        PolicyRule(rule_id="R-EXCL-01", rule_type=RuleType.EXCLUDED_EXPENSE, applicable_expense_categories=["consumables"], source_clause_ids=["P-06"], explanation="Specified consumables are excluded from eligible expenses.", execution_order=20, parameters={}),
        PolicyRule(rule_id="R-COPAY-01", rule_type=RuleType.COPAYMENT, applicable_expense_categories=["room", "treatment", "doctor_fees", "diagnostics", "medicines", "other"], source_clause_ids=["P-05"], explanation="A co-payment applies after eligible expenses are calculated.", execution_order=70, parameters={"percentage": raw["copayment_percent"]}),
        PolicyRule(rule_id="R-CAP-01", rule_type=RuleType.REMAINING_COVERAGE_LIMIT, source_clause_ids=["P-08"], explanation="Insurer contribution cannot exceed remaining available coverage.", execution_order=80, parameters={}),
    ]
    return PolicyModel(policy_id=raw["id"], policy_name=raw["name"], schema_version="2.0", provenance="synthetic_fixture", currency="INR", total_sum_insured_paise=raw["sum_insured_paise"], remaining_sum_insured_paise=raw["remaining_coverage_paise"], clauses=clauses, rules=rules, assumptions=["This is a fictional policy profile.", "Proportionate deduction applies only to the configured treatment category.", "Waiting periods, medical necessity and network-dependent coverage are outside this profile."], unsupported_conditions=[])

def estimate_from_scenario(scenario: dict) -> "HospitalEstimate":
    from app.models.estimate import HospitalEstimate, HospitalLineItem
    return HospitalEstimate(estimate_id=scenario["id"], room_category=scenario["name"], daily_room_cost_paise=scenario["daily_room_rent_paise"], chargeable_days=scenario["hospitalization_days"], line_items=[HospitalLineItem(line_item_id=f"{scenario['id']}-room", description="Room charges", category="room", amount_paise=scenario["actual_room_charges_paise"]), HospitalLineItem(line_item_id=f"{scenario['id']}-treatment", description="Treatment charges", category="treatment", amount_paise=scenario["treatment_charges_paise"]), HospitalLineItem(line_item_id=f"{scenario['id']}-consumables", description="Non-covered consumables", category="consumables", amount_paise=scenario["non_covered_consumables_paise"])])

