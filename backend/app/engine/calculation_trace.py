from typing import Any

from app.models.result import CalculationTraceEntry


def trace_entry(step: int, rule_id: str, rule_type: str, source: list[str], categories: list[str], before: int, deducted: int, after: int, parameters: dict[str, Any], expression: str, explanation: str, status: str = "applied") -> CalculationTraceEntry:
    return CalculationTraceEntry(step_number=step, rule_id=rule_id, rule_type=rule_type, source_clause_ids=source, applicable_expense_categories=categories, amount_before_paise=before, amount_deducted_paise=deducted, amount_after_paise=after, parameters=parameters, expression=expression, explanation=explanation, status=status)

