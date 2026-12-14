"""Set HORSE_TEST_RELEASE=1 on a populated P10 deployment for the full release gate."""
import os
import sqlite3

import pytest

from app.research.canonical import cycles, compact, persist, SOURCES
from types import SimpleNamespace
from hashlib import sha256
import json


def test_cycle_isolation():
    assert cycles({"a":["b","c"],"b":["d",None],"c":[None,None],"d":["b",None]})=={"b","d"}
    assert not cycles({"a":["b","c"],"b":["d",None],"c":["d",None]})


def test_published_coordinates():
    data=json.loads(SOURCES.read_text(encoding="utf8"))
    for reg,name in [("23017","KA NAMEER"),("15439","DANAT AL ARAB")]:
        url,positions=data["direct"][reg]
        assert url.startswith("https://eahs.ae/") and positions[0]==compact(name)
        assert {"GAZALALSHAQAB","PADRONSPSYCHE"}<=set(positions)
    for key,record in data["parents"].items():
        assert key[-1] in "SD" and record[0].startswith("ANC-")
        assert record[1].startswith("https://")


def test_immutable_local_coordinates(tmp_path):
    item=dict(canonical="AH:a",english="Example",arabic=None,registration=None,authority=None,
              birth_year=None,role="S",parents=[None,None],status="Local only",aliases=[])
    idx=SimpleNamespace(records={"a":item},remap={},sources={"a":[]},stats={},documented={},decisions=[])
    d=SimpleNamespace(identities=idx,horses={"h":{}},slots={"h":{"S":{"Ancestor_ID":"a"}}})
    path=tmp_path/"id.sqlite"
    persist(d,{("h","S"):["old"]},[],{},{("h","S"):{"Ancestor_ID":"original"}},[],path)
    db=sqlite3.connect(path)
    try:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
        old,p10,new=db.execute("SELECT p5,p10,analysis FROM occurrence").fetchone()
        assert json.loads(old)==["old"]
        assert json.loads(p10)["Ancestor_ID"]=="original"
        assert json.loads(new)["Ancestor_ID"]=="a"
        assert not db.execute("SELECT * FROM mapping").fetchall()
    finally:
        db.close()


def test_frozen_census():
    release=json.loads(SOURCES.with_name("registry_counts.json").read_text())
    assert release["fingerprint"][-1]==sha256(SOURCES.read_text(encoding="utf8").encode()).hexdigest()
    for key in ["before","after"]:
        assert 0<release[key]["documented"]<=release[key]["calculable"]<=release[key]["total"]==718*862


@pytest.mark.skipif(os.getenv("HORSE_TEST_RELEASE")!="1",reason="requires private archive and P10 database")
def test_installed_release():
    from app.research.api import dataset
    check_release(dataset())


def check_release(d):
    check_evidence_release(d.identities)
    idx=d.identities
    assert idx.stats['groups']==6031 and len(idx.decisions)==391
    assert all(r["reason"] and r["disposition"] for r in idx.decisions)
    assert not cycles(idx.graph)
    assert idx.records["ANC-04031"]["canonical"] is None
    assert idx.graph["ANC-04031@1"]!=idx.graph["ANC-04031@2"]
    assert idx.pair("AHF-00263","AHF-00264")["coi"]==pytest.approx(.0625)
    assert idx.pair("AHF-00004","AHF-00066")["coi"]==pytest.approx(.251953125)
    assert not any(u in ("ANC-01078","ANC-01903") for h,u in idx.documented)
    assert idx.remap["ANC-01307"]=="ANC-00083"
    for dam,expected in [("AHF-00002",.0078125),("AHF-00448",.00830078125),("AHF-01136",.00390625)]:
        result=d.prospective("AHF-00004",dam)
        assert result["identity_scope"]=="Documented"
        assert result["coi"]==pytest.approx(expected)
        assert result["tabular"]==pytest.approx(expected)
        assert result["kinship"]==pytest.approx(expected)
    assert set(idx.pair("AHF-00004","AHF-00002")["documented_ids"])=={"ANC-00039","ANC-00048"}


def test_evidence_family_boundaries():
    from app.research.canonical import ANCHORS, SPLITS
    assert set(ANCHORS) == {"ANC-01465", "ANC-02568", "ANC-04300"}
    assert not {"ANC-01078", "ANC-01903"} & SPLITS.keys()
    for uid, (child, reference, note) in ANCHORS.items():
        assert compact(child) == child
        assert reference.startswith("https://") and note
        assert len(SPLITS[uid]) == 1
        assert SPLITS[uid][0][-1] != reference


def check_evidence_release(idx):
    expected = {
        "ANC-01465": {920, 1128, 1241, 1305, 1380},
        "ANC-02568": {1202},
        "ANC-04300": {888, 1061, 1163, 1344},
    }
    for uid, roots in expected.items():
        assert idx.records[uid]["canonical"] is None
        assert {h for h, u in idx.documented if u == uid + "@1"} == {
            f"AHF-{n:05d}" for n in roots
        }
    assert idx.stats["dispositions"]["Unresolved"] == 263
    assert idx.stats["parent_corrections"] == 110
    assert idx.records["ANC-04300@1"]["registration"] == "E 599"
