from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from app.engine.calculator import calculate
from app.engine.policy_validator import validate_policy
from app.main import app
from app.models.estimate import HospitalEstimate, HospitalLineItem
from app.models.policy import PolicyRule, RuleType
from app.repositories.demo_repository import estimate_from_scenario, policy_model, scenarios


def estimate(room_daily=800000, days=5, treatment=12000000, consumables=1000000):
    return HospitalEstimate(room_category="Test", daily_room_cost_paise=room_daily, chargeable_days=days, line_items=[HospitalLineItem(line_item_id="room", description="Room", category="room", amount_paise=room_daily * days), HospitalLineItem(line_item_id="treatment", description="Treatment", category="treatment", amount_paise=treatment), HospitalLineItem(line_item_id="consumables", description="Consumables", category="consumables", amount_paise=consumables)])


def test_benchmarks_are_calculated_not_hardcoded():
    for source, insurer, patient in [(scenarios()["scenarios"][0], 7200000, 9800000), (scenarios()["scenarios"][1], 12600000, 2400000)]:
        result = calculate(policy_model(), estimate_from_scenario(source))
        assert (result.estimated_insurer_contribution_paise, result.estimated_patient_expense_paise) == (insurer, patient)
        assert result.estimated_insurer_contribution_paise + result.estimated_patient_expense_paise == result.total_hospital_expenses_paise
        assert result.proportionate_deductions_paise + result.exclusion_deductions_paise + result.room_rent_deductions_paise + result.copayment_amount_paise == result.estimated_patient_expense_paise


def test_zero_room_cost_and_disabled_proportionate_are_safe():
    p = policy_model().model_copy(deep=True)
    for rule in p.rules:
        if rule.rule_type == RuleType.PROPORTIONATE_DEDUCTION:
            rule.enabled = False
    result = calculate(p, estimate(room_daily=0, treatment=1000000))
    assert result.proportionate_deductions_paise == 0
    assert result.estimated_insurer_contribution_paise >= 0


def test_deductible_sublimit_and_coverage_ceiling_reconcile():
    p = policy_model().model_copy(deep=True)
    p.remaining_sum_insured_paise = 3000000
    p.rules.extend([
        PolicyRule(rule_id="R-SUB-01", rule_type=RuleType.TREATMENT_SUBLIMIT, applicable_expense_categories=["treatment"], source_clause_ids=["P-07"], explanation="Treatment cap", execution_order=50, parameters={"amount_paise": 5000000}),
        PolicyRule(rule_id="R-DED-01", rule_type=RuleType.DEDUCTIBLE, applicable_expense_categories=["room", "treatment"], source_clause_ids=["P-08"], explanation="Deductible", execution_order=60, parameters={"amount_paise": 1000000}),
    ])
    result = calculate(p, estimate(treatment=14000000))
    assert result.treatment_sublimit_deductions_paise > 0
    assert result.deductible_amount_paise == 1000000
    assert result.coverage_ceiling_deductions_paise > 0
    assert result.estimated_insurer_contribution_paise == 3000000
    assert result.estimated_insurer_contribution_paise + result.estimated_patient_expense_paise == result.total_hospital_expenses_paise


def test_policy_validation_catches_duplicate_rules_bad_clause_and_percentage():
    p = policy_model().model_copy(deep=True)
    p.rules[0].rule_id = p.rules[1].rule_id
    p.rules[0].source_clause_ids = ["P-999"]
    copay = next(rule for rule in p.rules if rule.rule_type == RuleType.COPAYMENT)
    copay.parameters["percentage"] = 101
    result = validate_policy(p)
    codes = {issue.code for issue in result.errors}
    assert result.status == "invalid"
    assert {"DUPLICATE_RULE_ID", "UNKNOWN_CLAUSE_REFERENCE", "INVALID_PERCENTAGE"} <= codes


def test_manual_inputs_do_not_mutate_policy():
    p = policy_model()
    original = p.remaining_sum_insured_paise
    calculate(p, estimate())
    assert p.remaining_sum_insured_paise == original


def test_api_calculate_compare_sensitivity_and_capabilities():
    client = TestClient(app)
    base = estimate().model_dump()
    calculate_response = client.post("/api/v1/simulations/calculate", json={"use_demo_policy": True, "estimate": base})
    assert calculate_response.status_code == 200
    assert calculate_response.json()["estimated_patient_expense_paise"] == 9800000
    compare_response = client.post("/api/v1/simulations/compare", json={"use_demo_policy": True, "estimates": [base, estimate(room_daily=400000).model_dump()]})
    assert compare_response.status_code == 200
    assert len(compare_response.json()["results"]) == 2
    sensitivity_response = client.post("/api/v1/simulations/sensitivity", json={"use_demo_policy": True, "baseline_estimate": base, "variable": "daily_room_cost_paise", "values": [400000, 800000]})
    assert sensitivity_response.status_code == 200
    assert len(sensitivity_response.json()["points"]) == 2
    assert client.get("/api/v1/engine/capabilities").json()["engine_version"] == "phase2-deterministic-v1"


def test_api_rejects_invalid_sensitivity():
    response = TestClient(app).post("/api/v1/simulations/sensitivity", json={"use_demo_policy": True, "baseline_estimate": estimate().model_dump(), "variable": "copayment_percent", "values": [101, 110]})
    assert response.status_code == 422
