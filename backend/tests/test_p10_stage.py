"""Run with P10_STAGE_DSN set to the isolated local staging database."""

import os

import psycopg
import pytest


@pytest.fixture
def stage():
    dsn = os.environ.get("P10_STAGE_DSN")
    if not dsn:
        pytest.skip("isolated P10 staging DSN not configured")
    with psycopg.connect(dsn) as db:
        assert db.info.dbname == "p10_stage" and db.info.host in (
            "127.0.0.1",
            "localhost",
            "::1",
        )
        db.execute("SET TRANSACTION READ ONLY")
        yield db


def test_release_coverage(stage):
    assert (
        stage.execute("""
        SELECT horse_id FROM p10.horses EXCEPT
        SELECT raw_values->>'Horse_ID' FROM research_release_rows WHERE source_sheet='Horses'
    """).fetchall()
        == []
    )
    assert stage.execute("SELECT count(*) FROM p10.horses").fetchone() == (1639,)
    assert stage.execute(
        "SELECT count(*) FROM p10.horses WHERE registry ILIKE '%Egyptian%'"
    ).fetchone() == (76,)
    assert (
        stage.execute(
            "SELECT horse_id FROM p10.pedigree_positions GROUP BY horse_id HAVING count(*) <> 30"
        ).fetchall()
        == []
    )


def test_identity_and_clinical_boundaries(stage):
    assert stage.execute("""
        SELECT count(*) FROM (
        SELECT node_id FROM p10.local_nodes GROUP BY node_id HAVING count(DISTINCT root_id)>1) n
    """).fetchone() == (3079,)
    assert stage.execute(
        "SELECT actual_status,count(*) FROM p10.clinical GROUP BY actual_status"
    ).fetchall() == [("UNKNOWN", 6556)]
    assert stage.execute(
        "SELECT count(*) FROM p10.synthetic_rows WHERE sheet='Synthetic_Horses'"
    ).fetchone() == (2160,)
    assert stage.execute("""
        SELECT count(*) FROM p10.horses h JOIN p10.synthetic_rows s
        ON s.sheet='Synthetic_Horses' AND s.payload->>'Sim_Horse_ID'=h.horse_id
    """).fetchone() == (0,)


def test_conditional_and_blocked_coi(stage):
    assert stage.execute("""
        SELECT coi_tabular,coi_recursive,status FROM p10.coi WHERE horse_id='AHF-00328'
    """).fetchone() == (0.25, 0.25, "CERT_LOCAL_IDENTITY_SCENARIO")
    assert stage.execute("""
        SELECT horse_id FROM p10.coi WHERE coi_tabular IS NULL AND coi_recursive IS NULL ORDER BY horse_id
    """).fetchall() == [
        (h,) for h in ("AHF-00382", "AHF-00396", "AHF-00403", "AHF-00427")
    ]
