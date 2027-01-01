import uuid

from app.models import Report
from app.schemas.assessment import CostEstimate, ReportOut, VisualExtraction
from app.services.ai_pipeline import Assessment
from app.services.embeddings import EmbeddingProvider

CATEGORY_LABELS = {
    "hygiene": "Diş taşı temizliği ve bakım",
    "whitening": "Diş beyazlatma",
    "restorative": "Dolgu ve kompozit bonding",
    "veneers": "Lamina kaplama ve gülüş tasarımı",
    "crowns": "Zirkonyum kron",
    "orthodontics": "Ortodonti, diş teli ve şeffaf plak",
    "periodontal": "Diş eti tedavisi",
    "endodontic": "Kanal tedavisi",
    "implant": "İmplant",
    "extraction": "Diş çekimi",
}


def report_embedding_text(assessment: Assessment, complaint: str, dental_history: str) -> str:
    extraction = assessment.extraction
    parts = [
        complaint,
        dental_history,
        " ".join(f"{o.label}. {o.description}" for o in extraction.observations),
        " ".join(CATEGORY_LABELS[c] for c in extraction.suggested_categories),
        " ".join(item.name for item in assessment.estimate.items),
    ]
    return ". ".join(part for part in parts if part)


async def build_report(
    patient_id: uuid.UUID,
    assessment: Assessment,
    complaint: str,
    dental_history: str,
    embedder: EmbeddingProvider,
) -> Report:
    text = report_embedding_text(assessment, complaint, dental_history)
    return Report(
        patient_id=patient_id,
        complaint=complaint,
        provider=assessment.provider,
        complexity_level=assessment.extraction.complexity_level,
        extraction=assessment.extraction.model_dump(mode="json"),
        estimate=assessment.estimate.model_dump(mode="json"),
        embedding=await embedder.embed(text),
    )


def report_out(report: Report) -> ReportOut:
    extraction = VisualExtraction.model_validate(report.extraction)
    return ReportOut(
        id=report.id,
        created_at=report.created_at,
        complaint=report.complaint,
        provider=report.provider,
        estimate=CostEstimate.model_validate(report.estimate),
        **extraction.model_dump(),
    )
