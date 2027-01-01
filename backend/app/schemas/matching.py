import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    BudgetTier,
    ComplexityLevel,
    ConsultationStatus,
    TreatmentCategory,
)
from app.schemas.assessment import CostEstimate
from app.schemas.clinic import ClinicOut
from app.schemas.common import UtcDateTime


class ScoreBreakdown(BaseModel):
    semantic: float
    specialty: float
    expertise: float
    fit: float


class MatchOut(BaseModel):
    clinic: ClinicOut
    match_percent: int
    distance_km: float | None
    reasons: list[str]
    summary: str
    breakdown: ScoreBreakdown


class ConsultationCreate(BaseModel):
    report_id: uuid.UUID
    clinic_id: uuid.UUID
    message: str = Field(default="", max_length=1000)


class ConsultationStatusUpdate(BaseModel):
    status: ConsultationStatus


class ClinicBrief(BaseModel):
    id: uuid.UUID
    clinic_name: str
    dentist_name: str
    city: str
    district: str


class PatientBrief(BaseModel):
    full_name: str
    age: int | None
    city: str | None
    budget_tier: BudgetTier
    anxiety_level: int
    allergies: list[str]


class ReportSummary(BaseModel):
    id: uuid.UUID
    complaint: str
    findings: list[str]
    suggested_categories: list[TreatmentCategory]
    complexity_level: ComplexityLevel
    confidence_score: float
    estimate: CostEstimate


class ConsultationOut(BaseModel):
    id: uuid.UUID
    status: ConsultationStatus
    created_at: UtcDateTime
    message: str
    match_percent: int
    budget_alignment: str
    clinic: ClinicBrief
    patient: PatientBrief
    report: ReportSummary
