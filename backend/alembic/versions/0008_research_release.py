"""Publish the approved workbook through a read-only relation, preserving source history."""

from alembic import op

revision = "0008_research_release"
down_revision = "0007_notifications"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE VIEW research_release_rows WITH (security_invoker=true) AS
          SELECT r.batch_id, r.source_sheet, r.source_row_number, r.raw_values
          FROM batch_records r
          JOIN batch_files f ON f.id = r.source_file_id AND f.batch_id = r.batch_id
          JOIN batches b ON b.id = r.batch_id
          WHERE f.sha256 = '00cdc05709d998d16b6173306bbdc017d23b991fa529ad401d530ee0a9964d0a'
            AND f.original_filename = 'Arabian_Horse_Master_Dataset_FINAL_Research_Prototype.xlsx'
            AND b.source = f.original_filename AND b.status = 'Imported'
    """)


def downgrade():
    op.execute("DROP VIEW research_release_rows")
