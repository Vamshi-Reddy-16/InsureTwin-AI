from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.claims.models import Evidence

class ExtractedBillLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line_item_id: str
    description: str
    quantity: int | None = Field(default=None, ge=1)
    unit_price_paise: int | None = Field(default=None, ge=0)
    amount_paise: int | None = Field(default=None, ge=0)
    expense_category: Literal["room", "treatment", "doctor_fees", "diagnostics", "medicines", "consumables", "other", "unknown"] = "unknown"
    evidence: list[Evidence] = Field(default_factory=list)

class HospitalBillExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hospital_name: str | None = None
    bill_reference: str | None = None
    admission_date: str | None = None
    discharge_date: str | None = None
    room_category: str | None = None
    daily_room_tariff_paise: int | None = Field(default=None, ge=0)
    chargeable_days: int | None = Field(default=None, ge=0)
    line_items: list[ExtractedBillLine] = Field(default_factory=list)
    discounts_paise: int | None = Field(default=None, ge=0)
    taxes_paise: int | None = Field(default=None, ge=0)
    gross_bill_paise: int | None = Field(default=None, ge=0)
    final_net_bill_paise: int | None = Field(default=None, ge=0)
    currency: Literal["INR"] = "INR"
    validation_errors: list[str] = Field(default_factory=list)
    extraction_notes: list[str] = Field(default_factory=list)

class ExtractedDeduction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deduction_id: str
    description: str
    amount_paise: int | None = Field(default=None, ge=0)
    category: Literal["room", "treatment", "doctor_fees", "diagnostics", "medicines", "consumables", "other", "unknown"] = "unknown"
    policy_clause_ids: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)

class SettlementExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_reference: str | None = None
    claimed_amount_paise: int | None = Field(default=None, ge=0)
    approved_amount_paise: int | None = Field(default=None, ge=0)
    paid_amount_paise: int | None = Field(default=None, ge=0)
    pending_amount_paise: int | None = Field(default=None, ge=0)
    patient_contribution_paise: int | None = Field(default=None, ge=0)
    deductions: list[ExtractedDeduction] = Field(default_factory=list)
    referenced_policy_clause_ids: list[str] = Field(default_factory=list)
    settlement_date: str | None = None
    settlement_status: str | None = None
    payment_status: Literal["paid", "partial", "pending", "unknown"] = "unknown"
    validation_errors: list[str] = Field(default_factory=list)
    extraction_notes: list[str] = Field(default_factory=list)

def validate_bill_extraction(value: HospitalBillExtraction) -> HospitalBillExtraction:
    values = [x.amount_paise for x in value.line_items if x.amount_paise is not None]
    if len(values) != len(value.line_items): value.validation_errors.append("One or more line-item amounts are unknown.")
    if value.gross_bill_paise is not None and values and sum(values) != value.gross_bill_paise:
        value.validation_errors.append("Line-item totals do not match the declared gross bill.")
    if value.final_net_bill_paise is not None and value.gross_bill_paise is not None:
        expected = value.gross_bill_paise - (value.discounts_paise or 0) + (value.taxes_paise or 0)
        if expected != value.final_net_bill_paise: value.validation_errors.append("Gross, discount, tax and final totals do not reconcile.")
    return value

def validate_settlement_extraction(value: SettlementExtraction) -> SettlementExtraction:
    if value.approved_amount_paise is None and value.paid_amount_paise is None:
        value.validation_errors.append("No approved or paid insurer amount was found.")
    if value.paid_amount_paise is not None and value.approved_amount_paise is not None and value.paid_amount_paise > value.approved_amount_paise:
        value.validation_errors.append("Paid amount cannot exceed approved amount.")
    if value.payment_status in {"pending", "partial"} and value.pending_amount_paise is None and value.approved_amount_paise is not None and value.paid_amount_paise is not None:
        value.pending_amount_paise = value.approved_amount_paise - value.paid_amount_paise
    return value
