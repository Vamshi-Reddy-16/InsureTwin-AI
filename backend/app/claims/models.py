from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.estimate import HospitalEstimate, HospitalLineItem
from app.models.policy import ExpenseCategory

MoneyStatus = Literal["known", "unknown", "pending"]
ReviewStatus = Literal["unreviewed", "in_review", "reviewed", "approved"]

class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: str | None = None
    document_type: str
    page_number: int | None = Field(default=None, ge=1)
    quotation: str | None = None
    verification_status: Literal["text_verified", "visually_reviewed", "unverified"] = "unverified"

class BillLineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line_item_id: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=240)
    category: ExpenseCategory | None = None
    quantity: int = Field(default=1, ge=1)
    unit_price_paise: int | None = Field(default=None, ge=0)
    amount_paise: int | None = Field(default=None, ge=0)
    review_status: ReviewStatus = "unreviewed"
    original_amount_paise: int | None = Field(default=None, ge=0)
    manual_override_reason: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_total(self):
        if self.amount_paise is not None and self.unit_price_paise is not None and self.amount_paise != self.quantity * self.unit_price_paise:
            raise ValueError("Line-item amount does not equal quantity × unit price.")
        return self

class HospitalBill(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: str | None = None
    hospital_name: str | None = None
    bill_reference: str | None = None
    admission_date: str | None = None
    discharge_date: str | None = None
    room_category: str = "Unknown room"
    daily_room_tariff_paise: int | None = Field(default=None, ge=0)
    chargeable_days: int | None = Field(default=None, ge=0)
    line_items: list[BillLineItem] = Field(min_length=1)
    gross_bill_paise: int | None = Field(default=None, ge=0)
    discounts_paise: int = Field(default=0, ge=0)
    taxes_paise: int = Field(default=0, ge=0)
    final_net_bill_paise: int | None = Field(default=None, ge=0)
    currency: Literal["INR"] = "INR"
    review_status: ReviewStatus = "unreviewed"
    evidence: list[Evidence] = Field(default_factory=list)

    def known_items(self) -> list[BillLineItem]:
        return [item for item in self.line_items if item.amount_paise is not None and item.category is not None]

    def to_estimate(self) -> HospitalEstimate:
        if self.daily_room_tariff_paise is None or self.chargeable_days is None or not self.known_items():
            raise ValueError("Hospital bill is incomplete: room tariff, chargeable days, categories and amounts are required.")
        return HospitalEstimate(estimate_id=self.bill_reference or "claim-bill", room_category=self.room_category, daily_room_cost_paise=self.daily_room_tariff_paise, chargeable_days=self.chargeable_days, line_items=[HospitalLineItem(line_item_id=x.line_item_id, description=x.description, category=x.category, amount_paise=x.amount_paise or 0) for x in self.known_items()])

class SettlementDeduction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deduction_id: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=240)
    category: ExpenseCategory | None = None
    amount_paise: int = Field(ge=0)
    policy_clause_ids: list[str] = Field(default_factory=list)
    review_status: ReviewStatus = "unreviewed"
    original_amount_paise: int | None = Field(default=None, ge=0)
    manual_override_reason: str | None = Field(default=None, max_length=500)
    evidence: list[Evidence] = Field(default_factory=list)

class Settlement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: str | None = None
    claim_reference: str | None = None
    claimed_amount_paise: int | None = Field(default=None, ge=0)
    approved_amount_paise: int | None = Field(default=None, ge=0)
    paid_amount_paise: int | None = Field(default=None, ge=0)
    patient_contribution_paise: int | None = Field(default=None, ge=0)
    pending_amount_paise: int | None = Field(default=None, ge=0)
    documented_deductions_total_paise: int | None = Field(default=None, ge=0)
    deductions: list[SettlementDeduction] = Field(default_factory=list)
    payment_status: Literal["paid", "partial", "pending", "unknown"] = "unknown"
    settlement_date: str | None = None
    review_status: ReviewStatus = "unreviewed"
    evidence: list[Evidence] = Field(default_factory=list)

class ClaimCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str = Field(default_factory=lambda: f"claim-{uuid4().hex[:12]}")
    claim_reference: str | None = None
    title: str = "Untitled claim audit"
    approved_policy_id: str
    approved_policy_version_id: str | None = None
    previous_simulation_id: str | None = None
    hospital_bill_document_id: str | None = None
    settlement_letter_document_id: str | None = None
    status: Literal["draft", "documents_uploaded", "extraction_complete", "human_review", "validated", "audited", "archived"] = "draft"
    document_processing_status: str = "not_started"
    human_review_status: ReviewStatus = "unreviewed"
    audit_status: Literal["not_started", "incomplete", "complete", "superseded"] = "not_started"
    hospital_bill: HospitalBill | None = None
    settlement: Settlement | None = None
    extracted_hospital_bill: dict | None = None
    extracted_settlement: dict | None = None
    hospital_bill_version: int = 0
    settlement_version: int = 0
    extraction_status: dict[str, str] = Field(default_factory=dict)
    review_history: list[dict] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    modified_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AuditFinding(BaseModel):
    finding_id: str
    category: str
    description: str
    expected_amount_paise: int | None = None
    actual_amount_paise: int | None = None
    difference_paise: int | None = None
    relevant_financial_rule: str | None = None
    hospital_bill_evidence: list[Evidence] = Field(default_factory=list)
    settlement_evidence: list[Evidence] = Field(default_factory=list)
    policy_clause_evidence: list[str] = Field(default_factory=list)
    review_status: Literal["open", "reviewed"] = "open"
    suggested_clarification_question: str | None = None
    contributes_to_reconciliation: bool = False
    severity: Literal["info", "low", "medium", "high"] = "info"

class ClaimAudit(BaseModel):
    audit_id: str = Field(default_factory=lambda: f"audit-{uuid4().hex[:12]}")
    claim_id: str
    audit_engine_version: str
    policy_version_id: str | None = None
    input_bill_version: int = 0
    input_settlement_version: int = 0
    total_hospital_bill_paise: int | None = None
    expected_insurer_contribution_paise: int | None = None
    expected_patient_contribution_paise: int | None = None
    actual_approved_insurer_amount_paise: int | None = None
    actual_paid_insurer_amount_paise: int | None = None
    documented_patient_contribution_paise: int | None = None
    expected_total_deductions_paise: int | None = None
    actual_documented_deductions_paise: int | None = None
    unexplained_deduction_paise: int = 0
    settlement_difference_paise: int | None = None
    unreconciled_balance_paise: int | None = None
    calculation_completeness: Literal["complete", "incomplete", "unsupported"] = "incomplete"
    findings: list[AuditFinding] = Field(default_factory=list)
    calculation_result: dict | None = None
    disclaimer: str = "This audit compares documented settlement information with estimated financial outcomes under the supplied policy conditions and supported calculation rules. Identified differences require verification and do not establish legal entitlement, insurer misconduct or guaranteed reimbursement."
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
