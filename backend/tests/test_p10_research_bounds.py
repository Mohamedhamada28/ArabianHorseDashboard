"""Dependency-free checks of conditional Mendelian bounds and identity review."""
import itertools
import random

import pytest

from app.research.identity_candidates import identity_candidates
from app.research.p10_genetics import offspring_scenario
from app.research.science import inheritance


@pytest.mark.parametrize("sire,dam", itertools.product(range(3), repeat=2))
def test_known_dosages_collapse_bounds(sire, dam):
    one_hot = lambda d: tuple(float(i == d) for i in range(3))
    result = offspring_scenario(one_hot(sire), one_hot(dam))
    assert result["affected"] is None  # no implicit point estimate
    for name in ("clear", "carrier", "affected"):
        value = inheritance(sire, dam)[name]
        assert result["bounds"][name] == pytest.approx([value, value])


def test_dependence_changes_bounds():
    # Both parental marginals: 50% clear, 50% affected, no carriers.
    # Coupling like with like gives 50% affected; opposite pairing gives 0%.
    result = offspring_scenario((.5, 0, .5), (.5, 0, .5))
    assert result["bounds"] == {"clear": [0, .5], "carrier": [0, 1], "affected": [0, .5]}
    point = offspring_scenario((.5, 0, .5), (.5, 0, .5), assume_independence=True)
    assert (point["clear"], point["carrier"], point["affected"]) == pytest.approx((.25, .5, .25))
    assert "Independent" in point["assumption"]


def test_missing_invalid_and_extreme_marginals():
    assert "bounds" not in offspring_scenario(None, (1, 0, 0))
    for invalid in ((.4,.4,.4), (-.1,.6,.5), (float('nan'),0,1), (0,1)):
        with pytest.raises(ValueError):
            offspring_scenario(invalid, (1,0,0))
    assert offspring_scenario((1,0,0),(0,0,1))["bounds"]["carrier"] == [1,1]


def test_independent_scenario_inside_bounds_and_symmetric():
    rng = random.Random(417)
    for _ in range(300):
        def marginal():
            values = [rng.random() for _ in range(3)]
            return [x / sum(values) for x in values]
        a, b = marginal(), marginal()
        x = offspring_scenario(a, b, assume_independence=True)
        y = offspring_scenario(b, a)
        assert sum(x[k] for k in ("clear","carrier","affected")) == pytest.approx(1)
        for k, (lo, hi) in x["bounds"].items():
            assert 0 <= lo <= hi <= 1
            assert lo - 1e-12 <= x[k] <= hi + 1e-12
            assert y["bounds"][k] == pytest.approx([lo,hi])


def test_identity_candidates_never_merge_graphs_or_names():
    left = {"s": ["A", "B"], "A": [None,None], "B": [None,None]}
    right = {"d": ["A", "C"], "A": [None,None], "C": [None,None]}
    slots_l = {"S": {"P1_Analysis_Ancestor_ID":"A","Ancestor_Name":"Same ID"}, "D": {"P1_Analysis_Ancestor_ID":"B","Ancestor_Name":"Same name"}}
    slots_r = {"S": {"P1_Analysis_Ancestor_ID":"A","Ancestor_Name":"Same ID"}, "D": {"P1_Analysis_Ancestor_ID":"C","Ancestor_Name":"Same name"}}
    rows = identity_candidates(left, right, slots_l, slots_r)
    assert rows == [{"candidate_id":"A","names":["Same ID"],"sire_positions":["S"],"dam_positions":["S"],"status":"UNVERIFIED_CROSS_ROOT_CANDIDATE"}]
    assert left["s"] == ["A","B"] and right["d"] == ["A","C"]


def test_guest_assessment_keeps_clinical_unknown_and_exposes_research_bounds(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.research import api
    from app.research.science import CONDITIONS

    class Candidate:
        version = "test-p10"
        horses = {"s": {}, "d": {}}
        clinical = {(h, c): "UNKNOWN" for h in ("s", "d") for c in CONDITIONS}
        conditions = {c: {"Variant_Detail": "test variant", "P3_Reference_Source": "https://example.invalid"} for c in CONDITIONS}
        scenarios = {h: {c: {"P_Clear": .5, "P_Carrier": 0., "P_Affected": .5, "Scenario_Type": "PRIOR_ONLY_SCENARIO", "Founder_q": .5, "Graph_Status": "TEST"} for c in CONDITIONS} for h in ("s", "d")}
        def prospective(self, sire, dam):
            return {"sire":{"id":sire,"name":"Sire"},"dam":{"id":dam,"name":"Dam"},"shared":[],"coi":None,"kinship":None,"additive":None,"paths":[],"status":"Insufficient Data","assumptions":"No approved identity mapping.","completeness":[100,100]}

    monkeypatch.setattr(api, "dataset", lambda: Candidate())
    client = TestClient(app)
    endpoint = "/api/v1/guest/research/assessment"
    payload = {"sire":"s","dam":"d","mode":"real"}
    resp = client.post(endpoint, json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["clinical_risk"] == "UNKNOWN" and data["model"]["status"] == "ABSTAIN"
    assert data["pedigree"]["coi"] is None and data["diseases"]["CA"]["affected"] is None
    assert data["population_scenarios"]["CA"]["bounds"]["affected"] == [0,.5]
    assert data["population_scenarios"]["CA"]["affected"] is None
    assert data["population_scenarios"]["CA"]["parent_evidence"]["sire"]["clinical_status"] == "UNKNOWN"
    data = client.post(endpoint, json=dict(payload, assume_independent_genotypes=True)).json()
    assert data["population_scenarios"]["CA"]["affected"] == .25
    assert data["clinical_risk"] == "UNKNOWN" and data["model"]["status"] == "ABSTAIN"
