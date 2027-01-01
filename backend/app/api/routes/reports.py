import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy import select

from app.api.deps import CurrentPatient, SessionDep
from app.core.config import get_settings
from app.core.errors import ApiError
from app.models import PatientProfile, Report
from app.schemas.assessment import ReportOut
from app.services.ai_pipeline import (
    AssessmentPipeline,
    InvalidImage,
    NotDentalImage,
    PipelineError,
    get_pipeline,
    load_image,
)
from app.services.embeddings import get_embedder
from app.services.reports import build_report, report_out

router = APIRouter(prefix="/reports", tags=["reports"])


async def owned_report(report_id: uuid.UUID, user: CurrentPatient, session: SessionDep) -> Report:
    report = await session.get(Report, report_id)
    if report is None or report.patient_id != user.id:
        raise ApiError(404, "report_not_found", "Rapor bulunamadı.")
    return report


OwnedReport = Annotated[Report, Depends(owned_report)]


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def create_report(
    user: CurrentPatient,
    session: SessionDep,
    pipeline: Annotated[AssessmentPipeline, Depends(get_pipeline)],
    image: Annotated[UploadFile, File()],
    complaint: Annotated[str, Form(max_length=1000)] = "",
    demo_case: Annotated[str | None, Form(max_length=64)] = None,
):
    limit = get_settings().max_upload_bytes
    data = await image.read(limit + 1)
    if len(data) > limit:
        raise ApiError(413, "image_too_large", "Fotoğraf 8 MB'tan büyük olamaz.")

    # The photo is analysed in memory and never written to disk or the database.
    try:
        assessment = await pipeline.run(load_image(data, image.content_type), complaint, demo_case)
    except (InvalidImage, NotDentalImage) as exc:
        raise ApiError(422, exc.code, exc.user_message) from exc
    except PipelineError as exc:
        raise ApiError(502, exc.code, exc.user_message) from exc

    profile = await session.get(PatientProfile, user.id)
    report = await build_report(
        user.id,
        assessment,
        complaint.strip(),
        profile.dental_history if profile else "",
        get_embedder(),
    )
    session.add(report)
    await session.commit()
    await session.refresh(report)
    return report_out(report)


@router.get("", response_model=list[ReportOut])
async def list_reports(user: CurrentPatient, session: SessionDep):
    reports = await session.scalars(
        select(Report).where(Report.patient_id == user.id).order_by(Report.created_at.desc())
    )
    return [report_out(r) for r in reports]


@router.get("/{report_id}", response_model=ReportOut)
async def get_report(report: OwnedReport):
    return report_out(report)
