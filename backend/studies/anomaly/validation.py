"""P5 only, no label file is opened during fitting. Run from backend."""
from .benchmark import extract, archive
from pathlib import Path
import time, csv, json, re, sys, hashlib, joblib, sklearn
from collections import defaultdict, Counter
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.svm import OneClassSVM
from threadpoolctl import threadpool_limits
import openpyxl

SEED='AH-independent-v3'
BUDGETS=(10,25,50,100)
def uid(x):
    return int(hashlib.sha256((SEED+'/'+x).encode()).hexdigest(),16)

def write(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,ensure_ascii=False,indent=1),encoding='utf8')

def prepare():
    book=openpyxl.load_workbook(archive(),read_only=True,data_only=True)
    # Only the original registry's entity and issue TYPE enter the comparator.
    # No decisions or selected internal IDs enter the risk features.
    queue=[(r[0],r[2]) for r in book['P1_Review_Queue'].iter_rows(min_row=2,values_only=True)]
    raw=list(book['Pedigree'].iter_rows(min_row=2,values_only=True))
    horses=list(book['Horses'].iter_rows(min_row=2,values_only=True))
    book.close()
    rows,info=extract(raw,horses,source_only=True)
    assert len(info)==6031 and len(rows)==47537
    issues=defaultdict(set)
    for u,t in queue:
        if u in info: issues[u].add(t)
    family={u:{u}|r['links'] for u,r in info.items()}
    claims=defaultdict(list)
    for (h,p),(u,n,reg,official) in rows.items():
        if (h,p[:-1]) in rows:
            kid=rows[h,p[:-1]][0]
            family[u].add(kid)
        else: kid=h if len(p)==1 else None
        claims[u].append([h,p,kid,reg])
    # Family masks cover direct relationships, parents shared across roots, and
    # possible equivalent identifiers through alternate spellings or registrations.
    masks={}
    for u,r in info.items():
        c=claims[u]
        f=r['features']
        f['external_missing']=sum(not row[3] for row in c)/len(c)
        f['missing_side']=sum(not s for s in r['parents'])
        f['depth_variation']=len(set(len(row[1]) for row in c))
        f['branch_variation']=len(set(row[1][0] for row in c))
        f['year_observed']=int(bool(r['years']))
        f['parent_concentration']=max((sum((n/sum(s.values()))**2 for n in s.values())
                                       for s in r['parents'] if s),default=0)
        masks[u]=dict(tree=r['roots'],family=family[u],registration=set(r['nums']),
                      alias={re.sub(r'\W','',n) for n in r['raw_names']}-{''})
        if r['rule']: issues[u].add('explicit')
        for k in ('registration_excess','reused_registration','birth_year_conflict',
                  'sex_conflict','repeated_path','both_roles_as_parent'):
            if f[k]: issues[u].add(k)
    return info,claims,masks,issues,queue

def pool(keys,masks):
    return {k:set().union(*(masks[u][k] for u in keys)) for k in ('tree','family','registration','alias')}

def partition(i,info,masks):
    test=sorted(u for u in info if uid(u)%20==i)
    reserved=pool(test,masks)
    train=sorted(u for u in info if uid(u)%20!=0 and
                 all(not masks[u][k].intersection(reserved[k]) for k in reserved))
    assert len(train)>20
    used=pool(train,masks)
    overlap={k:len(used[k]&reserved[k]) for k in used}
    overlap['identity']=len(set(test)&set(train))
    assert not any(overlap.values())
    return train,test,overlap

def variants(cols):
    context=['tree_log','children_log','parent_coverage','external_missing','missing_side',
             'repeated_positions','depth_variation','branch_variation','parent_concentration']
    return {'full':cols,'context':context,
            'no_frequency':[x for x in cols if x not in ('tree_log','children_log','repeated_positions')],
            'no_registry':[x for x in cols if x not in ('registration_excess','reused_registration',
                    'sex_conflict','birth_year_conflict','year_observed','external_missing','alias_excess','names')]}

