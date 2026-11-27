"""Add persistent failed login rate limiting."""

from alembic import op
import sqlalchemy as sa

revision = "0003_login_rate_limit"
down_revision = "0002_analysis_job_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_login_attempts",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_login_attempts")),
    )
    op.create_index("ix_auth_login_attempt_key_time", "auth_login_attempts", ["key_hash", "attempted_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_login_attempt_key_time", table_name="auth_login_attempts")
    op.drop_table("auth_login_attempts")
