from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


Language = Literal["en", "te", "hi"]


class CopilotContext(BaseModel):
    claim_id: str | None = None
    policy_id: str | None = None
    approved_policy_version_id: str | None = None
    document_id: str | None = None
    clause_id: str | None = None
    selected_node_id: str | None = None
    language: Language = "en"
    current_estimate: dict[str, Any] | None = None
    comparison_estimates: list[dict[str, Any]] = Field(default_factory=list)


class ConversationCreate(BaseModel):
    title: str = Field(default="New financial conversation", min_length=1, max_length=120)
    context: CopilotContext = Field(default_factory=CopilotContext)


class ConversationMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    context: CopilotContext | None = None


class ConversationSummary(BaseModel):
    conversation_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int
    context: CopilotContext


class ConversationMessage(BaseModel):
    message_id: str
    role: Literal["user", "assistant"]
    text: str
    created_at: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    citation_id: str
    document_id: str | None = None
    document_name: str | None = None
    policy_id: str | None = None
    policy_version_id: str | None = None
    clause_id: str | None = None
    page_number: int | None = None
    excerpt: str
    source_type: Literal["policy_clause", "approved_document", "engine_documentation", "synthetic_fixture"]
    verification_status: Literal["verified", "not_found", "scope_mismatch", "needs_review"]
    retrieval_mode: Literal["hybrid", "lexical", "semantic", "direct"] = "hybrid"


class FinancialFact(BaseModel):
    label: str
    value_paise: int | None = None
    value_percent: int | None = None
    source: Literal["deterministic_engine", "approved_policy", "validated_input", "claim_audit", "reviewed_settlement"]


class ToolExecution(BaseModel):
    name: str
    status: Literal["completed", "failed", "skipped"]
    summary: str
    duration_ms: int | None = None


class CopilotResponse(BaseModel):
    conversation_id: str
    message_id: str
    response_status: Literal["complete", "needs_context", "provider_unavailable", "error"]
    answer: str
    detected_task: str
    active_policy_id: str | None = None
    active_policy_version_id: str | None = None
    language: Language = "en"
    financial_facts: list[FinancialFact] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    tool_executions: list[ToolExecution] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    unsupported_conditions: list[str] = Field(default_factory=list)
    suggested_follow_ups: list[str] = Field(default_factory=list)
    model: str | None = None
    provider_status: Literal["live", "offline", "unconfigured", "error"]
    execution_duration_ms: int
    disclaimer: str


class IndexRequest(BaseModel):
    force_rebuild: bool = False
    use_embeddings: bool = True


class IndexStatus(BaseModel):
    policy_version_id: str
    chunk_count: int
    embedding_model: str | None = None
    dimensions: int | None = None
    provider_status: Literal["live", "lexical_only", "error"]
    indexed_at: str | None = None

