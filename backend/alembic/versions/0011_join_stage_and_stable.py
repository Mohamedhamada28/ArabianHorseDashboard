"""Join the optional staging and application migration branches."""
revision = "0011_join_stage_and_stable"
down_revision = ("0009_p10_stage", "0010_my_stable")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
