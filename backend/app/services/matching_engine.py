"""Hybrid specialist matching.

pgvector retrieves candidates by cosine similarity between the report and each clinic's
profile text; the candidates are then re-ranked with structured signals that an embedding
cannot be trusted to capture (does the clinic actually offer the procedure, can the patient
afford it, how far away is it).
"""

import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Clinic, PatientProfile, Report
from app.models.enums import BudgetTier, ComplexityLevel, Specialty, TreatmentCategory
from app.services.clinic_text import EQUIPMENT_LABELS, SPECIALTY_LABELS
from app.services.geo import city_coordinates, haversine_km
from app.services.tariffs import get_tariffs

WEIGHTS = {"semantic": 0.45, "specialty": 0.30, "expertise": 0.15, "fit": 0.10}
CANDIDATE_POOL = 100

CATEGORY_SPECIALTIES: dict[TreatmentCategory, tuple[Specialty, ...]] = {
    TreatmentCategory.hygiene: (Specialty.general, Specialty.periodontology),
    TreatmentCategory.whitening: (Specialty.cosmetic, Specialty.general),
    TreatmentCategory.restorative: (Specialty.cosmetic, Specialty.general),
    TreatmentCategory.veneers: (Specialty.cosmetic, Specialty.prosthodontics),
    TreatmentCategory.crowns: (Specialty.prosthodontics, Specialty.cosmetic),
    TreatmentCategory.orthodontics: (Specialty.orthodontics,),
    TreatmentCategory.periodontal: (Specialty.periodontology,),
    TreatmentCategory.endodontic: (Specialty.endodontics,),
    TreatmentCategory.implant: (Specialty.implantology, Specialty.oral_surgery),
    TreatmentCategory.extraction: (Specialty.oral_surgery, Specialty.general),
}

CATEGORY_EQUIPMENT: dict[TreatmentCategory, tuple[str, ...]] = {
    TreatmentCategory.veneers: ("digital_smile_design", "intraoral_scanner", "cad_cam"),
    TreatmentCategory.crowns: ("cad_cam", "intraoral_scanner"),
    TreatmentCategory.orthodontics: ("intraoral_scanner", "cbct_3d"),
    TreatmentCategory.periodontal: ("dental_laser",),
    TreatmentCategory.endodontic: ("microscope", "cbct_3d"),
    TreatmentCategory.implant: ("cbct_3d", "sedation"),
    TreatmentCategory.extraction: ("cbct_3d", "sedation"),
}

EXPERIENCE_TARGET_YEARS = {
    ComplexityLevel.low: 5,
    ComplexityLevel.moderate: 10,
    ComplexityLevel.complex: 15,
}
_TIER_ORDER = [BudgetTier.economy, BudgetTier.standard, BudgetTier.premium]
PROXIMITY_DECAY_KM = 150.0
SUB_SPECIALTY_CREDIT = 0.7


@dataclass(frozen=True)
class PatientContext:
    budget_tier: BudgetTier
    city: str | None
    anxiety_level: int = 2

    @classmethod
    def from_profile(cls, profile: PatientProfile | None) -> "PatientContext":
        if profile is None:
            return cls(BudgetTier.standard, None)
        return cls(profile.budget_tier, profile.city, profile.anxiety_level)


@dataclass(frozen=True)
class CaseNeeds:
    categories: tuple[TreatmentCategory, ...]
    procedure_codes: tuple[str, ...]
    complexity: ComplexityLevel

    @classmethod
    def from_report(cls, report: Report) -> "CaseNeeds":
        return cls(
            categories=tuple(
                TreatmentCategory(c) for c in report.extraction["suggested_categories"]
            ),
            procedure_codes=tuple(i["procedure_code"] for i in report.estimate["items"]),
            complexity=ComplexityLevel(report.complexity_level),
        )


@dataclass(frozen=True)
class Match:
    clinic: Clinic
    score: float
    breakdown: dict[str, float]
    distance_km: float | None
    reasons: list[str]

    @property
    def match_percent(self) -> int:
        return round(self.score * 100)

    @property
    def summary(self) -> str:
        return f"%{self.match_percent} eşleşme — " + ", ".join(self.reasons[:3])


def budget_alignment(patient_tier: BudgetTier, clinic_tier: BudgetTier) -> str:
    gap = abs(_TIER_ORDER.index(patient_tier) - _TIER_ORDER.index(clinic_tier))
    return ("aligned", "near", "mismatch")[gap]


