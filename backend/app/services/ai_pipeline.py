"""Three-stage pre-assessment pipeline.

1. Guardrail: is this actually an intraoral photo?
2. Extraction: structured visual findings, validated against a strict schema.
3. Costing: deterministic lookup in the tariff book (see cost_estimator).
"""

import base64
import colorsys
import hashlib
import io
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import cached_property
from typing import TypeVar

import httpx
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.models.enums import ComplexityLevel, Region, TreatmentCategory
from app.schemas.assessment import (
    CostEstimate,
    ImageValidation,
    Observation,
    VisualExtraction,
)
from app.services.cost_estimator import estimate_costs

MIN_VALIDATION_CONFIDENCE = 0.6
MIN_OBSERVATION_CONFIDENCE = 0.35

STANDARD_LIMITATIONS = [
    "Fotoğraf yalnızca görünen yüzeyleri gösterir; diş arası çürükler ve dolgu altları görülemez.",
    "Röntgen olmadan kök, sinir ve çene kemiği durumu değerlendirilemez.",
]


class PipelineError(Exception):
    code = "pipeline_error"
    user_message = "Değerlendirme şu anda yapılamıyor. Lütfen daha sonra tekrar deneyin."


class InvalidImage(PipelineError):
    code = "invalid_image"
    user_message = "Dosya okunamadı. Lütfen JPEG veya PNG biçiminde bir fotoğraf yükleyin."


class NotDentalImage(PipelineError):
    code = "not_dental_image"
    user_message = (
        "Bu fotoğrafta ağız içi görünmüyor. Lütfen dişleriniz net görünecek şekilde "
        "yeniden çekin."
    )


class ProviderFailure(PipelineError):
    code = "ai_unavailable"


@dataclass(frozen=True)
class ImagePayload:
    data: bytes
    mime_type: str

    @cached_property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    @cached_property
    def base64(self) -> str:
        return base64.b64encode(self.data).decode()


@dataclass(frozen=True)
class Assessment:
    extraction: VisualExtraction
    estimate: CostEstimate
    provider: str


class VisionProvider(ABC):
    name: str

    @abstractmethod
    async def validate_image(self, image: ImagePayload) -> ImageValidation: ...

    @abstractmethod
    async def extract(
        self, image: ImagePayload, complaint: str, demo_case: str | None
    ) -> VisualExtraction: ...


def _obs(code: str, label: str, description: str, confidence: float, *regions: Region):
    return Observation(
        code=code,
        label=label,
        description=description,
        confidence=confidence,
        regions=list(regions),
    )


MOCK_CASES: dict[str, VisualExtraction] = {
    "crowding_discoloration": VisualExtraction(
        observations=[
            _obs(
                "anterior_crowding",
                "Ön dişlerde çapraşıklık",
                "Alt ön dişlerde üst üste binme ve hafif rotasyon görülüyor.",
                0.86,
                Region.lower_anterior,
                Region.upper_anterior,
            ),
            _obs(
                "enamel_discoloration",
                "Mine renklenmesi",
                "Ön dişlerde sarı-kahverengi tonlarda yüzeysel renklenme mevcut.",
                0.78,
                Region.upper_anterior,
            ),
            _obs(
                "calculus_buildup",
                "Diş taşı birikimi",
                "Alt ön dişlerin diş eti kenarında diş taşı ile uyumlu birikim var.",
                0.64,
                Region.lower_anterior,
                Region.gingiva,
            ),
        ],
        affected_regions=[Region.lower_anterior, Region.upper_anterior, Region.gingiva],
        suggested_categories=[
            TreatmentCategory.orthodontics,
            TreatmentCategory.whitening,
            TreatmentCategory.hygiene,
        ],
        complexity_level=ComplexityLevel.moderate,
        confidence_score=0.79,
        limitations=["Arka dişler ve kapanış ilişkisi bu açıdan görülemiyor."],
    ),
    "chipped_anterior": VisualExtraction(
        observations=[
            _obs(
                "anterior_chipping",
                "Ön dişte kırık",
                "Üst orta kesici dişin kesici kenarında küçük bir kırık görülüyor.",
                0.91,
                Region.upper_anterior,
            ),
            _obs(
                "incisal_wear",
                "Kesici kenar aşınması",
                "Üst ön dişlerin kenarlarında düzleşme ve hafif aşınma var.",
                0.58,
                Region.upper_anterior,
            ),
        ],
        affected_regions=[Region.upper_anterior],
        suggested_categories=[TreatmentCategory.restorative, TreatmentCategory.veneers],
        complexity_level=ComplexityLevel.low,
        confidence_score=0.84,
        limitations=["Kırığın sinire yakınlığı fotoğraftan anlaşılamaz."],
    ),
    "recession_missing": VisualExtraction(
        observations=[
            _obs(
                "gingival_recession",
                "Diş eti çekilmesi",
                "Alt ön ve sol arka bölgede kök yüzeyleri açığa çıkmış görünüyor.",
                0.82,
                Region.gingiva,
                Region.lower_anterior,
            ),
            _obs(
                "missing_tooth",
                "Eksik diş",
                "Alt arka bölgede bir diş boşluğu mevcut.",
                0.88,
                Region.lower_posterior,
            ),
            _obs(
                "calculus_buildup",
                "Yoğun diş taşı",
                "Diş eti kenarı boyunca yaygın diş taşı ve plak birikimi var.",
                0.74,
                Region.gingiva,
            ),
            _obs(
                "gingival_inflammation",
                "Diş eti iltihabı bulguları",
                "Diş etlerinde kızarıklık ve şişlik ile uyumlu görünüm.",
                0.61,
                Region.gingiva,
            ),
        ],
        affected_regions=[Region.gingiva, Region.lower_anterior, Region.lower_posterior],
        suggested_categories=[
            TreatmentCategory.periodontal,
            TreatmentCategory.implant,
            TreatmentCategory.hygiene,
        ],
        complexity_level=ComplexityLevel.complex,
        confidence_score=0.76,
        limitations=["İmplant uygunluğu için kemik hacminin tomografiyle ölçülmesi gerekir."],
    ),
}


