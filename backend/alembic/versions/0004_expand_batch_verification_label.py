"""Preserve long evidence verification labels from source workbooks."""

from alembic import op
import sqlalchemy as sa

revision = "0004_batch_verification_len"
down_revision = "0003_login_rate_limit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "batch_records",
        "verification_status",
        existing_type=sa.String(length=32),
        type_=sa.String(length=120),
        existing_nullable=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    longest = bind.execute(sa.text("SELECT max(length(verification_status)) FROM batch_records")).scalar_one_or_none()
    if longest and longest > 32:
        raise RuntimeError("Cannot downgrade verification_status to length 32 while longer source labels exist.")
    op.alter_column(
        "batch_records",
        "verification_status",
        existing_type=sa.String(length=120),
        type_=sa.String(length=32),
        existing_nullable=False,
    )
