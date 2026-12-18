from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from app.api.schemas import ComparisonRequest, SensitivityRequest
from app.engine.policy_validator import validate_policy
from app.models.estimate import HospitalEstimate
from app.repositories.demo_repository import policy_model
from app.services.comparison_service import compare
from app.services.document_store import store
from app.services.sensitivity_service import sensitivity
from app.services.simulation_service import simulate


def _policy(approved_policy_version_id: str | None = None, use_demo_policy: bool = False):
    if use_demo_policy:
        return policy_model()
    if not approved_policy_version_id:
        raise ValueError("An approved_policy_version_id or use_demo_policy=true is required.")
    version = store.get_policy_version(approved_policy_version_id)
    if not version:
        raise ValueError("The selected policy version is not approved or no longer exists.")
    return version.structured_policy_data


def calculate_expenses(
    estimate: dict[str, Any],
    approved_policy_version_id: str | None = None,
    use_demo_policy: bool = False,
) -> dict[str, Any]:
    """Calculate one validated hospital estimate with the authoritative Phase 2 engine."""
    parsed = HospitalEstimate.model_validate(estimate)
    result = simulate(_policy(approved_policy_version_id, use_demo_policy), parsed)
    return result.model_dump(mode="json")


def compare_scenarios(
    estimates: list[dict[str, Any]],
    approved_policy_version_id: str | None = None,
    use_demo_policy: bool = False,
) -> dict[str, Any]:
    """Compare up to five scenarios using the existing deterministic comparison service."""
    if not 2 <= len(estimates) <= 5:
        raise ValueError("Provide between two and five scenarios.")
    parsed = [HospitalEstimate.model_validate(item) for item in estimates]
    results, ranked = compare(_policy(approved_policy_version_id, use_demo_policy), parsed)
    return {"results": [item.model_dump(mode="json") for item in results], "ranked_by_patient_expense_simulation_ids": ranked}


def run_sensitivity_analysis(
    baseline_estimate: dict[str, Any],
    variable: str,
    values: list[int],
    approved_policy_version_id: str | None = None,
    use_demo_policy: bool = False,
) -> dict[str, Any]:
    """Run bounded sensitivity points through the existing deterministic engine."""
    if len(values) > 12:
        raise ValueError("Sensitivity analysis is limited to twelve points.")
    if any(value < 0 for value in values):
        raise ValueError("Sensitivity values must be non-negative.")
    if variable == "copayment_percent" and any(value > 100 for value in values):
        raise ValueError("Co-payment sensitivity values must be between 0 and 100.")
    parsed = HospitalEstimate.model_validate(baseline_estimate)
    points = sensitivity(_policy(approved_policy_version_id, use_demo_policy), parsed, variable, values)
    return {"variable": variable, "points": points, "breakpoints": []}


def validate_simulation_inputs(estimate: dict[str, Any]) -> dict[str, Any]:
    """Validate simulation inputs without calculating or mutating policy state."""
    parsed = HospitalEstimate.model_validate(estimate)
    return {"valid": True, "estimate_id": parsed.estimate_id, "total_paise": sum(item.amount_paise for item in parsed.line_items)}

