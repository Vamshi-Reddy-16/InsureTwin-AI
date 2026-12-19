from __future__ import annotations

import time
from pathlib import Path

from pydantic import ValidationError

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

    @staticmethod
    def _translate_provider_error(exc: Exception) -> ExtractionProviderError | None:
        code = getattr(exc, "code", None)
        status = str(getattr(exc, "status", "") or "").upper()
        text = str(exc).lower()
        if code in {401, 403} or any(term in text for term in ("api key", "unauthorized", "permission", "authentication")):
            return ExtractionProviderError("GEMINI_AUTH_ERROR", "Gemini rejected the configured API key or permissions.", status_code=code)
        if code == 404 or "not_found" in status or "no longer available" in text:
            return ExtractionProviderError("GEMINI_MODEL_UNAVAILABLE", "The configured Gemini model is unavailable to this API project.", status_code=code)
        if code == 429 or "quota" in text or "resource exhausted" in text:
            return ExtractionProviderError("GEMINI_QUOTA_EXHAUSTED", "Gemini quota was exhausted.", status_code=code)
        if code in {400, 422} or "invalid argument" in text or ("schema" in text and "invalid" in text):
            return ExtractionProviderError("GEMINI_SCHEMA_ERROR", "Gemini rejected the structured extraction schema or request.", status_code=code)
        if code in {408, 500, 502, 503, 504} or status in {"DEADLINE_EXCEEDED", "UNAVAILABLE", "INTERNAL"} or any(term in text for term in ("timeout", "tempor", "connection")):
            return ExtractionProviderError("GEMINI_PROVIDER_UNAVAILABLE", "Gemini was temporarily unavailable or the request timed out.", retryable=True, status_code=code)
        return None

    def extract(self, document_path: Path, page_text: list[str]) -> PolicyExtraction:
        from google.genai import types
        pdf_bytes = document_path.read_bytes()
        contents = [types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"), USER_PROMPT]
        # google-genai handles Pydantic classes directly. Passing the raw
        # Pydantic JSON schema leaves untyped Any fields and can trigger slow
        # or rejected constrained-decoding requests on Gemini.
        config = types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=PolicyExtraction, system_instruction=SYSTEM_PROMPT)
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(model=self.model_name, contents=contents, config=config)
                text = getattr(response, "text", None)
                if not text:
                    raise ExtractionProviderError("EMPTY_GEMINI_RESPONSE", "Gemini returned no structured extraction.", retryable=True)
                try:
                    return PolicyExtraction.model_validate_json(text)
                except ValidationError as exc:
                    raise ExtractionProviderError("GEMINI_INVALID_STRUCTURED_RESPONSE", "Gemini returned JSON that did not match the policy extraction schema.") from exc
            except ExtractionProviderError as exc:
                last_error = exc
            except Exception as exc:
                last_error = exc
                translated = self._translate_provider_error(exc)
                if translated is None:
                    raise ExtractionProviderError("GEMINI_REQUEST_FAILED", "Gemini extraction failed.") from exc
                if not translated.retryable:
                    raise translated from exc
                last_error = translated
            if attempt < self.max_retries:
                time.sleep(2 ** attempt)
        if isinstance(last_error, ExtractionProviderError):
            raise ExtractionProviderError(
                last_error.code,
                f"{last_error} Extraction stopped after bounded retries.",
                retryable=True,
                status_code=last_error.status_code,
            ) from last_error
        raise ExtractionProviderError("GEMINI_RETRY_EXHAUSTED", "Gemini extraction failed after bounded retries.", retryable=True) from last_error

    def extract_structured(self, document_path: Path, system_instruction: str, user_prompt: str, response_model):
        """Run a consent-gated multimodal extraction and return only validated structured output."""
        from google.genai import types
        contents = [types.Part.from_bytes(data=document_path.read_bytes(), mime_type="application/pdf"), user_prompt]
        config = types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=response_model, system_instruction=system_instruction)
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(model=self.model_name, contents=contents, config=config)
                text = getattr(response, "text", None)
                if not text: raise ExtractionProviderError("EMPTY_GEMINI_RESPONSE", "Gemini returned no structured extraction.", retryable=True)
                try:
                    return response_model.model_validate_json(text)
                except ValidationError as exc:
                    raise ExtractionProviderError("GEMINI_INVALID_STRUCTURED_RESPONSE", "Gemini returned JSON that did not match the requested schema.") from exc
            except ExtractionProviderError as exc:
                last_error = exc
            except Exception as exc:
                last_error = exc
                translated = self._translate_provider_error(exc)
                if translated is None:
                    raise ExtractionProviderError("GEMINI_REQUEST_FAILED", "Gemini extraction failed.") from exc
                if not translated.retryable:
                    raise translated from exc
                last_error = translated
            if attempt < self.max_retries: time.sleep(2 ** attempt)
        if isinstance(last_error, ExtractionProviderError):
            raise ExtractionProviderError(
                last_error.code,
                f"{last_error} Extraction stopped after bounded retries.",
                retryable=True,
                status_code=last_error.status_code,
            ) from last_error
        raise ExtractionProviderError("GEMINI_RETRY_EXHAUSTED", "Gemini extraction failed after bounded retries.", retryable=True) from last_error

    def check_model_available(self) -> bool:
        try:
            model = self.client.models.get(model=self.model_name)
            if getattr(model, "supported_actions", None) and "generateContent" not in model.supported_actions:
                raise ExtractionProviderError("GEMINI_MODEL_UNAVAILABLE", "The configured Gemini model does not support content generation.")
            # models.get can succeed for models that are listed but no longer
            # usable by the API project. A tiny generation probe verifies the
            # actual operation used by extraction.
            from google.genai import types
            response = self.client.models.generate_content(model=self.model_name, contents="Reply with exactly OK.", config=types.GenerateContentConfig(temperature=0, max_output_tokens=16))
            if not getattr(response, "text", None):
                raise ExtractionProviderError("GEMINI_MODEL_UNAVAILABLE", "The configured Gemini model returned no probe response.")
            return True
        except ExtractionProviderError:
            raise
        except Exception as exc:
            translated = self._translate_provider_error(exc)
            if translated:
                raise translated from exc
            raise ExtractionProviderError("GEMINI_MODEL_UNAVAILABLE", "The configured Gemini model is unavailable to this API project.") from exc

