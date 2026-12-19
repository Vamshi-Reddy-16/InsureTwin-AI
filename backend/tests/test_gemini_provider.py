import pytest

from app.schemas.extraction import PolicyExtraction
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.provider import ExtractionProviderError


class FakeResponse:
    text = '{"provider":{"value":"Mock Gemini","status":"extracted","requires_human_review":false},"policy_name":{"value":"Mock Policy","status":"extracted","requires_human_review":false},"sum_insured_paise":{"value":50000000,"status":"extracted","requires_human_review":false},"rules":[]}'


class FakeModels:
    last_kwargs = None

    def generate_content(self, **kwargs):
        self.last_kwargs = kwargs
        return FakeResponse()


class FakeClient:
    models = FakeModels()


def test_gemini_provider_parses_structured_response(tmp_path):
    path = tmp_path / "policy.pdf"
    path.write_bytes(b"%PDF-test")
    provider = GeminiProvider(api_key="test-key", max_retries=0)
    provider.client = FakeClient()
    result = provider.extract(path, [""])
    assert isinstance(result, PolicyExtraction)
    assert result.policy_name.value == "Mock Policy"
    assert provider.client.models.last_kwargs["config"].response_schema is PolicyExtraction


def test_gemini_provider_translates_model_not_found():
    class NotFoundError(Exception):
        code = 404
        status = "NOT_FOUND"

        def __str__(self):
            return "models/gemini-2.5-flash is no longer available to new users"

    translated = GeminiProvider._translate_provider_error(NotFoundError())
    assert translated is not None
    assert translated.code == "GEMINI_MODEL_UNAVAILABLE"
    assert translated.status_code == 404
    assert translated.retryable is False


def test_gemini_provider_translates_transient_provider_failure():
    class UnavailableError(Exception):
        code = 503
        status = "UNAVAILABLE"

    translated = GeminiProvider._translate_provider_error(UnavailableError())
    assert translated is not None
    assert translated.code == "GEMINI_PROVIDER_UNAVAILABLE"
    assert translated.status_code == 503
    assert translated.retryable is True


def test_gemini_provider_requires_backend_key(monkeypatch):
    monkeypatch.setattr("app.services.ai.gemini_provider.settings.gemini_api_key", None)
    with pytest.raises(ExtractionProviderError) as exc:
        GeminiProvider()
    assert exc.value.code == "GEMINI_NOT_CONFIGURED"

