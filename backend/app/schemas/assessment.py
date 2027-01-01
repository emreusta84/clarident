import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ComplexityLevel, Region, TreatmentCategory
from app.schemas.common import UtcDateTime

DISCLAIMER = (
    "Bu rapor yapay zekâ destekli bir ön değerlendirmedir; teşhis veya tedavi planı değildir. "
    "Kesin değerlendirme için diş hekimi muayenesi ve gerekirse röntgen gerekir."
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ImageValidation(StrictModel):
    is_dental: bool
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(max_length=300)


class Observation(StrictModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    label: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=2, max_length=400)
    confidence: float = Field(ge=0, le=1)
    regions: list[Region] = Field(min_length=1)


class VisualExtraction(StrictModel):
    observations: list[Observation] = Field(max_length=12)
    affected_regions: list[Region]
    suggested_categories: list[TreatmentCategory]
    complexity_level: ComplexityLevel
    confidence_score: float = Field(ge=0, le=1)
    limitations: list[str] = Field(max_length=8)


class CostItem(BaseModel):
    procedure_code: str
    name: str
    category: TreatmentCategory
    unit: str
    quantity: int
    min_total: int
    max_total: int
    visits_min: int
    visits_max: int


class CostEstimate(BaseModel):
    currency: str
    tariff_version: str
    items: list[CostItem]
    total_min: int
    total_max: int
    visits_min: int
    visits_max: int
    duration_weeks_min: int
    duration_weeks_max: int


class ReportOut(BaseModel):
    id: uuid.UUID
    created_at: UtcDateTime
    complaint: str
    provider: str
    observations: list[Observation]
    affected_regions: list[Region]
    suggested_categories: list[TreatmentCategory]
    complexity_level: ComplexityLevel
    confidence_score: float
    limitations: list[str]
    estimate: CostEstimate
    disclaimer: str = DISCLAIMER
