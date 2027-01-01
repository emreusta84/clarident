import uuid

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import CurrentDentist, CurrentUser, SessionDep
from app.core.errors import ApiError
from app.models import Clinic
from app.models.enums import Specialty
from app.schemas.clinic import (
    CatalogOut,
    CityOut,
    ClinicIn,
    ClinicOut,
    EquipmentOut,
    ProcedureOut,
)
from app.services.clinic_text import EQUIPMENT_LABELS, clinic_embedding_text
from app.services.embeddings import get_embedder
from app.services.geo import city_coordinates
from app.services.tariffs import get_tariffs

router = APIRouter(tags=["clinics"])


@router.get("/catalog", response_model=CatalogOut)
async def catalog():
    tariffs = get_tariffs()
    return CatalogOut(
        currency=tariffs.currency,
        procedures=[ProcedureOut(**vars(p)) for p in tariffs.procedures.values()],
        specialties=[s.value for s in Specialty],
        equipment=list(EQUIPMENT_LABELS),
        cities=list(city_coordinates()),
        city_locations=[
            CityOut(name=name, latitude=lat, longitude=lon)
            for name, (lat, lon) in city_coordinates().items()
        ],
        equipment_options=[
            EquipmentOut(code=code, label=label) for code, label in EQUIPMENT_LABELS.items()
        ],
    )


@router.get("/clinics", response_model=list[ClinicOut])
async def list_clinics(
    session: SessionDep,
    _: CurrentUser,
    city: str | None = None,
    specialty: Specialty | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = select(Clinic).order_by(Clinic.clinic_name).limit(limit).offset(offset)
    if city:
        query = query.where(Clinic.city == city)
    if specialty:
        query = query.where(Clinic.primary_specialty == specialty)
    return (await session.scalars(query)).all()


@router.get("/clinics/me", response_model=ClinicOut)
async def my_clinic(user: CurrentDentist, session: SessionDep):
    clinic = await session.scalar(select(Clinic).where(Clinic.owner_id == user.id))
    if clinic is None:
        raise ApiError(404, "clinic_not_found", "Henüz bir klinik profili oluşturmadınız.")
    return clinic


@router.put("/clinics/me", response_model=ClinicOut)
async def upsert_my_clinic(body: ClinicIn, user: CurrentDentist, session: SessionDep):
    clinic = await session.scalar(select(Clinic).where(Clinic.owner_id == user.id))
    if clinic is None:
        clinic = Clinic(owner_id=user.id)
        session.add(clinic)
    for field, value in body.model_dump(mode="json").items():
        setattr(clinic, field, value)
    clinic.embedding = await get_embedder().embed(clinic_embedding_text(clinic))
    await session.commit()
    await session.refresh(clinic)
    return clinic


@router.get("/clinics/{clinic_id}", response_model=ClinicOut)
async def get_clinic(clinic_id: uuid.UUID, session: SessionDep, _: CurrentUser):
    clinic = await session.get(Clinic, clinic_id)
    if clinic is None:
        raise ApiError(404, "clinic_not_found", "Klinik bulunamadı.")
    return clinic
