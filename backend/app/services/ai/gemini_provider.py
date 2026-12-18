from __future__ import annotations

import time
from pathlib import Path

from app.core.config import settings
from app.schemas.extraction import PolicyExtraction
from app.services.ai.extraction_prompts import SYSTEM_PROMPT, USER_PROMPT
from app.services.ai.provider import ExtractionProviderError


class GeminiProvider:
    provider_name = "gemini"

    def __init__(self, api_key: str | None = None, model: str | None = None, max_retries: int | None = None):
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model_name = model or settings.gemini_model
        self.max_retries = settings.gemini_max_retries if max_retries is None else max_retries
        if not self.api_key:
            raise ExtractionProviderError("GEMINI_NOT_CONFIGURED", "GEMINI_API_KEY is not configured on the backend.")
        try:
            from google import genai
            from google.genai import types
            self._genai = genai
            self.client = genai.Client(api_key=self.api_key, http_options=types.HttpOptions(timeout=int(settings.gemini_timeout_seconds * 1000)))
        except Exception as exc:
            raise ExtractionProviderError("GEMINI_SDK_UNAVAILABLE", "The Google Gen AI SDK is not available.") from exc

    def extract(self, document_path: Path, page_text: list[str]) -> PolicyExtraction:
        from google.genai import types
        pdf_bytes = document_path.read_bytes()
        contents = [types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"), USER_PROMPT]
        config = types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=PolicyExtraction.model_json_schema(), system_instruction=SYSTEM_PROMPT)
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(model=self.model_name, contents=contents, config=config)
                text = getattr(response, "text", None)
                if not text:
                    raise ExtractionProviderError("EMPTY_GEMINI_RESPONSE", "Gemini returned no structured extraction.", retryable=True)
                return PolicyExtraction.model_validate_json(text)
            except ExtractionProviderError as exc:
                last_error = exc
            except Exception as exc:
                last_error = exc
                message = str(exc).lower()
                if any(term in message for term in ("api key", "unauthorized", "permission", "authentication")):
                    raise ExtractionProviderError("GEMINI_AUTH_ERROR", "Gemini rejected the configured API key or permissions.") from exc
                if "quota" in message or "resource exhausted" in message:
                    raise ExtractionProviderError("GEMINI_QUOTA_EXHAUSTED", "Gemini quota was exhausted.") from exc
                if not any(term in message for term in ("timeout", "tempor", "unavailable", "429", "503", "connection")):
                    raise ExtractionProviderError("GEMINI_REQUEST_FAILED", "Gemini extraction failed.") from exc
            if attempt < self.max_retries:
                time.sleep(2 ** attempt)
        raise ExtractionProviderError("GEMINI_RETRY_EXHAUSTED", "Gemini extraction failed after bounded retries.", retryable=True) from last_error

    def extract_structured(self, document_path: Path, system_instruction: str, user_prompt: str, response_model):
        """Run a consent-gated multimodal extraction and return only validated structured output."""
        from google.genai import types
        contents = [types.Part.from_bytes(data=document_path.read_bytes(), mime_type="application/pdf"), user_prompt]
        schema = response_model.model_json_schema()
        def clean(value):
            if isinstance(value, dict):
                value.pop("additionalProperties", None)
                for child in value.values(): clean(child)
            elif isinstance(value, list):
                for child in value: clean(child)
        clean(schema)
        config = types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=schema, system_instruction=system_instruction)
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(model=self.model_name, contents=contents, config=config)
                text = getattr(response, "text", None)
                if not text: raise ExtractionProviderError("EMPTY_GEMINI_RESPONSE", "Gemini returned no structured extraction.", retryable=True)
                return response_model.model_validate_json(text)
            except ExtractionProviderError as exc:
                last_error = exc
            except Exception as exc:
                last_error = exc
                message = str(exc).lower()
                if any(term in message for term in ("api key", "unauthorized", "permission", "authentication")):
                    raise ExtractionProviderError("GEMINI_AUTH_ERROR", "Gemini rejected the configured API key or permissions.") from exc
                if "quota" in message or "resource exhausted" in message:
                    raise ExtractionProviderError("GEMINI_QUOTA_EXHAUSTED", "Gemini quota was exhausted.") from exc
                if not any(term in message for term in ("timeout", "tempor", "unavailable", "429", "503", "connection")):
                    raise ExtractionProviderError("GEMINI_REQUEST_FAILED", "Gemini extraction failed.") from exc
            if attempt < self.max_retries: time.sleep(2 ** attempt)
        raise ExtractionProviderError("GEMINI_RETRY_EXHAUSTED", "Gemini extraction failed after bounded retries.", retryable=True) from last_error

    def check_model_available(self) -> bool:
        try:
            self.client.models.get(model=self.model_name)
            return True
        except Exception as exc:
            message = str(exc).lower()
            if any(term in message for term in ("api key", "unauthorized", "permission", "authentication")):
                raise ExtractionProviderError("GEMINI_AUTH_ERROR", "Gemini rejected the configured API key or permissions.") from exc
            if "quota" in message or "resource exhausted" in message:
                raise ExtractionProviderError("GEMINI_QUOTA_EXHAUSTED", "Gemini quota was exhausted.") from exc
            raise ExtractionProviderError("GEMINI_MODEL_UNAVAILABLE", "The configured Gemini model is unavailable to this API project.") from exc

