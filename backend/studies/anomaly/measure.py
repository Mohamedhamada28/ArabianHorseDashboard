"""Score frozen rankings only after source review. No model fitting here."""
import sys,csv,json,hashlib
from pathlib import Path
from collections import Counter
from .validation import BUDGETS,uid,write

def evaluate(dest):
    def read(n):return json.loads((dest/(n+'.json')).read_text(encoding='utf8'))
    conf=read('config')
    assert conf['panel_hash']==hashlib.sha256((dest/'blind.json').read_bytes()).hexdigest()
    scores=read('scores')
    dates=read('splits')
    panel=read('blind')
    with Path(__file__).with_name('adjudication.csv').open(encoding='utf8') as f:
        decisions={r['id']:r['outcome'] for r in csv.DictReader(f)}
    assert set(decisions)==set(panel)=={u for u,s in scores.items() if s['fold']==0}
    def summary(ids):
        positives=[u for u in ids if decisions[u]=='confirmed anomaly']
        fp=sum(decisions[u]=='confirmed normal' for u in ids)
        h=len(positives)
        k=len(ids)
        return dict(h=h,normal=fp,unresolved=k-h-fp,coverage=(h+fp)/k,lower=h/k,
                    upper=1-fp/k,additional=[u for u in positives if not scores[u]['flags']],
                    reviews=k/h if h else None)
    table={}
    for m in scores[next(iter(panel))]['independent']:
        order=sorted(panel,key=lambda u:scores[u]['independent'][m])
        table[m]={}
        for k in BUDGETS:
            stats=summary(order[:k])
            cutoff=scores[order[k-1]]['score'][m]
            tied=[u for u in order if scores[u]['score'][m]==cutoff]
            stats.update(tie=len(tied),slots=len(set(tied)&set(order[:k])))
            table[m][k]=stats
    caseids=sorted(u for u in panel if decisions[u]=='confirmed anomaly')
    res=dict(panel=len(panel),total=len(scores),table=table,labels=summary(list(panel)),
        control=summary(conf['controls']),rules=sum(bool(scores[u]['flags']) for u in panel),
        overall=conf['rule_count'],cases={u:scores[u]['independent'] for u in caseids},
        costs={k:sum(d['times'][k] for d in dates) for k in dates[0]['times']},
        examples=[dict(id=u,score=scores[u]['score']['knn'],factors=scores[u]['contributions'])
            for u in sorted(panel,key=lambda u:scores[u]['independent']['knn'])[:3]])
    write(dest/'results.json',res)
    return res

if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]))))
