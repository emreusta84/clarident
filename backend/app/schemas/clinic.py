import re
import uuid
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import BudgetTier, Specialty
from app.schemas.common import OrmModel
from app.services.tariffs import get_tariffs

# Demo format mirroring a chamber registration: two-digit province code + five-digit serial.
LICENSE_RE = re.compile(r"^TDB-\d{2}-\d{5}$")


class ClinicProcedure(BaseModel):
    code: str
    min_price: int = Field(ge=0)
    max_price: int = Field(ge=0)

    @field_validator("code")
    @classmethod
    def known_code(cls, value: str) -> str:
        if value not in get_tariffs().procedures:
            raise ValueError(f"unknown procedure code: {value}")
        return value

    @model_validator(mode="after")
    def ordered_range(self) -> Self:
        if self.max_price < self.min_price:
            raise ValueError("max_price must be greater than or equal to min_price")
        return self


class ClinicIn(BaseModel):
    dentist_name: str = Field(min_length=2, max_length=120)
    clinic_name: str = Field(min_length=2, max_length=160)
    license_number: str
    city: str = Field(min_length=2, max_length=80)
    district: str = Field(min_length=2, max_length=80)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    primary_specialty: Specialty
    sub_specialties: list[Specialty] = Field(default_factory=list)
    years_experience: int = Field(ge=0, le=60)
    languages: list[str] = Field(default_factory=lambda: ["tr"])
    procedures: list[ClinicProcedure] = Field(default_factory=list)
    brands: list[str] = Field(default_factory=list)
    equipment: list[str] = Field(default_factory=list)
    price_tier: BudgetTier = BudgetTier.standard
    accepts_international: bool = False
    avg_response_hours: int = Field(default=24, ge=1, le=168)
    bio: str = Field(default="", max_length=2000)

    @field_validator("license_number")
    @classmethod
    def license_format(cls, value: str) -> str:
        if not LICENSE_RE.match(value):
            raise ValueError("license_number must look like TDB-34-01234")
        return value


class ClinicOut(OrmModel, ClinicIn):
    id: uuid.UUID


class ProcedureOut(BaseModel):
    code: str
    name: str
    category: str
    unit: str
    min_price: int
    max_price: int


class CityOut(BaseModel):
    name: str
    latitude: float
    longitude: float


class EquipmentOut(BaseModel):
    code: str
    label: str


class CatalogOut(BaseModel):
    currency: str
    procedures: list[ProcedureOut]
    specialties: list[str]
    equipment: list[str]
    cities: list[str]
    city_locations: list[CityOut]
    equipment_options: list[EquipmentOut]
