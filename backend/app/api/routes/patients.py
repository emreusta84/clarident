from fastapi import APIRouter

from app.api.deps import CurrentPatient, SessionDep
from app.models import PatientProfile
from app.schemas.patient import PatientProfileIn, PatientProfileOut

router = APIRouter(prefix="/patients", tags=["patients"])


async def _profile(session: SessionDep, user_id) -> PatientProfile:
    profile = await session.get(PatientProfile, user_id)
    if profile is None:
        profile = PatientProfile(user_id=user_id)
        session.add(profile)
        await session.flush()
    return profile


@router.get("/me", response_model=PatientProfileOut)
async def get_profile(user: CurrentPatient, session: SessionDep):
    profile = await _profile(session, user.id)
    await session.commit()
    return profile


@router.put("/me", response_model=PatientProfileOut)
async def update_profile(body: PatientProfileIn, user: CurrentPatient, session: SessionDep):
    profile = await _profile(session, user.id)
    for field, value in body.model_dump().items():
        setattr(profile, field, value)
    await session.commit()
    return profile
