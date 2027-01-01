"""users, patient profiles and clinics

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

user_role = postgresql.ENUM("patient", "dentist", name="user_role", create_type=False)
budget_tier = postgresql.ENUM("economy", "standard", "premium", name="budget_tier", create_type=False)
specialty = postgresql.ENUM(
    "general",
    "prosthodontics",
    "orthodontics",
    "implantology",
    "endodontics",
    "periodontology",
    "cosmetic",
    "oral_surgery",
    "pedodontics",
    name="specialty",
    create_type=False,
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    bind = op.get_bind()
    for enum in (user_role, budget_tier, specialty):
        enum.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "patient_profiles",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("age", sa.Integer()),
        sa.Column("city", sa.String(80)),
        sa.Column("anxiety_level", sa.Integer(), nullable=False),
        sa.Column("budget_tier", budget_tier, nullable=False),
        sa.Column("language", sa.String(8), nullable=False),
        sa.Column("dental_history", sa.Text(), nullable=False),
        sa.Column("allergies", postgresql.JSONB(), nullable=False),
    )

    op.create_table(
        "clinics",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("dentist_name", sa.String(120), nullable=False),
        sa.Column("clinic_name", sa.String(160), nullable=False),
        sa.Column("license_number", sa.String(32), nullable=False),
        sa.Column("city", sa.String(80), nullable=False),
        sa.Column("district", sa.String(80), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("primary_specialty", specialty, nullable=False),
        sa.Column("sub_specialties", postgresql.JSONB(), nullable=False),
        sa.Column("years_experience", sa.Integer(), nullable=False),
        sa.Column("languages", postgresql.JSONB(), nullable=False),
        sa.Column("procedures", postgresql.JSONB(), nullable=False),
        sa.Column("brands", postgresql.JSONB(), nullable=False),
        sa.Column("equipment", postgresql.JSONB(), nullable=False),
        sa.Column("price_tier", budget_tier, nullable=False),
        sa.Column("accepts_international", sa.Boolean(), nullable=False),
        sa.Column("avg_response_hours", sa.Integer(), nullable=False),
        sa.Column("bio", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(get_settings().embedding_dim)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_clinics_city", "clinics", ["city"])
    op.create_index(
        "ix_clinics_embedding_hnsw",
        "clinics",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_table("clinics")
    op.drop_table("patient_profiles")
    op.drop_table("users")
    bind = op.get_bind()
    for enum in (specialty, budget_tier, user_role):
        enum.drop(bind, checkfirst=True)
