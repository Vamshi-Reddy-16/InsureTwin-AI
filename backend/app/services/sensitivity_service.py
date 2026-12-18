from copy import deepcopy

from app.engine.calculator import calculate
from app.models.estimate import HospitalEstimate
from app.models.policy import PolicyModel


def sensitivity(policy: PolicyModel, baseline: HospitalEstimate, variable: str, values: list[int]):
    points = []
    for value in values:
        estimate = deepcopy(baseline)
        current_policy = deepcopy(policy)
        if variable == "daily_room_cost_paise":
            estimate.daily_room_cost_paise = value
            room_items = [item for item in estimate.line_items if item.category == "room"]
            for item in room_items:
                item.amount_paise = value * estimate.chargeable_days
        elif variable == "chargeable_days":
            estimate.chargeable_days = value
            room_items = [item for item in estimate.line_items if item.category == "room"]
            for item in room_items:
                item.amount_paise = estimate.daily_room_cost_paise * value
        elif variable == "treatment_cost_paise":
            for item in estimate.line_items:
                if item.category == "treatment":
                    item.amount_paise = value
        elif variable == "remaining_coverage_paise":
            current_policy.remaining_sum_insured_paise = value
        elif variable == "copayment_percent":
            for rule in current_policy.rules:
                if rule.rule_type.value == "COPAYMENT":
                    rule.parameters["percentage"] = value
        result = calculate(current_policy, estimate)
        points.append({"value": value, "estimated_patient_expense_paise": result.estimated_patient_expense_paise, "estimated_insurer_contribution_paise": result.estimated_insurer_contribution_paise, "coverage_percentage_bps": result.coverage_percentage_bps})
    return points

