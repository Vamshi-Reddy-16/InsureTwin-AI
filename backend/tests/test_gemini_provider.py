import pytest

from app.schemas.extraction import PolicyExtraction
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.provider import ExtractionProviderError


class FakeResponse:
    text = '{"provider":{"value":"Mock Gemini","status":"extracted","requires_human_review":false},"policy_name":{"value":"Mock Policy","status":"extracted","requires_human_review":false},"sum_insured_paise":{"value":50000000,"status":"extracted","requires_human_review":false},"rules":[]}'


class FakeModels:
    def generate_content(self, **kwargs):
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


def test_gemini_provider_requires_backend_key(monkeypatch):
    monkeypatch.setattr("app.services.ai.gemini_provider.settings.gemini_api_key", None)
    with pytest.raises(ExtractionProviderError) as exc:
        GeminiProvider()
    assert exc.value.code == "GEMINI_NOT_CONFIGURED"

