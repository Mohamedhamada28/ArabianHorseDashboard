from types import SimpleNamespace

from app.research.global_identity import IdentityIndex, partner_order, outliers


def example():
    return SimpleNamespace(
        graphs={h: {h: ["ANC-1", None], "ANC-1": [None,None]} for h in "ab"},
        slots={h: {"S": {"Ancestor_ID":"ANC-1", "Ancestor_Name":" Example " if h=="a" else "EXAMPLE"}} for h in "ab"},
        horses={h: {"Registry":"R", "Registration":h} for h in "ab"},
        reference={h: {"Status":"PROVISIONAL_4GEN"} for h in "ab"},
        reviews={},
    )


def test_shared_parent():
    index = IdentityIndex(example())
    result = index.pair("a","b")
    assert result["status"] == "Conditional"
    assert result["coi"] == result["tabular"] == result["kinship"] == .125
    assert result["additive"] == .25


def test_abstain():
    d = example()
    d.horses["b"]["Registration"] = "a"
    assert IdentityIndex(d).pair("a","b")["coi"] is None
    d = example()
    d.slots["b"]["S"]["Ancestor_Name"] = "Other"
    assert IdentityIndex(d).pair("a","b")["coi"] is None
    d = example()
    d.reviews["ANC-1"] = [{"Final_disposition":"OPEN_SOURCE_VERIFICATION"}]
    assert IdentityIndex(d).pair("a","b")["coi"] is None


def test_sort():
    rows = [dict(id=i, offspring_coi=f, completeness=c, clinical_count=k, reported_count=0)
            for i,(f,c,k) in enumerate([(None,100,4),(.2,100,3),(0,90,0),(.2,100,4),(.2,95,4)])]
    assert [r["id"] for r in sorted(rows,key=partner_order)] == [2,3,1,4,0]


def test_rare_pattern():
    scores = outliers({i:(int(i==6),) for i in range(7)})
    assert scores[6] > scores[0] == 0
