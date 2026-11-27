import base64

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.main import app
from app.models import Role,User


@pytest.fixture
def p10(monkeypatch):
    settings=get_settings()
    if not settings.p10_read_url:
        pytest.skip("P10 reader not configured")
    monkeypatch.setattr(settings,"research_release","P10")
    return TestClient(app)


def test_real_release_profile_and_search(p10):
    base="/api/v1/guest/research"
    assert p10.get(base+"/summary").json()["counts"]["Pedigree_Import"]==49170
    for query in ("27115","AHF-00001","M O H SAFAH"):
        assert any(h["id"]=="AHF-00001" for h in p10.get(base+"/horses",params={"q":query}).json()["items"])
    assert p10.get(base+"/horses?evidence=conditional").json()["total"]==1
    data=p10.get(base+"/horses/AHF-00328?compare=AHF-00403").json()
    assert data["individual"]["status"]=="CERT_LOCAL_IDENTITY_SCENARIO"
    assert data["shared"]==[] and data["cross_root_status"]=="Insufficient Data"
    assert set(data["clinical"].values())=={"UNKNOWN"}


def test_p10_admin_boundaries(p10):
    path="/api/v1/research/admin/review"
    assert p10.get(path).status_code==401
    assert p10.get(path.replace("/research","/guest/research")).status_code==404
    app.dependency_overrides[get_current_user]=lambda:User(roles=[Role(code="viewer")])
    try:
        assert p10.get(path).status_code==403
    finally:
        app.dependency_overrides.pop(get_current_user)


def test_reports_model_and_assumptions(p10):
    base="/api/v1/guest/research"
    example=p10.get(base+"/benchmark").json()["items"][0]
    request=dict(sire=example["Sire_ID"],dam=example["Dam_ID"],mode="synthetic")
    result=p10.post(base+"/assessment",json=request).json()
    explanation=result["model"]["explanation"]
    assert explanation["baseline"]+sum(explanation["contributions"].values())==pytest.approx(explanation["probability"])
    assert result["pedigree"]["coi"]==result["pedigree"]["kinship"]
    assert result["pedigree"]["additive"]==2*result["pedigree"]["coi"]
    for lang in ("ar","en"):
        data=p10.post(base+"/reports/breeding?language="+lang,json=request).json()
        assert base64.b64decode(data["base64"]).startswith(b"%PDF-")
    pair={role:p10.get(base+"/horses?role="+role).json()["items"][0]["id"] for role in ("sire","dam")}
    data=p10.post(base+"/assessment",json=dict(pair,mode="real")).json()
    assert data["pedigree"]["coi"] is None
    assert data["model"]["status"]=="ABSTAIN"
    assert all(r["affected"] is None for r in data["population_scenarios"].values())
