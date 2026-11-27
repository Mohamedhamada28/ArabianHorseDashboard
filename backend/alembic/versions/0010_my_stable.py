"""Account favorites on the application branch (independent of P10 staging)."""
import sqlalchemy as sa
from alembic import op

revision = "0010_my_stable"
down_revision = "0008_research_release"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "stable_favorites",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("release", sa.String(64), primary_key=True),
        sa.Column("horse_id", sa.String(120), primary_key=True),
    )


def downgrade():
    op.drop_table("stable_favorites")
