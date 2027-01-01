from app.models import Clinic
from app.services.tariffs import get_tariffs

SPECIALTY_LABELS = {
    "general": "Genel diş hekimliği",
    "prosthodontics": "Protetik diş tedavisi",
    "orthodontics": "Ortodonti",
    "implantology": "İmplantoloji",
    "endodontics": "Endodonti",
    "periodontology": "Periodontoloji",
    "cosmetic": "Estetik diş hekimliği",
    "oral_surgery": "Ağız, diş ve çene cerrahisi",
    "pedodontics": "Çocuk diş hekimliği",
}

EQUIPMENT_LABELS = {
    "cbct_3d": "3D tomografi (CBCT)",
    "intraoral_scanner": "Ağız içi tarayıcı",
    "digital_smile_design": "Dijital gülüş tasarımı",
    "cad_cam": "CAD/CAM",
    "dental_laser": "Diş lazeri",
    "microscope": "Dental mikroskop",
    "sedation": "Sedasyon",
}


def clinic_embedding_text(clinic: Clinic) -> str:
    """Text the matcher embeds: what the clinic says about itself plus what it actually offers."""
    procedures = get_tariffs().procedures
    offered = [procedures[p["code"]].name for p in clinic.procedures if p["code"] in procedures]
    specialties = [clinic.primary_specialty, *clinic.sub_specialties]
    parts = [
        clinic.bio,
        " ".join(SPECIALTY_LABELS.get(s, s) for s in specialties),
        " ".join(offered),
        " ".join(clinic.brands),
    ]
    return ". ".join(part for part in parts if part)
