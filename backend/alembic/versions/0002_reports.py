"""assessment reports

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

complexity_level = postgresql.ENUM(
    "low", "moderate", "complex", name="complexity_level", create_type=False
)


def upgrade() -> None:
    complexity_level.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "patient_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("complaint", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("complexity_level", complexity_level, nullable=False),
        sa.Column("extraction", postgresql.JSONB(), nullable=False),
        sa.Column("estimate", postgresql.JSONB(), nullable=False),
        sa.Column("embedding", Vector(get_settings().embedding_dim)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_reports_patient_id", "reports", ["patient_id"])


def downgrade() -> None:
    op.drop_table("reports")
    complexity_level.drop(op.get_bind(), checkfirst=True)
