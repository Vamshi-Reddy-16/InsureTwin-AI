from typing import Literal

from pydantic import BaseModel, Field

from app.models.policy import PolicyModel, PolicyValidationResult
from app.schemas.extraction import PolicyExtraction


class PolicyDraft(BaseModel):
    draft_id: str
    document_id: str | None = None
    status: Literal["draft", "needs_review", "validated", "approved", "rejected"]
    extraction_provider: Literal["gemini", "demo", "manual"]
    extraction: PolicyExtraction
    executable_policy: PolicyModel | None = None
    validation: PolicyValidationResult | None = None
    version: int = 1
    change_history: list[dict] = Field(default_factory=list)
    original_extraction: PolicyExtraction | None = None
    manual_edits: list[dict] = Field(default_factory=list)


class PolicyVersion(BaseModel):
    policy_id: str
    version_id: str
    source_document_id: str | None = None
    created_at: str
    structured_policy_data: PolicyModel
    extraction_provenance: dict = Field(default_factory=dict)
    manual_edits: list[dict] = Field(default_factory=list)
    review_status: str
    approval_status: Literal["approved"] = "approved"


class DraftPatch(BaseModel):
    extraction: PolicyExtraction | None = None
    executable_policy: PolicyModel | None = None
    change_summary: str = "Human review update"

