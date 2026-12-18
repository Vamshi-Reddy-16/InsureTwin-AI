from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.engine.money import percentage_to_paise, ratio_to_paise
from app.models.estimate import HospitalEstimate
from app.models.policy import PolicyModel, PolicyRule, RuleType


@dataclass(frozen=True)
class WorkingAmounts:
    gross_paise: int
    excluded_paise: int
    eligible_room_paise: int
    room_deduction_paise: int
    proportionate_deduction_paise: int
    treatment_sublimit_deduction_paise: int
    deductible_paise: int
    copayment_paise: int
    coverage_ceiling_paise: int
    insurer_paise: int


def rule(policy: PolicyModel, rule_type: RuleType) -> PolicyRule | None:
    return next((r for r in sorted(policy.rules, key=lambda r: r.execution_order) if r.rule_type == rule_type and r.enabled), None)


def daily_room_cost(estimate: HospitalEstimate) -> int:
    return estimate.daily_room_cost_paise


def line_total(estimate: HospitalEstimate, categories: set[str]) -> int:
    return sum(item.amount_paise for item in estimate.line_items if item.category in categories)


def eligible_room(policy: PolicyModel, estimate: HospitalEstimate) -> tuple[int, int, Decimal]:
    actual = line_total(estimate, {"room"})
    cap = rule(policy, RuleType.ROOM_RENT_LIMIT)
    if not cap:
        return actual, 0, Decimal("1")
    limit = int(cap.parameters.get("daily_limit_paise", 0)) * estimate.chargeable_days
    eligible = min(actual, limit)
    if estimate.daily_room_cost_paise == 0:
        ratio = Decimal("1")
    else:
        ratio = min(Decimal("1"), Decimal(int(cap.parameters.get("daily_limit_paise", 0))) / Decimal(estimate.daily_room_cost_paise))
    return eligible, actual - eligible, ratio


def proportionate_amount(policy: PolicyModel, estimate: HospitalEstimate, ratio: Decimal, excluded_categories: set[str]) -> int:
    config = rule(policy, RuleType.PROPORTIONATE_DEDUCTION)
    if not config or ratio >= Decimal("1"):
        return 0
    categories = set(config.applicable_expense_categories)
    return sum(item.amount_paise - ratio_to_paise(item.amount_paise, ratio) for item in estimate.line_items if item.category in categories and item.category not in excluded_categories)


def excluded_amount(policy: PolicyModel, estimate: HospitalEstimate) -> int:
    config = rule(policy, RuleType.EXCLUDED_EXPENSE)
    if not config:
        return 0
    return sum(item.amount_paise for item in estimate.line_items if item.category in set(config.applicable_expense_categories))


def treatment_sublimit_amount(policy: PolicyModel, estimate: HospitalEstimate, ratio: Decimal, excluded_categories: set[str]) -> tuple[int, int]:
    config = rule(policy, RuleType.TREATMENT_SUBLIMIT)
    if not config:
        return 0, 0
    categories = set(config.applicable_expense_categories)
    subtotal = sum(ratio_to_paise(item.amount_paise, ratio) for item in estimate.line_items if item.category in categories and item.category not in excluded_categories)
    limit = int(config.parameters.get("amount_paise", 0))
    return max(0, subtotal - limit), min(subtotal, limit)


def deductible_amount(policy: PolicyModel, eligible_before: int) -> int:
    config = rule(policy, RuleType.DEDUCTIBLE)
    if not config:
        return 0
    return min(eligible_before, int(config.parameters.get("amount_paise", 0)))


def copayment_amount(policy: PolicyModel, eligible_after_deductible: int) -> int:
    config = rule(policy, RuleType.COPAYMENT)
    if not config:
        return 0
    return percentage_to_paise(eligible_after_deductible, Decimal(str(config.parameters.get("percentage", 0))))

