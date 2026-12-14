"""Offline comparison for the pinned ArabianHorse P5 archive. No database writes."""
import csv
import json
import re
from collections import defaultdict, Counter
from hashlib import sha256
from math import log1p
from pathlib import Path

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from app.research.ancestor_evidence import archive, evaluate, norm


def digest(u):
    return int(sha256(('horse-blind-v1/' + u).encode()).hexdigest(), 16)


def extract(raw, horses, *, source_only=False):
    rows = {}
    for r in raw:
        h, _, name, _, _, u, pos, reg, status, source = r[:10]
        if not u or not pos or not name or r[14] != 'ORIGINAL_SOURCE_UNMODIFIED':
            continue
        # The historical replay preserves the old filter. Final validation uses
        # only the raw registration and source namespace, ignoring status.
        official = str(source).startswith('https://eahs.ae/') and (
            source_only or str(status).startswith('Verified - EAHS')
        )
        num = str(reg).strip()
        rows[h, pos] = u, name, num if official and re.fullmatch('[0-9]+', num) else '', official
    by, reg_ids, subjects = (defaultdict(set) for _ in range(3))
    for h, _, _, num, registry, sex, _, year, *_ in horses:
        if str(registry).startswith('EAHS') and str(num).isdigit():
            subjects[str(num)].add((h, sex, year))
    for key, (u, name, num, _) in rows.items():
        by[u].add(key)
        if num:
            reg_ids[num].add(u)
    info = {}
    for u, keys in sorted(by.items()):
        roots = {h for h, _ in keys}
        roles = {p[-1] for _, p in keys}
        names = {norm(rows[k][1]) for k in keys}
        nums = {rows[k][2] for k in keys} - {''}
        sides = [Counter(rows[h,p+s][0] for h,p in keys if (h,p+s) in rows) for s in 'SD']
        links = set().union(*sides)
        kids = {rows[h,p[:-1]][0] for h,p in keys if (h,p[:-1]) in rows}
        repeat = any((h,p[:i]) in rows and rows[h,p[:i]][0] == u
                     for h,p in keys for i in range(1,len(p)))
        root_matches = {r for n in nums for r in subjects.get(n, ())}
        years = {int(y) for _,_,y in root_matches if str(y).isdigit()}
        # Registry collisions are signals only. No assertion that two horses are the same.
        features = dict(
            tree_log=log1p(len(roots)), names=len(names), roles=len(roles),
            sire_log=log1p(len(sides[0])), dam_log=log1p(len(sides[1])),
            alias_excess=len({re.sub(r'\W','',z) for z in names})-1,
            registration_excess=max(len(nums)-1,0),
            reused_registration=int(any(len(reg_ids[n])>1 for n in nums)),
            sex_conflict=int(any((sex=='Stallion' and 'D' in roles) or
                                 (sex=='Mare' and 'S' in roles) for _,sex,_ in root_matches)),
            birth_year_conflict=int(len(years)>1),
            children_log=log1p(len(kids)), repeated_path=int(repeat),
            both_roles_as_parent=int(bool(set(sides[0]) & set(sides[1]))),
            repeated_positions=log1p(len(keys)-len(roots)),
            minority_share=max((1-max(c.values())/sum(c.values()) for c in sides if c),default=0),
            minimum_support=min((n/sum(c.values()) for c in sides for n in c.values()),default=0),
            parent_coverage=sum(map(sum,(c.values() for c in sides)))/(2*len(keys)))
        info[u] = dict(roots=roots, links=links, years=years, features=features,
                       raw_names=sorted(names), nums=sorted(nums), roles=''.join(sorted(roles)),
                       parents=[dict(sorted(c.items())) for c in sides],
                       rule=int(len(names)>1 or len(roles)>1 or any(len(c)>1 for c in sides)))
    return rows, info


def split(info):
    # Identity sampling is independent of scores and dispositions. Purge shared trees,
    # direct parent/offspring, sibling and shared numeric EAHS keys.
    test = {u for u in info if digest(u)%20 == 0}
    def family(u):
        return {u} | info[u]['links']
    blocked = set().union(*(family(u) for u in test))
    trees = set().union(*(info[u]['roots'] for u in test))
    numbers = set().union(*(info[u]['nums'] for u in test))
    dev = {u for u,r in info.items() if not (r['roots'] & trees or family(u) & blocked
                                            or numbers.intersection(r['nums']))}
    return sorted(dev), sorted(test)


def fit(info):
    dev, test = split(info)
    if len(dev)<21:
        raise ValueError('insufficient reference population')
    def matrix(keys):
        return np.array([list(info[u]['features'].values()) for u in keys],dtype=float)
    # Consistent ordering for duplicate vectors. LOF uses novelty scoring on unseen rows.
    scale = StandardScaler().fit(matrix(dev))
    train, x = scale.transform(matrix(dev)), scale.transform(matrix(test))
    models = {
        'rules': np.array([info[u]['rule'] for u in test]),
        'frequency': np.array([1/len(info[u]['roots']) for u in test]),
        'knn': NearestNeighbors(n_neighbors=5).fit(train).kneighbors(x)[0].mean(axis=1),
        'iforest': -IsolationForest(n_estimators=300, random_state=42,
                                     n_jobs=1).fit(train).score_samples(x),
        'lof': -LocalOutlierFactor(n_neighbors=20, novelty=True).fit(train).score_samples(x),
        'ocsvm': -OneClassSVM(nu=.05, gamma='scale').fit(train).score_samples(x)}
    result = {}
    for method, scores in models.items():
        assert np.isfinite(scores).all()
        order = sorted(range(len(test)),key=lambda i:(-scores[i],digest(test[i])))
        for rank,i in enumerate(order,1):
            result.setdefault(test[i],{})[method] = (rank,float(scores[i]))
    return dev,test,result