def _specialty_score(clinic: Clinic, needs: CaseNeeds) -> tuple[float, list[str]]:
    offered = {p["code"] for p in clinic.procedures}
    covered = [code for code in needs.procedure_codes if code in offered]
    procedure_coverage = len(covered) / len(needs.procedure_codes) if needs.procedure_codes else 0

    credits = []
    matched_specialties: list[str] = []
    for category in needs.categories:
        relevant = CATEGORY_SPECIALTIES.get(category, ())
        if clinic.primary_specialty in relevant:
            credits.append(1.0)
            matched_specialties.append(clinic.primary_specialty)
        elif hit := next((s for s in clinic.sub_specialties if s in relevant), None):
            credits.append(SUB_SPECIALTY_CREDIT)
            matched_specialties.append(hit)
        else:
            credits.append(0.0)
    specialty_coverage = sum(credits) / len(credits) if credits else 0

    reasons = []
    if matched_specialties:
        labels = [SPECIALTY_LABELS[s] for s in dict.fromkeys(matched_specialties)]
        reasons.append("Uzmanlık: " + ", ".join(labels[:2]))
    if covered:
        names = [get_tariffs().procedures[c].name for c in covered]
        if len(covered) == len(needs.procedure_codes):
            reasons.append(f"Önerilen {len(covered)} işlemin tamamını yapıyor")
        else:
            reasons.append(
                f"Önerilen {len(needs.procedure_codes)} işlemin {len(covered)} tanesini yapıyor "
                f"({', '.join(names[:2])})"
            )
    return 0.5 * procedure_coverage + 0.5 * specialty_coverage, reasons


def _expertise_score(clinic: Clinic, needs: CaseNeeds) -> tuple[float, list[str]]:
    target = EXPERIENCE_TARGET_YEARS[needs.complexity]
    experience = min(clinic.years_experience / target, 1.0)

    relevant = list(
        dict.fromkeys(e for c in needs.categories for e in CATEGORY_EQUIPMENT.get(c, ()))
    )
    present = [e for e in relevant if e in clinic.equipment]
    reasons = [f"{clinic.years_experience} yıl deneyim"]
    if present:
        reasons.append(", ".join(EQUIPMENT_LABELS[e] for e in present[:2]) + " mevcut")
    if not relevant:
        return experience, reasons
    return 0.6 * experience + 0.4 * len(present) / len(relevant), reasons


def _fit_score(clinic: Clinic, patient: PatientContext) -> tuple[float, float | None, list[str]]:
    alignment = budget_alignment(patient.budget_tier, clinic.price_tier)
    budget = {"aligned": 1.0, "near": 0.5, "mismatch": 0.0}[alignment]
    reasons = ["Bütçe tercihinizle uyumlu"] if alignment == "aligned" else []

    origin = city_coordinates().get(patient.city or "")
    if origin is None:
        return 0.5 * budget + 0.25, None, reasons

    distance = haversine_km(origin, (clinic.latitude, clinic.longitude))
    proximity = math.exp(-distance / PROXIMITY_DECAY_KM)
    if clinic.city == patient.city:
        reasons.append(f"{clinic.city} içinde, yaklaşık {distance:.0f} km")
    return 0.5 * budget + 0.5 * proximity, round(distance, 1), reasons


def score_candidates(
    candidates: list[tuple[Clinic, float]], needs: CaseNeeds, patient: PatientContext
) -> list[Match]:
    """Re-rank (clinic, cosine similarity) pairs. Pure function, no I/O."""
    # Similarities are rescaled against the best candidate: absolute cosine values depend on
    # the embedding model, but "how close to the best semantic hit" is comparable across them.
    top_similarity = max((max(sim, 0.0) for _, sim in candidates), default=0.0)

    matches = []
    for clinic, similarity in candidates:
        semantic = max(similarity, 0.0) / top_similarity if top_similarity else 0.0
        specialty, specialty_reasons = _specialty_score(clinic, needs)
        expertise, expertise_reasons = _expertise_score(clinic, needs)
        fit, distance, fit_reasons = _fit_score(clinic, patient)

        breakdown = {
            "semantic": round(semantic, 4),
            "specialty": round(specialty, 4),
            "expertise": round(expertise, 4),
            "fit": round(fit, 4),
        }
        reasons = [*specialty_reasons, *expertise_reasons, *fit_reasons]
        if semantic >= 0.8:
            reasons.append("Klinik profili şikâyetinizle yüksek oranda örtüşüyor")
        if patient.anxiety_level >= 4 and "sedation" in clinic.equipment:
            reasons.append("Kaygılı hastalar için sedasyon seçeneği var")

        score = sum(WEIGHTS[name] * value for name, value in breakdown.items())
        matches.append(Match(clinic, score, breakdown, distance, reasons))

    matches.sort(key=lambda m: (-m.score, m.clinic.clinic_name))
    return matches


async def rank_clinics(
    session: AsyncSession, report: Report, profile: PatientProfile | None, limit: int = 10
) -> list[Match]:
    similarity = (1 - Clinic.embedding.cosine_distance(report.embedding)).label("similarity")
    rows = await session.execute(
        select(Clinic, similarity)
        .where(Clinic.embedding.is_not(None))
        .order_by(Clinic.embedding.cosine_distance(report.embedding))
        .limit(CANDIDATE_POOL)
    )
    candidates = [(clinic, float(sim)) for clinic, sim in rows.all()]
    matches = score_candidates(
        candidates, CaseNeeds.from_report(report), PatientContext.from_profile(profile)
    )
    return matches[:limit]