class MockVisionProvider(VisionProvider):
    """Deterministic stand-in so the whole flow runs without API keys.

    The guardrail is a colour heuristic (intraoral photos are dominated by gingiva reds
    and enamel whites) and extraction picks one of the bundled cases, keyed by the demo
    case id or, failing that, by the image hash.
    """

    name = "mock"

    async def validate_image(self, image: ImagePayload) -> ImageValidation:
        with Image.open(io.BytesIO(image.data)) as source:
            thumbnail = source.convert("RGB").resize((64, 64))
        pixels = list(thumbnail.getdata())

        soft_tissue = enamel = 0
        for r, g, b in pixels:
            hue, saturation, value = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if (hue <= 0.07 or hue >= 0.89) and saturation >= 0.18 and value >= 0.2:
                soft_tissue += 1
            elif saturation < 0.28 and value > 0.6:
                enamel += 1

        tissue_ratio = soft_tissue / len(pixels)
        enamel_ratio = enamel / len(pixels)
        is_dental = tissue_ratio >= 0.2 and enamel_ratio >= 0.05
        return ImageValidation(
            is_dental=is_dental,
            confidence=0.9,
            reason=f"soft_tissue={tissue_ratio:.2f} enamel={enamel_ratio:.2f}",
        )

    async def extract(
        self, image: ImagePayload, complaint: str, demo_case: str | None
    ) -> VisualExtraction:
        if demo_case in MOCK_CASES:
            return MOCK_CASES[demo_case].model_copy(deep=True)
        keys = sorted(MOCK_CASES)
        return MOCK_CASES[keys[int(image.sha256[:8], 16) % len(keys)]].model_copy(deep=True)


VALIDATION_PROMPT = (
    "You screen uploads for a dental pre-assessment app. Decide whether the image is a "
    "photograph of a human mouth in which teeth or gums are clearly visible. X-rays, faces "
    "with closed lips, drawings, screenshots and unrelated objects are not valid. "
    "Reply with JSON only: "
    '{"is_dental": boolean, "confidence": number 0-1, "reason": short string}.'
)

EXTRACTION_PROMPT = """You assist dentists by describing what is VISIBLE in an intraoral photo.
You do not diagnose, you never mention prices and you never name a specific tooth number.

Reply with JSON only, matching this schema exactly:
{schema}

Rules:
- `code` is a short english snake_case identifier (e.g. anterior_crowding).
- `label`, `description` and `limitations` are written in Turkish, in plain patient language.
- `confidence` reflects how clearly the finding is visible, not how severe it is.
- Report only what the photo shows. If nothing notable is visible return an empty
  `observations` list and `suggested_categories` ["hygiene"].
- `limitations` lists what this photo cannot show for this case.
"""


SchemaT = TypeVar("SchemaT", bound=BaseModel)


