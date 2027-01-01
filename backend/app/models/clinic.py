import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.core.database import Base
from app.models.enums import BudgetTier, Specialty


class Clinic(Base):
    __tablename__ = "clinics"
    __table_args__ = (
        Index(
            "ix_clinics_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    dentist_name: Mapped[str] = mapped_column(String(120))
    clinic_name: Mapped[str] = mapped_column(String(160))
    license_number: Mapped[str] = mapped_column(String(32))
    city: Mapped[str] = mapped_column(String(80), index=True)
    district: Mapped[str] = mapped_column(String(80))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)

    primary_specialty: Mapped[Specialty] = mapped_column(Enum(Specialty, name="specialty"))
    sub_specialties: Mapped[list[str]] = mapped_column(JSONB, default=list)
    years_experience: Mapped[int] = mapped_column(Integer)
    languages: Mapped[list[str]] = mapped_column(JSONB, default=list)
    # [{"code": "implant_single", "min_price": 28000, "max_price": 45000}]
    procedures: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    brands: Mapped[list[str]] = mapped_column(JSONB, default=list)
    equipment: Mapped[list[str]] = mapped_column(JSONB, default=list)
    price_tier: Mapped[BudgetTier] = mapped_column(
        Enum(BudgetTier, name="budget_tier"), default=BudgetTier.standard
    )
    accepts_international: Mapped[bool] = mapped_column(Boolean, default=False)
    avg_response_hours: Mapped[int] = mapped_column(Integer, default=24)
    bio: Mapped[str] = mapped_column(Text, default="")

    embedding: Mapped[list[float] | None] = mapped_column(Vector(get_settings().embedding_dim))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
