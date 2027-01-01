from fastapi import APIRouter, Query

from app.api.deps import CurrentPatient, SessionDep
from app.api.routes.reports import OwnedReport
from app.models import PatientProfile
from app.schemas.clinic import ClinicOut
from app.schemas.matching import MatchOut, ScoreBreakdown
from app.services.matching_engine import Match, rank_clinics

router = APIRouter(tags=["matching"])


def match_out(match: Match) -> MatchOut:
    return MatchOut(
        clinic=ClinicOut.model_validate(match.clinic),
        match_percent=match.match_percent,
        distance_km=match.distance_km,
        reasons=match.reasons,
        summary=match.summary,
        breakdown=ScoreBreakdown(**match.breakdown),
    )


@router.get("/reports/{report_id}/matches", response_model=list[MatchOut])
async def report_matches(
    report: OwnedReport,
    user: CurrentPatient,
    session: SessionDep,
    limit: int = Query(default=10, ge=1, le=25),
):
    profile = await session.get(PatientProfile, user.id)
    return [match_out(m) for m in await rank_clinics(session, report, profile, limit)]