class JsonVisionProvider(VisionProvider):
    """Shared flow for hosted models: JSON-mode completion, schema validation, one repair retry."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._client = client

    @abstractmethod
    async def _complete(
        self, client: httpx.AsyncClient, system: str, user: str, image: ImagePayload
    ) -> str:
        """Return the raw JSON text produced by the model."""

    async def _structured(
        self, schema: type[SchemaT], system: str, user: str, image: ImagePayload
    ) -> SchemaT:
        client = self._client or httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds)
        try:
            prompt = user
            last_error: Exception | None = None
            for _ in range(2):
                try:
                    raw = await self._complete(client, system, prompt, image)
                    return schema.model_validate_json(raw)
                except (ValidationError, json.JSONDecodeError) as exc:
                    last_error = exc
                    prompt = (
                        f"{user}\n\nYour previous reply was rejected by the schema validator:\n"
                        f"{exc}\nReturn corrected JSON only."
                    )
                except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
                    raise ProviderFailure(f"{self.name}: {exc}") from exc
            raise ProviderFailure(f"{self.name}: invalid structured output: {last_error}")
        finally:
            if self._client is None:
                await client.aclose()

    async def validate_image(self, image: ImagePayload) -> ImageValidation:
        return await self._structured(
            ImageValidation, VALIDATION_PROMPT, "Is this a usable intraoral photo?", image
        )

    async def extract(
        self, image: ImagePayload, complaint: str, demo_case: str | None
    ) -> VisualExtraction:
        system = EXTRACTION_PROMPT.format(
            schema=json.dumps(VisualExtraction.model_json_schema(), ensure_ascii=False)
        )
        user = f"Patient's own words (may be empty): {complaint[:500]!r}"
        return await self._structured(VisualExtraction, system, user, image)


class OpenAIVisionProvider(JsonVisionProvider):
    name = "openai"

    async def _complete(self, client, system, user, image) -> str:
        payload = {
            "model": self.settings.openai_vision_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{image.mime_type};base64,{image.base64}"
                            },
                        },
                    ],
                },
            ],
        }
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


class GeminiVisionProvider(JsonVisionProvider):
    name = "gemini"

    async def _complete(self, client, system, user, image) -> str:
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": user},
                        {"inlineData": {"mimeType": image.mime_type, "data": image.base64}},
                    ],
                }
            ],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_vision_model}:generateContent"
        )
        response = await client.post(
            url, json=payload, headers={"x-goog-api-key": self.settings.gemini_api_key}
        )
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]


def get_vision_provider(settings: Settings | None = None) -> VisionProvider:
    settings = settings or get_settings()
    if settings.mock_ai:
        return MockVisionProvider()
    if settings.vision_provider == "gemini":
        if not settings.gemini_api_key:
            raise RuntimeError("VISION_PROVIDER=gemini requires GEMINI_API_KEY")
        return GeminiVisionProvider(settings)
    if not settings.openai_api_key:
        raise RuntimeError("VISION_PROVIDER=openai requires OPENAI_API_KEY (or set MOCK_AI=true)")
    return OpenAIVisionProvider(settings)


def load_image(data: bytes, content_type: str | None) -> ImagePayload:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
            image_format = (image.format or "").upper()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise InvalidImage(str(exc)) from exc
    if image_format not in {"JPEG", "PNG"}:
        raise InvalidImage(f"unsupported format {image_format}")
    return ImagePayload(data=data, mime_type=f"image/{image_format.lower()}")


def apply_output_guardrails(extraction: VisualExtraction) -> VisualExtraction:
    """Normalise model output so downstream stages never see inconsistent findings."""
    observations = [
        o for o in extraction.observations if o.confidence >= MIN_OBSERVATION_CONFIDENCE
    ]
    regions = list(dict.fromkeys(r for o in observations for r in o.regions))
    categories = list(dict.fromkeys(extraction.suggested_categories))
    if not observations:
        categories = [TreatmentCategory.hygiene]
    limitations = list(dict.fromkeys([*extraction.limitations, *STANDARD_LIMITATIONS]))[:8]
    return extraction.model_copy(
        update={
            "observations": observations,
            "affected_regions": regions,
            "suggested_categories": categories,
            "complexity_level": (
                extraction.complexity_level if observations else ComplexityLevel.low
            ),
            "limitations": limitations,
        }
    )


class AssessmentPipeline:
    def __init__(self, provider: VisionProvider) -> None:
        self.provider = provider

    async def run(
        self, image: ImagePayload, complaint: str = "", demo_case: str | None = None
    ) -> Assessment:
        validation = await self.provider.validate_image(image)
        if not validation.is_dental or validation.confidence < MIN_VALIDATION_CONFIDENCE:
            raise NotDentalImage(validation.reason)

        extraction = apply_output_guardrails(
            await self.provider.extract(image, complaint, demo_case)
        )
        estimate = estimate_costs(extraction.suggested_categories, extraction.complexity_level)
        return Assessment(extraction=extraction, estimate=estimate, provider=self.provider.name)


def get_pipeline() -> AssessmentPipeline:
    return AssessmentPipeline(get_vision_provider())
