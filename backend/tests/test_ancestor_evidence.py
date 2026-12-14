from types import SimpleNamespace
from app.research.global_identity import IdentityIndex
from app.research.ancestor_evidence import evaluate


def test_documentary_projection():
    d = SimpleNamespace(graphs={h:{h:["ANC-1",None],"ANC-1":[None,None]} for h in "ab"},
                        reference={h:{"Status":"PROVISIONAL_4GEN"} for h in "ab"},
                        horses={h:{} for h in "ab"}, reviews={},
                        slots={h:{"S":{"Ancestor_ID":"ANC-1","Ancestor_Name":"Common"}} for h in "ab"})
    idx = IdentityIndex(d)
    idx.documented = {(h,"ANC-1"):"EAHS 7" for h in "ab"}
    result = idx.pair("a","b")
    assert result["paths"][0]["ancestor"] == "documented:EAHS 7:ANC-1"
    assert result["coi"] == result["tabular"] == .125
    idx = IdentityIndex(d)
    idx.documented = {("a","ANC-1"):"EAHS 7",("b","ANC-1"):"EAHS 8"}
    assert idx.pair("a","b")["coi"] is None


def test_review_holdout():
    rows = {(h,"S"):(h,h,None,True) for h in range(10)}
    rows[10,"S"] = (0,"0",None,True)
    rows[0,"SS"] = (1,"1",None,True)
    rows[10,"SS"] = (2,"2",None,True)
    patches = [dict(Ancestor_ID=0,Source_URL="a",Corroboration_URL="b",
                    Evidence="PUBLIC_SOURCE_PARENT_SELECTION")]
    scores, stats = evaluate(rows,patches)
    assert stats["reference"] == 7 and stats["reviewed"] == 1
    assert stats["rule_hits"] == 1 and scores[0]>0
