"""Rebuild archive evidence without using corrected P10 edges as test features."""
from collections import defaultdict, Counter
from hashlib import sha256
from pathlib import Path
from math import log1p, dist
import os
import re

from app.research.global_identity import norm

ARCHIVE = "00cdc05709d998d16b6173306bbdc017d23b991fa529ad401d530ee0a9964d0a"
PUBLIC = {
    "ANC-00039": ("GAZAL AL SHAQAB", "ANAZA EL FARID", "KAJORA",
                  "https://www.arabianessence.tv/horses/gazal-al-shaqab-breeding-right/26405/"),
    "ANC-00048": ("PADRONS PSYCHE", "PADRON", "KILIKA",
                  "https://assets.website-files.com/5ff935b9810b17a2b11dba11/6137fbdcde8b4925aa18433a_Padrons%20Pysche.pdf"),
}


def archive():
    folder = Path(__file__).resolve().parents[3] / "data/private-files"
    for path in Path(os.getenv("HORSE_ARCHIVE_DIR", str(folder))).glob("*.xlsx"):
        if sha256(path.read_bytes()).hexdigest() == ARCHIVE:
            return path
    return None


def evaluate(rows, patches):
    # Group all occurrences of one ancestor before fitting. Hold out reviewed
    # identities and their candidate parents from the neighbour reference.
    roots, names, roles = (defaultdict(set) for _ in range(3))
    parents = defaultdict(lambda: [set(), set()])
    for (h, pos), (u, name, reg, official) in rows.items():
        roots[u].add(h)
        names[u].add(norm(name))
        roles[u].add(pos[-1])
        child = rows.get((h, pos[:-1]))
        if child:
            parents[child[0]][int(pos[-1]=="D")].add(u)
    features = {u:(log1p(len(roots[u])),len(names[u]),len(roles[u]),
                   *(log1p(len(x)) for x in parents[u])) for u in roots}
    targets = {r["Ancestor_ID"] for r in patches if r["Source_URL"] and r["Corroboration_URL"]
               and r["Evidence"] == "PUBLIC_SOURCE_PARENT_SELECTION"} & roots.keys()
    excluded = targets | {p for u in targets for side in parents[u] for p in side}
    reference = Counter(x for u,x in features.items() if u not in excluded)
    if not targets or sum(reference.values()) < 6:
        return {}, {}
    cache = {}
    def score(u):
        x = features[u]
        omit = int(u not in excluded)
        if (x,omit) not in cache:
            k, total = 5, 0
            for distance, n in sorted((dist(x,y),n-omit*int(y==x)) for y,n in reference.items()):
                used = min(k,n)
                total += used * distance
                k -= used
                if not k:
                    break
            cache[x,omit] = total/5
        return cache[x,omit]
    scores = {u:score(u) for u in roots}
    # Fixed top 5% of reference scores, including ties at the cutoff.
    ranked = sorted((scores[u] for u in roots if u not in excluded), reverse=True)
    cutoff = ranked[(len(ranked)-1)//20]
    flags = {u for u,x in scores.items() if x >= cutoff}
    rules = {u for u in roots if len(names[u])>1 or len(roles[u])>1 or
             any(len(side)>1 for side in parents[u])}
    return scores, dict(total=len(roots), reviewed=len(targets), reference=len(ranked),
                        threshold=round(cutoff,6), flagged=len(flags), rules=len(rules),
                        hits=len(flags & targets), rule_hits=len(rules & targets),
                        extra=len((flags-rules)&targets))


def enrich(index, patches):
    import openpyxl
    d = index.data
    index.documented = {}
    index.evaluation = {}
    path = archive()
    if not path:
        return
    book = openpyxl.load_workbook(path,read_only=True,data_only=True)
    records = {}
    regs = defaultdict(set)
    owners = defaultdict(set)
    for row in book["Pedigree"].iter_rows(min_row=2,values_only=True):
        h, _, name, _, _, u, pos, reg, status, source = row[:10]
        if not u or not pos or not name or row[14] != "ORIGINAL_SOURCE_UNMODIFIED":
            continue
        official = str(status).startswith("Verified - EAHS") and str(source).startswith("https://eahs.ae/")
        number = str(reg).strip() if official and re.fullmatch(r"[0-9]+",str(reg).strip()) else ""
        if number:
            regs[u].add(number)
            owners[number].add(u)
        records[h,pos] = u,name,number,official
    book.close()
    scores, index.evaluation = evaluate(records,patches)
    for u, group in d.reviews.items():
        for row in group:
            row["anomaly"] = round(scores[u],6) if u in scores else None
    supported = defaultdict(dict)
    for patch in patches:
        if patch["Source_URL"] and patch["Corroboration_URL"]:
            supported[patch["Ancestor_ID"]][patch["Role"]] = patch
    # Require every occurrence within a root to agree. An archived number
    # applies only to the exact position that supplied it.
    codes = defaultdict(set)
    for h, slots in d.slots.items():
        for pos, slot in slots.items():
            u = slot["Ancestor_ID"]
            if (h,u) not in index.mapping:
                continue
            raw = records.get((h,pos))
            key = None
            if raw and raw[0]==u and norm(raw[1])==norm(slot["Ancestor_Name"]) and raw[3]:
                number = raw[2]
                if number and len(regs[u])==len(owners[number])==1:
                    key = "EAHS "+number
                    slot["Ancestor_Registration_Number"] = number
                elif u in PUBLIC and norm(raw[1])==norm(PUBLIC[u][0]) and pos.endswith("S"):
                    # Ancestor at the depth boundary has no parental evidence.
                    # Never promote such a name-only occurrence.
                    if all(side in supported[u] and
                           norm(supported[u][side]["Parent_Name"])==norm(PUBLIC[u][i+1]) and
                           records.get((h,pos+side),(None,))[0]==supported[u][side]["Selected_ID"] and
                           norm(records[h,pos+side][1])==norm(PUBLIC[u][i+1]) and
                           d.graphs[h][u][i]==supported[u][side]["Selected_ID"]
                           for i,side in enumerate("SD")):
                        key = "Published parent pair"
            codes[h,u].add(key)
    for pair, keys in codes.items():
        if len(keys)==1 and None not in keys:
            index.documented[pair] = next(iter(keys))
    counts = Counter(u for h,u in index.documented)
    index.evaluation.update(documented=sum(n>=2 for n in counts.values()),
                            gazal=counts["ANC-00039"], psyche=counts["ANC-00048"],
                            audits=sum(map(len,d.reviews.values())))


def evidence(index, sire, dam, shared):
    result = {}
    for u in sorted(shared):
        a = index.documented.get((sire,u))
        b = index.documented.get((dam,u))
        result[u] = dict(basis=a if a and a==b else None,
                         source=PUBLIC[u][-1] if u in PUBLIC else None)
    return result
