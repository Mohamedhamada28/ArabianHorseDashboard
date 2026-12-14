from pathlib import Path
import csv,json
def robustness(dest):
    def source(name):
        with Path(__file__).with_name(name).open(encoding='utf8') as f:
            return list(csv.DictReader(f))
    earlier={r['id'] for r in source('evidence.csv')}
    panel={r['id']:r['outcome'] for r in source('adjudication.csv')}
    scores=json.loads((dest/'scores.json').read_text(encoding='utf8'))
    holdout=set(panel)-earlier
    rows=[]
    for method in next(iter(scores.values()))['all']:
        order=sorted(holdout,key=lambda u:scores[u]['independent'][method])
        for k in [10,25,50,100]:
            top=order[:k]
            hits=[u for u in top if panel[u]=='confirmed anomaly']
            n=sum(panel[u]=='confirmed normal' for u in top)
            rows.append([method,k,len(hits),n,k-len(hits)-n,len(hits)/k,1-n/k,
                         sum(not scores[u]['flags'] for u in hits)])
    with (dest/'sensitivity.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.writer(f)
        writer.writerow(['method','k','confirmed','normal','unresolved','lower','upper','beyond_rules'])
        writer.writerows(rows)
    return len(holdout),rows

if __name__=='__main__':
    import sys
    print(robustness(Path(sys.argv[1])))