import functools
import json
import operator

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.main import app
from app.models import Role, User
from app.research.dataset import dataset, local_graph
from app.research.science import (
    CONDITIONS,
    FEATURE_NAMES,
    coefficient,
    features,
    inheritance,
    screening,
)
from app.research.training import evaluation, infer, training_arrays


@pytest.mark.parametrize(
    "a,b,f",
    [
        ("A", "B", 0),
        ("K", "L", 0.0625),
        ("C", "E", 0.125),
        ("C", "D", 0.25),
        ("A", "C", 0.25),
    ],
)
def test_reference_pedigrees(a, b, f):
    g = {p: (None, None) for p in "ABXYZ"}
    g.update(
        C=("A", "B"), D=("A", "B"), E=("A", "X"), K=("C", "Y"), L=("Z", "D"), F=(a, b)
    )
    val = coefficient("F", g)
    assert val["coi"] == val["tabular"] == f


def test_cycles_and_unknowns():
    with pytest.raises(ValueError, match="Cycle"):
        coefficient("X", {"X": ("Y", None), "Y": ("X", None)})
    assert inheritance(None, 0)["affected"] is None
    assert infer(None, {c: (1, 1) for c in CONDITIONS})["status"] == "ABSTAIN"


@pytest.mark.parametrize("code", CONDITIONS)
@pytest.mark.parametrize("sire", [0, 1, 2])
@pytest.mark.parametrize("dam", [0, 1, 2])
def test_all_variant_crosses(code, sire, dam):
    result = inheritance(sire, dam)
    square = functools.reduce(operator.iadd, result["square"], [])
    for n, key in enumerate(("clear", "carrier", "affected")):
        assert result[key] == square.count(n) / 4
    assert sum(result[k] for k in ("clear", "carrier", "affected")) == 1
    if sire == dam == 1:
        assert result["affected"] == 0.25


@pytest.fixture(scope="module")
def live():
    # These frozen assertions document P5, including its distinct four blocked IDs.
    from app.config import get_settings
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(get_settings(),"research_release","P5")
        yield dataset()


def test_production_source_and_all_reference_pedigrees(live):
    assert len(live.horses) == 1639 and len(live.sim) == 2160
    assert set(live.horses).isdisjoint(live.sim)
    assert len(live.clinical) == 6556 and set(live.clinical.values()) == {"UNKNOWN"}
    assert sum(map(len, live.reviews.values())) == 387
    assert len(live.conditions) == 4 and "OAAM1" in live.conditions
    assert len(live.alias) == len(set(live.alias.values()))
    missing = set()
    for h in live.horses:
        r = live.individual(h)
        if r["coi"] is None:
            missing.add(h)
        else:
            assert abs(r["coi"] - r["reference"]) <= 1e-10
    assert missing == {"AHF-00328", "AHF-00382", "AHF-00396", "AHF-00427"}
    assert {r["Scenario_ID"] for r in live.disputes} == {
        "COI-0047",
        "COI-0077",
        "COI-0078",
    }
    for h in live.horses:
        _, seen = local_graph(h, live.slots[h])
        assert all(len(pos) <= 4 for pos in seen)
        assert all(
            live.slots[h][pos]["P1_Graph_Status"]
            != "REVIEW_EXCLUDED_FROM_APPROVED_GRAPH"
            for pos in seen
            if pos
        )


def test_benchmark_and_model(live):
    x, y, g = training_arrays(live)
    assert x.shape == (1200, len(FEATURE_NAMES)) and len(set(g)) == 30
    assert not any(
        t in f.lower()
        for f in FEATURE_NAMES
        for t in ("_id", "risk", "fold", "prediction")
    )
    ev = evaluation()
    assert (
        ev
        and len(ev["folds"]) == 5
        and sum(f["validation"] for f in ev["folds"]) == len(y)
    )
    for f in ev["folds"]:
        assert set(f["train_groups"]).isdisjoint(f["validation_groups"])
    r = next(iter(live.benchmark.values()))
    doses = {c: [r["Sire_" + c], r["Dam_" + c]] for c in CONDITIONS}
    assert features(r["Offspring_COI"], doses) == list(x[0])
    result = infer(r["Offspring_COI"], doses)
    assert result["label"] in {"LOW", "MEDIUM", "HIGH"}
    assert result["agreement"] == (
        result["label"] == screening(r["Offspring_COI"], doses)
    )


