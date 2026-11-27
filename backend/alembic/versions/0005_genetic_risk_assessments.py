"""Persist auditable, evidence-gated genetic risk assessments."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_genetic_risk_assessments"
down_revision = "0004_batch_verification_len"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "genetic_risk_assessments",
        sa.Column("horse_uid", sa.String(length=120), nullable=False),
        sa.Column("condition_code", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("inheritance_pattern", sa.String(length=80), nullable=False),
        sa.Column("affected_probability", sa.Float(), nullable=True),
        sa.Column("carrier_probability", sa.Float(), nullable=True),
        sa.Column("clear_probability", sa.Float(), nullable=True),
        sa.Column("rule_version", sa.String(length=80), nullable=False),
        sa.Column("methodology", sa.Text(), nullable=False),
        sa.Column("limitations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["horse_uid"], ["horses.horse_uid"], name="fk_genetic_risk_assessments_horse_uid_horses", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_genetic_risk_assessments"),
    )
    op.create_index("ix_genetic_risk_horse_latest", "genetic_risk_assessments", ["horse_uid", "assessed_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_genetic_risk_horse_latest", table_name="genetic_risk_assessments")
    op.drop_table("genetic_risk_assessments")
