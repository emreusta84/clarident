from enum import StrEnum


class UserRole(StrEnum):
    patient = "patient"
    dentist = "dentist"


class BudgetTier(StrEnum):
    economy = "economy"
    standard = "standard"
    premium = "premium"


class ComplexityLevel(StrEnum):
    low = "low"
    moderate = "moderate"
    complex = "complex"


class ConsultationStatus(StrEnum):
    new = "new"
    reviewed = "reviewed"
    scheduled = "scheduled"
    archived = "archived"


class Specialty(StrEnum):
    general = "general"
    prosthodontics = "prosthodontics"
    orthodontics = "orthodontics"
    implantology = "implantology"
    endodontics = "endodontics"
    periodontology = "periodontology"
    cosmetic = "cosmetic"
    oral_surgery = "oral_surgery"
    pedodontics = "pedodontics"


class TreatmentCategory(StrEnum):
    hygiene = "hygiene"
    whitening = "whitening"
    restorative = "restorative"
    veneers = "veneers"
    crowns = "crowns"
    orthodontics = "orthodontics"
    periodontal = "periodontal"
    endodontic = "endodontic"
    implant = "implant"
    extraction = "extraction"


class Region(StrEnum):
    upper_anterior = "upper_anterior"
    upper_posterior = "upper_posterior"
    lower_anterior = "lower_anterior"
    lower_posterior = "lower_posterior"
    gingiva = "gingiva"