def export(raw,horses,patches,folder):
    rows,info = extract(raw,horses)
    dev,test,ranks = fit(info)
    # Historical comparator only. No patches passed to extract, split, or fit.
    scores,stats = evaluate(rows,patches)
    # Recover the exact unrounded historical cutoff, including all ties.
    threshold = sorted(scores.values(), reverse=True)[stats['flagged']-1]
    flags = {u for u,s in scores.items() if s>=threshold}
    assert len(flags)==stats['flagged']
    assert sum(r['rule'] for r in info.values())==stats['rules']
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/'Identities.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','names','legacy_group','legacy_knn','split','trees','roles','numbers',
                    'root_years','sire_counts','dam_counts',*next(iter(info.values()))['features']])
        for u,r in info.items():
            group=('both' if r['rule'] else 'knn_only') if u in flags else ('rules_only' if r['rule'] else 'neither')
            w.writerow([u,' | '.join(r['raw_names']),group,scores[u],
                        'test' if u in test else 'dev' if u in dev else 'purged',
                        len(r['roots']),r['roles'],' '.join(r['nums']),json.dumps(sorted(map(str,r['years']))),
                        *map(json.dumps,r['parents']),*r['features'].values()])
    with (folder/'Ranks.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','method','rank','score'])
        for u in test:
            for m,(rank,score) in ranks[u].items():
                w.writerow([u,m,rank,score])
    with (folder/'Explanations.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','rule_inputs','largest_standardized_deviations','observed_root_years'])
        names=list(next(iter(info.values()))['features'])
        train=np.asarray([list(info[u]['features'].values()) for u in dev])
        scaler=StandardScaler().fit(train)
        for u in test:
            data=info[u]
            values=np.asarray([list(data['features'].values())])
            delta=scaler.transform(values)[0]
            triggers=[k for k,c in zip(('name','role','sire','dam'),
                      (len(data['raw_names']),len(data['roles']),*map(len,data['parents']))) if c>1]
            deviations={names[j]:round(float(delta[j]),4) for j in np.argsort(-abs(delta))[:3]}
            w.writerow([u,'|'.join(triggers),json.dumps(deviations),len(data['years'])])
    return stats,info,ranks


def run(patches,folder):
    import openpyxl
    book=openpyxl.load_workbook(archive(),read_only=True,data_only=True)
    try:
        return export(book['Pedigree'].iter_rows(min_row=2,values_only=True),
                      book['Horses'].iter_rows(min_row=2,values_only=True),patches,Path(folder))
    finally:
        book.close()

def review(ranks, decisions, folder):
    """Worst/best precision bounds, without imputing unobserved outcomes."""
    results = []
    for method in next(iter(ranks.values())):
        order = sorted(ranks, key=lambda u: ranks[u][method][0])
        for k in (5, 10, 20):
            top = order[:k]
            hits = {u for u in top if decisions.get(u) == 'confirmed anomaly'}
            normal = sum(decisions.get(u) == 'confirmed normal' for u in top)
            extra = sorted(u for u in hits if not ranks[u]['rules'][1])
            cutoff = ranks[top[-1]][method][1]
            results.append(dict(method=method, k=k, hits=len(hits), normal=normal,
                                unknown=k-len(hits)-normal, coverage=(len(hits)+normal)/k,
                                lower=len(hits)/k, upper=1-normal/k, additional=extra,
                                cutoff_tie=sum(ranks[u][method][1]==cutoff for u in order)))
    (folder/'Review.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    return results


def main():
    import argparse
    import openpyxl
    parser = argparse.ArgumentParser()
    parser.add_argument('p10',type=Path,help='P10 workbook, historical exclusions only')
    parser.add_argument('output',type=Path,help='new private folder outside source control')
    args=parser.parse_args()
    if args.output.exists():
        parser.error('use a new output path')
    if sha256(args.p10.read_bytes()).hexdigest() != '28551163d2fce700f6d037b51383bb6ca0f58ac53ff8c2869a04200163b0ba59':
        parser.error('incorrect historical comparator workbook')
    book=openpyxl.load_workbook(args.p10,read_only=True,data_only=True)
    try:
        source=iter(book['P7_Applied_Patches'].values)
        header=next(source)
        patches=[dict(zip(header,row)) for row in source]
    finally:
        book.close()
    stats,info,ranks=run(patches,args.output)
    dev,test=split(info)
    assert (len(info),len(test),stats['flagged'],stats['rules'])==(6031,298,334,233)
    assert not set(test).intersection(r['Ancestor_ID'] for r in patches)
    with Path(__file__).with_name('evidence.csv').open(encoding='utf8',newline='') as f:
        decisions={r['id']:r['decision'] for r in csv.DictReader(f)}
    review(ranks,decisions,args.output)
    print(json.dumps(dict(legacy=stats,development=len(dev),evaluation=len(test),
                          purged=len(info)-len(test)-len(dev)),indent=2))


if __name__=='__main__':
    main()
