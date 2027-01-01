import uuid

from fastapi import APIRouter, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentDentist, CurrentPatient, CurrentUser, SessionDep
from app.core.errors import ApiError
from app.models import Clinic, Consultation, PatientProfile, Report
from app.models.enums import BudgetTier, ConsultationStatus, UserRole
from app.schemas.assessment import CostEstimate
from app.schemas.matching import (
    ClinicBrief,
    ConsultationCreate,
    ConsultationOut,
    ConsultationStatusUpdate,
    PatientBrief,
    ReportSummary,
)
from app.services.matching_engine import CANDIDATE_POOL, budget_alignment, rank_clinics

router = APIRouter(prefix="/consultations", tags=["consultations"])


async def _consultation_out(session: SessionDep, consultation: Consultation) -> ConsultationOut:
    profile = await session.get(PatientProfile, consultation.patient_id)
    report, clinic = consultation.report, consultation.clinic
    tier = profile.budget_tier if profile else BudgetTier.standard
    return ConsultationOut(
        id=consultation.id,
        status=consultation.status,
        created_at=consultation.created_at,
        message=consultation.message,
        match_percent=consultation.match_percent,
        budget_alignment=budget_alignment(tier, clinic.price_tier),
        clinic=ClinicBrief(
            id=clinic.id,
            clinic_name=clinic.clinic_name,
            dentist_name=clinic.dentist_name,
            city=clinic.city,
            district=clinic.district,
        ),
        patient=PatientBrief(
            full_name=consultation.patient.full_name,
            age=profile.age if profile else None,
            city=profile.city if profile else None,
            budget_tier=tier,
            anxiety_level=profile.anxiety_level if profile else 2,
            allergies=profile.allergies if profile else [],
        ),
        report=ReportSummary(
            id=report.id,
            complaint=report.complaint,
            findings=[o["label"] for o in report.extraction["observations"]],
            suggested_categories=report.extraction["suggested_categories"],
            complexity_level=report.complexity_level,
            confidence_score=report.extraction["confidence_score"],
            estimate=CostEstimate.model_validate(report.estimate),
        ),
    )


@router.post("", response_model=ConsultationOut, status_code=status.HTTP_201_CREATED)
async def request_consultation(body: ConsultationCreate, user: CurrentPatient, session: SessionDep):
    report = await session.get(Report, body.report_id)
    if report is None or report.patient_id != user.id:
        raise ApiError(404, "report_not_found", "Rapor bulunamadı.")
    if await session.get(Clinic, body.clinic_id) is None:
        raise ApiError(404, "clinic_not_found", "Klinik bulunamadı.")

    profile = await session.get(PatientProfile, user.id)
    ranked = await rank_clinics(session, report, profile, limit=CANDIDATE_POOL)
    match = next((m for m in ranked if m.clinic.id == body.clinic_id), None)

    consultation = Consultation(
        report_id=report.id,
        clinic_id=body.clinic_id,
        patient_id=user.id,
        message=body.message.strip(),
        match_percent=match.match_percent if match else 0,
    )
    session.add(consultation)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ApiError(
            409, "already_requested", "Bu kliniğe bu rapor için zaten talep gönderdiniz."
        ) from exc
    await session.refresh(consultation)
    return await _consultation_out(session, consultation)


@router.get("", response_model=list[ConsultationOut])
async def list_consultations(
    user: CurrentUser, session: SessionDep, status: ConsultationStatus | None = None
):
    query = select(Consultation).order_by(Consultation.created_at.desc())
    if user.role == UserRole.patient:
        query = query.where(Consultation.patient_id == user.id)
    else:
        query = query.join(Clinic, Consultation.clinic_id == Clinic.id).where(
            Clinic.owner_id == user.id
        )
    if status:
        query = query.where(Consultation.status == status)
    consultations = (await session.scalars(query)).unique().all()
    return [await _consultation_out(session, c) for c in consultations]


@router.patch("/{consultation_id}", response_model=ConsultationOut)
async def update_status(
    consultation_id: uuid.UUID,
    body: ConsultationStatusUpdate,
    user: CurrentDentist,
    session: SessionDep,
):
    consultation = await session.get(Consultation, consultation_id)
    if consultation is None or consultation.clinic.owner_id != user.id:
        raise ApiError(404, "consultation_not_found", "Talep bulunamadı.")
    consultation.status = body.status
    await session.commit()
    await session.refresh(consultation)
    return await _consultation_out(session, consultation)
