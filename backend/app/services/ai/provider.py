from pathlib import Path
from typing import Protocol

from app.schemas.extraction import PolicyExtraction


class ExtractionProviderError(RuntimeError):
    def __init__(self, code: str, message: str, retryable: bool = False):
        self.code = code
        self.retryable = retryable
        super().__init__(message)


class PolicyExtractionProvider(Protocol):
    provider_name: str
    model_name: str | None

    def extract(self, document_path: Path, page_text: list[str]) -> PolicyExtraction: ...

