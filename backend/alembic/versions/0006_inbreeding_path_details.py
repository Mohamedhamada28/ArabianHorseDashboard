"""Persist generation coverage and Wright path evidence."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_inbreeding_path_details"
down_revision = "0005_genetic_risk_assessments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for column, default in (
        ("generation_coverage", "[]"),
        ("path_contributions", "[]"),
        ("founder_assumptions", "[]"),
        ("invalid_relationships", "[]"),
        ("matrix_validation", "{}"),
    ):
        op.add_column(
            "inbreeding_calculations",
            sa.Column(
                column,
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text(f"'{default}'"),
            ),
        )


def downgrade() -> None:
    for column in (
        "matrix_validation",
        "invalid_relationships",
        "founder_assumptions",
        "path_contributions",
        "generation_coverage",
    ):
        op.drop_column("inbreeding_calculations", column)
