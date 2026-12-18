from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CalculationTraceEntry(BaseModel):
    step_number: int
    rule_id: str
    rule_type: str
    source_clause_ids: list[str] = Field(default_factory=list)
    applicable_expense_categories: list[str] = Field(default_factory=list)
    amount_before_paise: int
    amount_deducted_paise: int
    amount_after_paise: int
    parameters: dict[str, Any] = Field(default_factory=dict)
    expression: str
    explanation: str
    status: Literal["applied", "skipped", "unsupported"]


class LineItemCalculation(BaseModel):
    line_item_id: str
    category: str
    gross_amount_paise: int
    excluded_amount_paise: int = 0
    eligible_amount_paise: int = 0
    deductions_paise: int = 0


class CalculationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simulation_id: str
    policy_id: str
    policy_schema_version: str
    calculation_engine_version: str
    currency: str
    total_hospital_expenses_paise: int
    eligible_room_expenses_paise: int
    eligible_treatment_expenses_paise: int
    eligible_expenses_before_copay_paise: int
    exclusion_deductions_paise: int
    room_rent_deductions_paise: int
    proportionate_deductions_paise: int
    treatment_sublimit_deductions_paise: int
    deductible_amount_paise: int
    copayment_amount_paise: int
    coverage_ceiling_deductions_paise: int
    estimated_insurer_contribution_paise: int
    estimated_patient_expense_paise: int
    coverage_percentage_bps: int
    remaining_coverage_after_hypothetical_claim_paise: int
    line_item_calculations: list[LineItemCalculation]
    calculation_trace: list[CalculationTraceEntry]
    policy_clause_references: list[str]
    warnings: list[str]
    assumptions: list[str]
    result_status: Literal["complete", "requires_manual_review", "unsupported"]
    disclaimer: str