def test_active_api_surface_and_evidence(live):
    client = TestClient(app)
    assert client.get("/api/v1/research/summary").status_code == 401
    assert client.get("/api/v1/datasets/overview").status_code == 404
    user = User(roles=[Role(code="super_admin")])
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        prefix = "/api/v1/research"
        assert client.get(prefix + "/summary").json()["verified_genotypes"] == 0
        a = client.get(prefix + "/horses?q=27115").json()["items"][0]
        p = client.get(prefix + "/horses/" + a["id"]).json()
        assert len(p["positions"]) == 30
        assert client.get(prefix + "/horses/unknown").status_code == 404
        r = next(iter(live.benchmark.values()))
        pair = {"sire": r["Sire_ID"], "dam": r["Dam_ID"], "mode": "synthetic"}
        report = client.post(prefix + "/assessment", json=pair).json()
        assert report["pedigree"]["kinship"] == r["Offspring_COI"]
        assert report["clinical_risk"] == "UNKNOWN" and report["model"]["label"] in (
            "LOW",
            "MEDIUM",
            "HIGH",
        )
        assert json.loads(json.dumps(report)) == report
        assert (
            client.post(
                prefix + "/assessment", json={**pair, "dam": pair["sire"]}
            ).status_code
            == 422
        )
        assert (
            client.post(
                prefix + "/assessment", json={**pair, "mode": "real"}
            ).status_code
            == 404
        )
        assert (
            client.post(
                prefix + "/genetics", json={"condition": "OAAM1", "sire": 1, "dam": 1}
            ).json()["affected"]
            == 0.25
        )
        assert (
            client.post(
                prefix + "/genetics", json={"condition": "OAAM", "sire": 1, "dam": 1}
            ).status_code
            == 422
        )
        assert (
            client.post(
                prefix + "/assessment", json={**pair, "dosages": {"CA": [0, 1]}}
            ).status_code
            == 422
        )
    finally:
        app.dependency_overrides.pop(get_current_user)


def test_override_cannot_change_scientific_report(monkeypatch, live):
    from app.research import api

    row = next(iter(live.benchmark.values()))
    opposite = "HIGH" if row["Combined_Demo_Risk"] == "LOW" else "LOW"
    monkeypatch.setattr(
        api, "infer", lambda *args: {"label": opposite, "agreement": False}
    )
    result = api.assessment(
        api.Mating(sire=row["Sire_ID"], dam=row["Dam_ID"], mode="synthetic")
    )
    assert result["model"]["agreement"] is False
    assert result["screening"] == row["Combined_Demo_Risk"]
    assert result["pedigree"]["coi"] == row["Offspring_COI"]


def test_paths_include_inbred_common_ancestor():
    pedigree = {
        "A": (None, None),
        "B": (None, None),
        "C": ("A", "B"),
        "D": ("A", "B"),
        "E": ("C", "D"),
        "X": (None, None),
        "Y": (None, None),
        "S": ("E", "X"),
        "M": ("E", "Y"),
        "F": ("S", "M"),
    }
    result = coefficient("F", pedigree)
    assert result["coi"] == result["tabular"] == 0.15625
    assert len(result["paths"]) == 1 and result["paths"][0]["ancestral_f"] == 0.25


def test_review_and_permissions(live):
    client = TestClient(app)
    app.dependency_overrides[get_current_user] = lambda: User(
        roles=[Role(code="horse_owner")]
    )
    try:
        assert client.get("/api/v1/research/summary").status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user)
    assert all(
        live.individual(uid)["coi"] is None
        for uid in ("AHF-00328", "AHF-00382", "AHF-00396", "AHF-00427")
    )