def fit(train,test,info,cols,all_models=True):
    def features(keys):
        return np.asarray([[info[u]['features'][k] for k in cols] for u in keys],float)
    original=features(train)
    scale=StandardScaler().fit(original)
    assert scale.n_samples_seen_==len(train) and np.allclose(scale.mean_,original.mean(axis=0))
    x=scale.transform(original)
    y=scale.transform(features(test))
    models={'knn':NearestNeighbors(n_neighbors=5,algorithm='brute')}
    if all_models:
        models.update(iforest=IsolationForest(n_estimators=300,random_state=42,n_jobs=1),
                      lof=LocalOutlierFactor(n_neighbors=20,novelty=True,algorithm='brute'),
                      ocsvm=OneClassSVM(nu=.05,gamma='scale'))
    secs={}
    scores={}
    for k,model in models.items():
        t=time.perf_counter()
        model.fit(x)
        if k=='knn':
            d,idx=model.kneighbors(y)
            scores[k]=d.mean(axis=1)
        else:
            scores[k]=-model.score_samples(y)
        secs[k]=time.perf_counter()-t
        assert np.isfinite(scores[k]).all()
    factors=(((y[:,None,:]-x[idx])**2)/np.where(d>1e-7,d,np.inf)[:,:,None]).mean(axis=1)
    assert np.allclose(factors.sum(axis=1),scores['knn'],atol=1e-6)
    return scores,{'scaler':scale,'models':models,'cols':cols,'train':train},secs,factors

def run(dest):
    dest.mkdir(parents=True,exist_ok=False)
    info,claims,masks,issues,queue=prepare()
    cols=list(next(iter(info.values()))['features'])
    settings=variants(cols)
    output={}
    audits=[]
    for i in range(20):
        train,test,overlap=partition(i,info,masks)
        vals,model,times,factors=fit(train,test,info,cols)
        vals['rules']=np.array([int(bool(issues[u])) for u in test])
        vals['frequency']=np.array([1/len(info[u]['roots']) for u in test])
        # All explicit alerts first, ordered exactly as the baseline. No suppression.
        vals['hybrid']=np.where(vals['rules']==1,2,vals['knn']/(1+vals['knn']))
        for k,v in settings.items():
            if k!='full':
                score,aux,_,_=fit(train,test,info,v,False)
                vals[k]=score['knn']
                if i==0: joblib.dump(aux,dest/(k+'.joblib'),compress=3)
        joblib.dump(model,dest/f'fold{i}.joblib',compress=3)
        for j,u in enumerate(test):
            assert u not in output
            output[u]=dict(fold=i,score={k:float(z[j]) for k,z in vals.items()},
                           contributions={k:float(z) for k,z in zip(cols,factors[j]) if z>1e-9},
                           flags=sorted(issues[u]))
        audits.append(dict(fold=i,reference=len(train),test=len(test),overlap=overlap,
                           times=times,scale_rows=int(model['scaler'].n_samples_seen_)))
        print(i,len(train),len(test),flush=True)
    assert len(output)==6031
    for group,ids in [('all',list(output)),('independent',[u for u in output if output[u]['fold']==0])]:
        for k in vals:
            order=sorted(ids,key=lambda u:(-output[u]['score'][k],uid('tie/'+u)))
            for j,u in enumerate(order,1): output[u].setdefault(group,{})[k]=j
    # The whole independent fold is frozen, including random controls.
    held=[u for u in output if output[u]['fold']==0]
    controls=sorted(held,key=lambda u:uid('random/'+u))[:40]
    panel=sorted(held,key=lambda u:uid('blind/'+u))
    blind={u:dict(names=info[u]['raw_names'],regs=info[u]['nums'],roles=info[u]['roles'],
              parents=[[info[v]['raw_names'][0] for v in side] for side in info[u]['parents']],
              child=sorted({info[r[2]]['raw_names'][0] for r in claims[u] if r[2] in info})[:5],
              samples=sorted(claims[u])[:3]) for u in panel}
    write(dest/'blind.json',blind)
    write(dest/'scores.json',output)
    write(dest/'splits.json',audits)
    write(dest/'config.json',dict(seed=SEED,sklearn=sklearn.__version__,numpy=np.__version__,
        controls=controls,budgets=BUDGETS,features=settings,queue=dict(Counter(t for u,t in queue)),
        rule_count=sum(bool(issues[u]) for u in info),independent=len(panel),
        known_years=sum(bool(r['years']) for r in info.values()),
        panel_hash=hashlib.sha256((dest/'blind.json').read_bytes()).hexdigest()))
    with (dest/'all.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','fold','baseline flags',*vals,*['rank_'+k for k in vals]])
        for u,z in sorted(output.items()):
            w.writerow([u,z['fold'],'|'.join(z['flags']),*z['score'].values(),*z['all'].values()])

if __name__=='__main__':
    with threadpool_limits(limits=1):
        run(Path(sys.argv[1]))
