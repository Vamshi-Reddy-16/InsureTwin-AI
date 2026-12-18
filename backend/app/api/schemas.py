from typing import Literal

from pydantic import BaseModel, Field

from app.models.estimate import HospitalEstimate
from app.models.policy import PolicyModel, PolicyValidationResult
from app.models.result import CalculationResult


class PolicyValidationRequest(BaseModel):
    policy: PolicyModel


class CalculationRequest(BaseModel):
    policy: PolicyModel | None = None
    use_demo_policy: bool = False
    approved_policy_version_id: str | None = None
    estimate: HospitalEstimate


class ComparisonRequest(BaseModel):
    policy: PolicyModel | None = None
    use_demo_policy: bool = False
    approved_policy_version_id: str | None = None
    estimates: list[HospitalEstimate] = Field(min_length=2, max_length=5)


class SensitivityRequest(BaseModel):
    policy: PolicyModel | None = None
    use_demo_policy: bool = False
    approved_policy_version_id: str | None = None
    baseline_estimate: HospitalEstimate
    variable: Literal["daily_room_cost_paise", "chargeable_days", "treatment_cost_paise", "remaining_coverage_paise", "copayment_percent"]
    values: list[int] = Field(min_length=2, max_length=21)


class ComparisonResponse(BaseModel):
    results: list[CalculationResult]
    ranked_by_patient_expense_simulation_ids: list[str]


class SensitivityPoint(BaseModel):
    value: int
    estimated_patient_expense_paise: int
    estimated_insurer_contribution_paise: int
    coverage_percentage_bps: int


class SensitivityResponse(BaseModel):
    variable: str
    points: list[SensitivityPoint]
    breakpoints: list[dict[str, int | str]]

