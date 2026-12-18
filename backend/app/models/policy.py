from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RuleType(str, Enum):
    ROOM_RENT_LIMIT = "ROOM_RENT_LIMIT"
    PROPORTIONATE_DEDUCTION = "PROPORTIONATE_DEDUCTION"
    EXCLUDED_EXPENSE = "EXCLUDED_EXPENSE"
    TREATMENT_SUBLIMIT = "TREATMENT_SUBLIMIT"
    DEDUCTIBLE = "DEDUCTIBLE"
    COPAYMENT = "COPAYMENT"
    REMAINING_COVERAGE_LIMIT = "REMAINING_COVERAGE_LIMIT"


ExpenseCategory = Literal[
    "room", "treatment", "doctor_fees", "diagnostics", "medicines", "consumables", "other"
]


class PolicyRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(min_length=1, max_length=80)
    rule_type: RuleType
    enabled: bool = True
    applicable_expense_categories: list[ExpenseCategory] = Field(default_factory=list)
    source_clause_ids: list[str] = Field(default_factory=list)
    explanation: str = Field(min_length=1)
    verification_status: Literal["reviewed", "requires_verification", "unsupported"] = "reviewed"
    execution_order: int = Field(ge=1, le=100)
    parameters: dict[str, Any] = Field(default_factory=dict)


class PolicyModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str = Field(min_length=1, max_length=120)
    policy_name: str = Field(min_length=1, max_length=200)
    schema_version: str = "2.0"
    provenance: Literal["synthetic_fixture", "manual_input", "document_extracted"] = "synthetic_fixture"
    currency: Literal["INR"] = "INR"
    total_sum_insured_paise: int = Field(ge=0)
    remaining_sum_insured_paise: int = Field(ge=0)
    clauses: list[dict[str, Any]] = Field(default_factory=list)
    rules: list[PolicyRule] = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    unsupported_conditions: list[str] = Field(default_factory=list)
    calculation_profile: str = "fictional-proportionate-v1"


class ValidationIssue(BaseModel):
    field_path: str
    code: str
    message: str
    severity: Literal["error", "warning"]


class PolicyValidationResult(BaseModel):
    status: Literal["valid", "valid_with_warnings", "manual_review", "invalid"]
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)

