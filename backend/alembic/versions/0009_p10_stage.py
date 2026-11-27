"""Isolated P10 research tables. The P5 publication view is untouched."""

from alembic import op

revision = "0009_p10_stage"
down_revision = "0008_research_release"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA p10")
    op.execute("SET LOCAL search_path TO p10, public")
    op.execute(
        """CREATE TABLE horses(horse_id TEXT PRIMARY KEY,name TEXT,registration TEXT,registry TEXT,analysis_status TEXT,duplicate_flag TEXT)"""
    )
    op.execute(
        """CREATE TABLE local_nodes(root_id TEXT NOT NULL,node_id TEXT NOT NULL,name TEXT,is_root INTEGER NOT NULL CHECK(is_root IN (0,1)),status TEXT,PRIMARY KEY(root_id,node_id),FOREIGN KEY(root_id) REFERENCES horses(horse_id))"""
    )
    op.execute(
        """CREATE TABLE local_edges(root_id TEXT NOT NULL,child_id TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('S','D')),parent_id TEXT NOT NULL,status TEXT,PRIMARY KEY(root_id,child_id,role),FOREIGN KEY(root_id,child_id) REFERENCES local_nodes(root_id,node_id),FOREIGN KEY(root_id,parent_id) REFERENCES local_nodes(root_id,node_id),CHECK(child_id<>parent_id))"""
    )
    op.execute(
        """CREATE TABLE pedigree_positions(horse_id TEXT NOT NULL,position TEXT NOT NULL,generation INTEGER CHECK(generation BETWEEN 1 AND 4),ancestor_id TEXT,ancestor_name TEXT,status TEXT,source TEXT,PRIMARY KEY(horse_id,position),FOREIGN KEY(horse_id) REFERENCES horses(horse_id),FOREIGN KEY(horse_id,ancestor_id) REFERENCES local_nodes(root_id,node_id),CHECK(length(position)=generation))"""
    )
    op.execute(
        """CREATE TABLE coi(horse_id TEXT PRIMARY KEY,known_positions INTEGER CHECK(known_positions BETWEEN 0 AND 30),completeness DOUBLE PRECISION CHECK(completeness BETWEEN 0 AND 1),coi_tabular DOUBLE PRECISION CHECK(coi_tabular BETWEEN 0 AND 1),coi_recursive DOUBLE PRECISION CHECK(coi_recursive BETWEEN 0 AND 1),status TEXT,FOREIGN KEY(horse_id) REFERENCES horses(horse_id))"""
    )
    op.execute(
        """CREATE TABLE genetics(horse_id TEXT NOT NULL,disease TEXT NOT NULL CHECK(disease IN ('CA','SCID','LFS','OAAM1')),actual_status TEXT NOT NULL,p_clear DOUBLE PRECISION NOT NULL CHECK(p_clear BETWEEN 0 AND 1),p_carrier DOUBLE PRECISION NOT NULL CHECK(p_carrier BETWEEN 0 AND 1),p_affected DOUBLE PRECISION NOT NULL CHECK(p_affected BETWEEN 0 AND 1),scenario_type TEXT,PRIMARY KEY(horse_id,disease),FOREIGN KEY(horse_id) REFERENCES horses(horse_id),CHECK(abs(p_clear+p_carrier+p_affected-1)<0.000000001))"""
    )
    op.execute(
        """CREATE TABLE clinical(horse_id TEXT NOT NULL,disease TEXT NOT NULL,actual_status TEXT NOT NULL,evidence TEXT,PRIMARY KEY(horse_id,disease),FOREIGN KEY(horse_id,disease) REFERENCES genetics(horse_id,disease))"""
    )
    op.execute(
        "CREATE TABLE workbook_rows(sheet text, row_no integer, payload jsonb NOT NULL, PRIMARY KEY(sheet,row_no))"
    )
    op.execute("CREATE TABLE synthetic_rows(LIKE workbook_rows INCLUDING ALL)")
    op.execute(
        "CREATE TABLE release_manifest(version text PRIMARY KEY, excel_hash text NOT NULL, sqlite_hash text NOT NULL)"
    )
    op.execute("SET LOCAL search_path TO public")


def downgrade():
    for table in (
        "release_manifest",
        "synthetic_rows",
        "workbook_rows",
        "clinical",
        "genetics",
        "coi",
        "pedigree_positions",
        "local_edges",
        "local_nodes",
        "horses",
    ):
        op.execute(f"DROP TABLE p10.{table}")
    op.execute("DROP SCHEMA p10")
