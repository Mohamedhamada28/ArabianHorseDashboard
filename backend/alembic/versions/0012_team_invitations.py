"""Invitation-only team registration on the operational database branch."""
from alembic import op
import sqlalchemy as sa

revision = "0012_team_invitations"
down_revision = "0010_my_stable"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("team_invitations",
        sa.Column("email", sa.String(320), primary_key=True),
        sa.Column("code_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column("issued_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False))


def downgrade():
    op.drop_table("team_invitations")
