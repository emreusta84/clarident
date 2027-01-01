import json

import httpx
import pytest

from app.core.config import Settings
from app.models.enums import ComplexityLevel, Region, TreatmentCategory
from app.schemas.assessment import Observation, VisualExtraction
from app.services.ai_pipeline import (
    MOCK_CASES,
    AssessmentPipeline,
    GeminiVisionProvider,
    MockVisionProvider,
    NotDentalImage,
    OpenAIVisionProvider,
    ProviderFailure,
    apply_output_guardrails,
    get_vision_provider,
    load_image,
)

from .images import intraoral_photo, landscape_photo

VALID_EXTRACTION = {
    "observations": [
        {
            "code": "anterior_crowding",
            "label": "Çapraşıklık",
            "description": "Alt ön dişlerde üst üste binme.",
            "confidence": 0.8,
            "regions": ["lower_anterior"],
        }
    ],
    "affected_regions": ["lower_anterior"],
    "suggested_categories": ["orthodontics"],
    "complexity_level": "moderate",
    "confidence_score": 0.8,
    "limitations": [],
}


def _openai_reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def _openai_provider(handler) -> OpenAIVisionProvider:
    settings = Settings(mock_ai=False, openai_api_key="test-key")
    return OpenAIVisionProvider(settings, httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_mock_pipeline_runs_all_three_stages():
    pipeline = AssessmentPipeline(MockVisionProvider())
    image = load_image(intraoral_photo(), "image/jpeg")

    assessment = await pipeline.run(image, demo_case="chipped_anterior")

    assert assessment.provider == "mock"
    assert [o.code for o in assessment.extraction.observations] == [
        "anterior_chipping",
        "incisal_wear",
    ]
    assert assessment.extraction.suggested_categories == [
        TreatmentCategory.restorative,
        TreatmentCategory.veneers,
    ]
    assert {i.procedure_code for i in assessment.estimate.items} == {
        "composite_bonding",
        "emax_veneer",
    }


async def test_mock_extraction_is_stable_per_image():
    pipeline = AssessmentPipeline(MockVisionProvider())
    image = load_image(intraoral_photo(variant=3), "image/jpeg")
    first = await pipeline.run(image)
    second = await pipeline.run(image)
    assert first.extraction == second.extraction


async def test_guardrail_rejects_unrelated_image():
    pipeline = AssessmentPipeline(MockVisionProvider())
    with pytest.raises(NotDentalImage):
        await pipeline.run(load_image(landscape_photo(), "image/jpeg"))


async def test_low_confidence_validation_is_rejected():
    class Unsure(MockVisionProvider):
        async def validate_image(self, image):
            result = await super().validate_image(image)
            return result.model_copy(update={"confidence": 0.3})

    with pytest.raises(NotDentalImage):
        await AssessmentPipeline(Unsure()).run(load_image(intraoral_photo(), "image/jpeg"))


def test_output_guardrails_drop_weak_findings_and_recompute_regions():
    extraction = VisualExtraction(
        observations=[
            Observation(
                code="anterior_chipping",
                label="Kırık",
                description="Ön dişte kırık.",
                confidence=0.9,
                regions=[Region.upper_anterior],
            ),
            Observation(
                code="possible_stain",
                label="Leke",
                description="Belirsiz leke.",
                confidence=0.2,
                regions=[Region.lower_posterior],
            ),
        ],
        affected_regions=[Region.gingiva],
        suggested_categories=[TreatmentCategory.restorative, TreatmentCategory.restorative],
        complexity_level=ComplexityLevel.low,
        confidence_score=0.8,
        limitations=[],
    )
    cleaned = apply_output_guardrails(extraction)

    assert [o.code for o in cleaned.observations] == ["anterior_chipping"]
    assert cleaned.affected_regions == [Region.upper_anterior]
    assert cleaned.suggested_categories == [TreatmentCategory.restorative]
    assert len(cleaned.limitations) == 2


def test_output_guardrails_fall_back_to_hygiene_when_nothing_is_visible():
    extraction = MOCK_CASES["chipped_anterior"].model_copy(
        update={"observations": [], "complexity_level": ComplexityLevel.complex}
    )
    cleaned = apply_output_guardrails(extraction)
    assert cleaned.suggested_categories == [TreatmentCategory.hygiene]
    assert cleaned.complexity_level == ComplexityLevel.low


async def test_openai_provider_sends_image_and_parses_structured_output():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        assert request.headers["authorization"] == "Bearer test-key"
        return _openai_reply(json.dumps(VALID_EXTRACTION))

    image = load_image(intraoral_photo(), "image/jpeg")
    extraction = await _openai_provider(handler).extract(image, "dişlerim çapraşık", None)

    assert extraction.observations[0].code == "anterior_crowding"
    content = requests[0]["messages"][1]["content"]
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert requests[0]["response_format"] == {"type": "json_object"}


async def test_provider_retries_once_with_validation_feedback():
    replies = iter(
        [
            json.dumps({**VALID_EXTRACTION, "estimated_price": 5000}),
            json.dumps(VALID_EXTRACTION),
        ]
    )
    prompts = []

    def handler(request: httpx.Request) -> httpx.Response:
        prompts.append(json.loads(request.content)["messages"][1]["content"][0]["text"])
        return _openai_reply(next(replies))

    image = load_image(intraoral_photo(), "image/jpeg")
    extraction = await _openai_provider(handler).extract(image, "", None)

    assert extraction.complexity_level == ComplexityLevel.moderate
    assert len(prompts) == 2
    assert "rejected by the schema validator" in prompts[1]


async def test_provider_gives_up_after_second_invalid_reply():
    provider = _openai_provider(lambda request: _openai_reply("not json"))
    with pytest.raises(ProviderFailure):
        await provider.extract(load_image(intraoral_photo(), "image/jpeg"), "", None)


async def test_provider_http_error_becomes_provider_failure():
    provider = _openai_provider(lambda request: httpx.Response(500, json={"error": "boom"}))
    with pytest.raises(ProviderFailure):
        await provider.validate_image(load_image(intraoral_photo(), "image/jpeg"))


async def test_gemini_provider_parses_candidates():
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.headers["x-goog-api-key"] == "gem-key"
        assert body["contents"][0]["parts"][1]["inlineData"]["mimeType"] == "image/jpeg"
        reply = {"is_dental": True, "confidence": 0.95, "reason": "teeth visible"}
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(reply)}]}}]}
        )

    settings = Settings(mock_ai=False, vision_provider="gemini", gemini_api_key="gem-key")
    provider = GeminiVisionProvider(
        settings, httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )
    validation = await provider.validate_image(load_image(intraoral_photo(), "image/jpeg"))
    assert validation.is_dental


def test_provider_selection():
    assert isinstance(get_vision_provider(Settings(mock_ai=True)), MockVisionProvider)
    openai = Settings(mock_ai=False, vision_provider="openai", openai_api_key="k")
    assert isinstance(get_vision_provider(openai), OpenAIVisionProvider)
    with pytest.raises(RuntimeError):
        get_vision_provider(Settings(mock_ai=False, vision_provider="gemini", gemini_api_key=""))
