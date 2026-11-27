"""Add idempotency key to durable analysis jobs."""

from alembic import op
import sqlalchemy as sa

revision = "0002_analysis_job_idempotency"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("analysis_jobs", sa.Column("request_key", sa.String(length=200), nullable=True))
    op.create_unique_constraint("uq_analysis_jobs_request_key", "analysis_jobs", ["request_key"])


def downgrade() -> None:
    op.drop_constraint("uq_analysis_jobs_request_key", "analysis_jobs", type_="unique")
    op.drop_column("analysis_jobs", "request_key")
