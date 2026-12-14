"""Integration checks against P5. No outcome file is used for the fit."""
import json
import os
from pathlib import Path

import joblib
import numpy as np
import pytest
from studies.anomaly import validation as v
from studies.anomaly.benchmark import extract

@pytest.fixture(scope="module")
def frozen():
    path=os.getenv("ANOMALY_ARTIFACTS")
    if not path:
        pytest.skip("set ANOMALY_ARTIFACTS to the frozen run")
    dest=Path(path)
    return dest,v.prepare(),json.loads((dest/'scores.json').read_text())

def test_no_derived_feature_inputs():
    row=['root','horse','name','sire',1,'a','S','19','Verified - EAHS','https://eahs.ae/',
         'P7','corrected','status','flags','ORIGINAL_SOURCE_UNMODIFIED']
    bad=row.copy()
    bad[8]='Unknown'
    bad[10:14]=['different','unrelated','label','verified']
    derived=bad.copy()
    derived[14]='DERIVED_FROM_OTHER_ROWS'
    derived[5]='leak'
    assert extract([row],[],source_only=True)==extract([bad,derived],[],source_only=True)

def test_disjoint_identities_trees_and_families(frozen):
    dest,(info,_,masks,_,_),scores=frozen
    seen=set()
    for i in range(20):
        train,test,_=v.partition(i,info,masks)
        assert not seen.intersection(test)
        seen.update(test)
        assert not set(train).intersection(test)
        assert all(v.uid(u)%20!=0 for u in train)
        for field in ['family','tree','alias','registration']:
            a=set().union(*(masks[u][field] for u in train))
            assert not any(a.intersection(masks[u][field]) for u in test)
    assert seen==set(info)==set(scores) and len(seen)==6031

def test_development_scalers_and_replay(frozen):
    dest,(info,_,masks,_,_),scores=frozen
    with v.threadpool_limits(limits=1):
        for i in range(20):
            train,test,_=v.partition(i,info,masks)
            pack=joblib.load(dest/f'fold{i}.joblib')
            assert pack['train']==train
            matrix=lambda ids:np.array([[info[u]['features'][k] for k in pack['cols']] for u in ids])
            scaler=pack['scaler']
            assert len(train)==scaler.n_samples_seen_
            np.testing.assert_allclose(scaler.mean_,matrix(train).mean(axis=0))
            np.testing.assert_allclose(scaler.var_,matrix(train).var(axis=0))
            x=scaler.transform(matrix(test))
            for k,m in pack['models'].items():
                s=m.kneighbors(x)[0].mean(axis=1) if k=='knn' else -m.score_samples(x)
                np.testing.assert_allclose(s,[scores[u]['score'][k] for u in test],atol=1e-7)

def test_baseline_and_hybrid(frozen):
    _,(info,_,masks,issues,queue),scores=frozen
    assert len(queue)==387
    assert sum(t=='REGISTRATION_NUMBER_CONFLICT' for u,t in queue)==8
    for u,t in queue:
        if u in info:assert scores[u]['score']['rules']==1
    for u,s in scores.items():
        assert bool(s['flags'])==bool(issues[u])
        assert s['score']['knn']==pytest.approx(sum(s['contributions'].values()),abs=1e-6)
        if s['flags']:assert s['all']['hybrid']==s['all']['rules']
    assert scores['ANC-00086']['flags']

def test_outcome_boundaries(frozen):
    from studies.anomaly.measure import evaluate
    result=evaluate(frozen[0])
    assert result['panel']==317
    for table in result['table'].values():
        for k,r in table.items():
            assert r['normal']+r['unresolved']+r['h']==k
            assert r['upper']-r['lower']==pytest.approx(r['unresolved']/k)
