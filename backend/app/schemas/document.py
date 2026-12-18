from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DocumentMetadata(BaseModel):
    document_id: str
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    page_count: int
    status: Literal["ready", "extracting", "extracted", "failed", "deleted"]
    created_at: datetime
    extraction_id: str | None = None
    privacy_notice: str = "Uploaded documents are stored locally for this single-user development workflow and are sent to Gemini only when extraction is explicitly started."


class DocumentUploadResponse(BaseModel):
    document: DocumentMetadata
    duplicate_of: str | None = None

