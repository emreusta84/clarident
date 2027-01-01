from pydantic import BaseModel, Field

from app.models.enums import BudgetTier
from app.schemas.common import OrmModel


class PatientProfileIn(BaseModel):
    age: int | None = Field(default=None, ge=1, le=120)
    city: str | None = Field(default=None, max_length=80)
    anxiety_level: int = Field(default=2, ge=1, le=5)
    budget_tier: BudgetTier = BudgetTier.standard
    language: str = Field(default="tr", min_length=2, max_length=8)
    dental_history: str = Field(default="", max_length=2000)
    allergies: list[str] = Field(default_factory=list, max_length=20)


class PatientProfileOut(OrmModel, PatientProfileIn):
    pass
