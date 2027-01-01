from fastapi import APIRouter

from app.api.routes import auth, clinics, consultations, matches, patients, reports

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(patients.router)
api_router.include_router(clinics.router)
api_router.include_router(reports.router)
api_router.include_router(matches.router)
api_router.include_router(consultations.router)
