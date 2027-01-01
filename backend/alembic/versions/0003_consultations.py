"""consultation requests

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

consultation_status = postgresql.ENUM(
    "new", "reviewed", "scheduled", "archived", name="consultation_status", create_type=False
)


def upgrade() -> None:
    consultation_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "consultations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "report_id", sa.Uuid(), sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "clinic_id", sa.Uuid(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "patient_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("match_percent", sa.Integer(), nullable=False),
        sa.Column("status", consultation_status, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("report_id", "clinic_id", name="uq_consultation_report_clinic"),
    )
    op.create_index("ix_consultations_clinic_id", "consultations", ["clinic_id"])
    op.create_index("ix_consultations_patient_id", "consultations", ["patient_id"])


def downgrade() -> None:
    op.drop_table("consultations")
    consultation_status.drop(op.get_bind(), checkfirst=True)
