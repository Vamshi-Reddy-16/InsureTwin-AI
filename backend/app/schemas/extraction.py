from typing import Any, Literal

from pydantic import BaseModel, Field


class EvidenceReference(BaseModel):
    quote: str | None = None
    page_number: int | None = Field(default=None, ge=1)
    section_heading: str | None = None
    evidence_type: Literal["text_verified", "visually_extracted", "unverified"] = "unverified"
    verification_status: Literal["verified", "needs_review", "not_found"] = "needs_review"


class ExtractedValue(BaseModel):
    value: Any = None
    status: Literal["extracted", "missing", "ambiguous", "conflicting", "unsupported", "manually_verified"] = "missing"
    evidence: list[EvidenceReference] = Field(default_factory=list)
    requires_human_review: bool = True
    assumptions: list[str] = Field(default_factory=list)


class ExtractedRule(BaseModel):
    rule_id: str
    rule_type: str
    enabled: bool = True
    value: ExtractedValue = Field(default_factory=ExtractedValue)
    applicable_expense_categories: list[str] = Field(default_factory=list)
    source_clause_ids: list[str] = Field(default_factory=list)
    explanation: str = ""
    unsupported: bool = False


class PolicyExtraction(BaseModel):
    provider: ExtractedValue = Field(default_factory=ExtractedValue)
    policy_name: ExtractedValue = Field(default_factory=ExtractedValue)
    policy_type: ExtractedValue = Field(default_factory=ExtractedValue)
    sum_insured_paise: ExtractedValue = Field(default_factory=ExtractedValue)
    currency: ExtractedValue = Field(default_factory=lambda: ExtractedValue(value="INR", status="extracted", requires_human_review=False))
    policy_period: ExtractedValue = Field(default_factory=ExtractedValue)
    rules: list[ExtractedRule] = Field(default_factory=list)
    unsupported_conditions: list[ExtractedValue] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    extraction_notes: list[str] = Field(default_factory=list)


class ExtractionJob(BaseModel):
    extraction_id: str
    document_id: str
    status: Literal["queued", "running", "succeeded", "failed", "incomplete"]
    provider: Literal["gemini", "demo", "unavailable"]
    model: str | None = None
    draft_id: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    extraction: PolicyExtraction | None = None

