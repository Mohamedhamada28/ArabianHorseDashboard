"""Exploratory agreement with P7 public selections, not identity accuracy."""
import re
from math import log1p
from pathlib import Path

import pytest


def compare(rows):
    from sklearn.linear_model import LogisticRegression
    from sklearn.tree import DecisionTreeClassifier

    groups = []
    for row in rows:
        if row["P7_Status"] != "PUBLIC_SOURCE_PARENT_SELECTION" or not row["P7_Source"]:
            continue
        # Counts in the archived pre-patch evidence only. No dispositions,
        # candidate order, names, patched graphs or IDs as model inputs.
        counts = {u:int(n) for u,n in re.findall(r"(ANC-\d+):(\d+):",row["Evidence"])}
        target = row["P7_Selection"]
        assert target in counts and len(counts) >= 2
        groups.append(({row["Entity_ID"], *counts}, [
            ([log1p(n), n/sum(counts.values())], int(u == target))
            for u,n in sorted(counts.items())
        ]))
    results = []
    for ids, test in groups:
        held = ids.copy()
        while True:
            prev = len(held)
            for related, _ in groups:
                if held & related:
                    held.update(related)
            if len(held) == prev:
                break
        train = [item for keys,items in groups if not held & keys for item in items]
        x,y = zip(*train)
        features,labels = zip(*test)
        scores = {"frequency":[v[1] for v in features]}
        for name,model in [("logistic",LogisticRegression()),
                           ("tree",DecisionTreeClassifier(max_depth=2,random_state=0))]:
            scores[name] = list(model.fit(x,y).predict_proba(features)[:,1])
        results.append({k:int(v.count(max(v))==1 and labels[v.index(max(v))])
                        for k,v in scores.items()})
    return {k:sum(row[k] for row in results) for k in results[0]}, len(results)


def test_archived_selections():
    path = Path(__file__).resolve().parents[2]/"data/private-files/Arabian_Horse_P10_Final_Academic_Dataset.xlsx"
    if not path.exists():
        pytest.skip("Requires private P10 workbook")
    import openpyxl
    book = openpyxl.load_workbook(path,read_only=True,data_only=True)
    it = book["Review_Disposition"].values
    keys = next(it)
    scores,n = compare([dict(zip(keys,row)) for row in it])
    book.close()
    print(scores,n)
    assert n == 16
