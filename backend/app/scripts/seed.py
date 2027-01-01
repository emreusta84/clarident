"""Populate the database with demo clinics and accounts.

python -m app.scripts.seed           # no-op when data already exists
python -m app.scripts.seed --reset   # wipe and reseed
"""

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_engine, get_sessionmaker
from app.core.security import hash_password
from app.models import Clinic, Consultation, PatientProfile, Report, User
from app.models.enums import BudgetTier, ConsultationStatus, UserRole
from app.services.ai_pipeline import MOCK_CASES, Assessment, apply_output_guardrails
from app.services.clinic_text import clinic_embedding_text
from app.services.cost_estimator import estimate_costs
from app.services.embeddings import get_embedder
from app.services.matching_engine import rank_clinics
from app.services.reports import build_report

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEMO_PASSWORD = "Demo1234!"
DEMO_PATIENT_EMAIL = "hasta@clarident.app"

PATIENTS = [
    {
        "email": DEMO_PATIENT_EMAIL,
        "full_name": "Deniz Yılmaz",
        "profile": {
            "age": 31,
            "city": "İstanbul",
            "anxiety_level": 3,
            "budget_tier": BudgetTier.standard,
            "dental_history": "İki yıl önce dolgu yapıldı. Ön dişlerde hafif çapraşıklık var.",
            "allergies": ["penisilin"],
        },
    },
    {
        "email": "hasta2@clarident.app",
        "full_name": "Murat Kılıç",
        "profile": {
            "age": 47,
            "city": "Antalya",
            "anxiety_level": 4,
            "budget_tier": BudgetTier.premium,
            "dental_history": "Sağ alt azı dişi beş yıl önce çekildi.",
            "allergies": [],
        },
    },
    {
        "email": "hasta3@clarident.app",
        "full_name": "Ece Güler",
        "profile": {
            "age": 24,
            "city": "Ankara",
            "anxiety_level": 1,
            "budget_tier": BudgetTier.economy,
            "dental_history": "",
            "allergies": [],
        },
    },
]


async def seed_clinics(session: AsyncSession, password_hash: str) -> list[Clinic]:
    embedder = get_embedder()
    clinics = []
    for row in json.loads((DATA_DIR / "seed_clinics.json").read_text(encoding="utf-8")):
        email = row.pop("email")
        owner = User(
            email=email,
            password_hash=password_hash,
            full_name=row["dentist_name"],
            role=UserRole.dentist,
        )
        session.add(owner)
        await session.flush()
        clinic = Clinic(owner_id=owner.id, **row)
        clinic.embedding = await embedder.embed(clinic_embedding_text(clinic))
        session.add(clinic)
        clinics.append(clinic)
    return clinics


async def seed_patients(session: AsyncSession, password_hash: str) -> list[User]:
    patients = []
    for row in PATIENTS:
        user = User(
            email=row["email"],
            password_hash=password_hash,
            full_name=row["full_name"],
            role=UserRole.patient,
            patient_profile=PatientProfile(**row["profile"]),
        )
        session.add(user)
        patients.append(user)
    await session.flush()
    return patients


SAMPLE_REPORTS = [
    (0, "crowding_discoloration", "Alt ön dişlerim üst üste bindi, rengi de sarardı."),
    (1, "recession_missing", "Diş etlerim çekiliyor, arkada eksik dişim var."),
    (2, "chipped_anterior", "Ön dişimin ucu kırıldı."),
]


async def seed_reports(session: AsyncSession, patients: list[User]) -> list[Report]:
    embedder = get_embedder()
    reports = []
    for patient_index, case, complaint in SAMPLE_REPORTS:
        patient = patients[patient_index]
        extraction = apply_output_guardrails(MOCK_CASES[case])
        assessment = Assessment(
            extraction=extraction,
            estimate=estimate_costs(extraction.suggested_categories, extraction.complexity_level),
            provider="mock",
        )
        report = await build_report(
            patient.id, assessment, complaint, patient.patient_profile.dental_history, embedder
        )
        session.add(report)
        reports.append(report)
    await session.flush()
    return reports


async def seed_consultations(
    session: AsyncSession, patients: list[User], reports: list[Report]
) -> None:
    """Send each sample report to its two best matches so the clinic dashboards are not empty."""
    statuses = [ConsultationStatus.new, ConsultationStatus.reviewed]
    for (patient_index, _, complaint), report in zip(SAMPLE_REPORTS, reports, strict=True):
        patient = patients[patient_index]
        matches = await rank_clinics(session, report, patient.patient_profile, limit=2)
        for match, status in zip(matches, statuses, strict=False):
            session.add(
                Consultation(
                    report_id=report.id,
                    clinic_id=match.clinic.id,
                    patient_id=patient.id,
                    message=complaint,
                    match_percent=match.match_percent,
                    status=status,
                )
            )


async def seed(session: AsyncSession) -> None:
    # One bcrypt round for all demo accounts keeps container startup fast.
    password_hash = hash_password(DEMO_PASSWORD)
    await seed_clinics(session, password_hash)
    patients = await seed_patients(session, password_hash)
    reports = await seed_reports(session, patients)
    await seed_consultations(session, patients, reports)
    await session.commit()


async def main(reset: bool) -> None:
    async with get_sessionmaker()() as session:
        if reset:
            await session.execute(text("TRUNCATE users CASCADE"))
            await session.commit()
        elif await session.scalar(select(func.count()).select_from(User)):
            print("seed: data already present, skipping")
            return
        await seed(session)
        clinics = await session.scalar(select(func.count()).select_from(Clinic))
        print(f"seed: inserted {clinics} clinics and {len(PATIENTS)} patients")
    await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    asyncio.run(main(parser.parse_args().reset))
