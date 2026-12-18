from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.core.config import settings


EMBEDDING_MODEL = settings.embedding_model
EXPECTED_DIMENSIONS = settings.embedding_dimensions


@dataclass
class EmbeddingResult:
    vector: list[float]
    model: str
    dimensions: int
    content_hash: str


class EmbeddingProvider:
    """Small official google-genai adapter; errors are surfaced as lexical fallback status."""

    def __init__(self, model: str = EMBEDDING_MODEL):
        self.model = model
        self._client = None
        if settings.gemini_api_key:
            from google import genai
            from google.genai import types

            self._client = genai.Client(api_key=settings.gemini_api_key, http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds * 1000)))

    @property
    def configured(self) -> bool:
        return self._client is not None

    def embed(self, content: str) -> EmbeddingResult:
        if not self._client:
            raise RuntimeError("GEMINI_API_KEY is not configured for embeddings.")
        result = self._client.models.embed_content(model=self.model, contents=f"task: search result | query: {content}")
        embeddings = getattr(result, "embeddings", None) or []
        vector = list(getattr(embeddings[0], "values", []) or []) if embeddings else []
        if not vector:
            raise RuntimeError("Gemini returned no embedding vector.")
        return EmbeddingResult(vector=vector, model=self.model, dimensions=len(vector), content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest())

