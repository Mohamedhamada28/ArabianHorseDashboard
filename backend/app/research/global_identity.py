"""P10 cross-tree evidence index. Never overwrite local claims."""
from collections import Counter, defaultdict
from math import dist, log1p
from unicodedata import normalize
from functools import lru_cache

from app.research.identity_scenario import conditional_coi


def norm(value):
    return " ".join(normalize("NFKC", str(value or "")).casefold().split())


def outliers(features):
    """Leave-one-entity-out 5-NN distance. No review decisions or labels as inputs."""
    counts = Counter(features.values())
    scores = {}
    for x in counts:
        k = min(5, len(features) - 1)
        total = 0
        for distance, count in sorted((dist(x, y), n - int(x == y)) for y, n in counts.items()):
            take = min(k, count)
            total += take * distance
            k -= take
            if not k:
                break
        scores[x] = round(total / max(1, min(5, len(features) - 1)), 5)
    return {u: scores[x] for u, x in features.items()}


class IdentityIndex:
    def __init__(self, d):
        self.documented = {}
        self.evaluation = {}
        self.data = d
        names, roles, roots = (defaultdict(set) for _ in range(3))
        claims = defaultdict(lambda: [set(), set()])
        registrations = defaultdict(set)
        for h, horse in d.horses.items():
            reg = norm(horse.get("Registration"))
            registry = norm(horse.get("Registry"))
            if reg and registry:
                registrations[registry, reg].add(h)
            for pos, row in d.slots[h].items():
                u = row.get("Ancestor_ID")
                if u and u in d.graphs[h]:
                    names[u].add(norm(row.get("Ancestor_Name")))
                    roles[u].add(pos[-1])
                    roots[u].add(h)
            for child, parents in d.graphs[h].items():
                for side, parent in enumerate(parents):
                    if parent:
                        claims[child][side].add(parent)
        self.registrations = dict(registrations)
        self.blocked = {h for ids in registrations.values() if len(ids)>1 for h in ids}
        self.blocked.update(h for h,r in d.horses.items() if r.get("Duplicate_Flag") not in (None,"NONE",""))
        self.graph = {}
        self.conflicts = {}
        features = {}
        for u in names:
            left, right = claims[u]
            reasons = []
            if "" in names[u] or len(names[u]) != 1:
                reasons.append("name")
            if len(roles[u]) != 1:
                reasons.append("role")
            if max(len(left), len(right)) > 1:
                reasons.append("parents")
            if any(r["Final_disposition"] != "PUBLIC_EVIDENCE_APPLIED_PROVISIONAL"
                   for r in d.reviews.get(u, ())):
                reasons.append("open audit")
            if reasons:
                self.conflicts[u] = ", ".join(reasons)
            elif len(roots[u]) > 1:
                self.graph[u] = tuple(next(iter(x), None) for x in (left, right))
            features[u] = (log1p(len(roots[u])), len(names[u]), len(roles[u]),
                           log1p(len(left)), log1p(len(right)))
        # Remove cyclic components before projecting any pair.
        done = set()
        def visit(u, path):
            if u in path:
                for x in path[path.index(u):]:
                    self.conflicts[x] = "cycle"
            elif u in self.graph and u not in done:
                for p in self.graph[u]:
                    visit(p, path + [u])
                done.add(u)
        for u in self.graph:
            visit(u, [])
        for u in self.conflicts:
            self.graph.pop(u, None)
        self.mapping = {(h,u):u for u in self.graph for h in roots[u]}
        scores = outliers(features)
        for u, rows in d.reviews.items():
            for row in rows:
                row.update(anomaly=scores.get(u), scope=len(roots[u]),
                           conflict=self.conflicts.get(u, ""))
        self.pair = lru_cache(maxsize=8192)(self._pair)

    def direct(self, sire, dam):
        roots=getattr(self,"root_links",{})
        return {h:roots[h] for h,other in ((sire,dam),(dam,sire))
                if h in roots and roots[h] in self.data.graphs[other]}

    def _pair(self, sire, dam):
        d = self.data
        shared = d.graphs[sire].keys() & d.graphs[dam].keys()
        def unavailable(reason):
            return dict(status="Unavailable", assumptions=reason, coi=None,
                        kinship=None, additive=None, shared=[], paths=[])
        if {sire, dam} & self.blocked:
            return unavailable("Duplicate or ambiguous registration requires review.")
        for v,u in getattr(self,"split_origins",{}).items():
            if ((v in d.graphs[sire] and u in d.graphs[dam]) or
                    (v in d.graphs[dam] and u in d.graphs[sire])):
                return unavailable("Ambiguous occurrence in split family "+u)
        disputed = sorted(u for u in shared if (sire,u) not in self.mapping or (dam,u) not in self.mapping)
        if disputed:
            return unavailable("Unresolved global identities: " + ", ".join(disputed))
        # Only use edges actually recorded in these two trees, never extend
        # their depth with claims borrowed from unrelated roots.
        from app.research.ancestor_evidence import evidence
        links = evidence(self, sire, dam, shared)
        for u in shared:
            left, right = (self.documented.get((root,u)) for root in (sire,dam))
            if left and right and left != right:
                return unavailable("Conflicting documentary keys for "+u)
        direct=self.direct(sire,dam)
        for h,u in direct.items():
            other=dam if h==sire else sire
            basis=self.documented.get((other,u))
            if not basis:
                return unavailable("Potential direct ancestor without occurrence evidence: "+u)
            links[u]=dict(basis=basis,source=None)
        keys = {u: "documented:"+link["basis"]+":"+u for u,link in links.items() if link["basis"]}
        result = conditional_coi(sire, dam, d.graphs, d.slots, d.reference, d.reviews,
                                 documentary_keys=keys,root_links=direct)
        if result.get("coi") is None:
            return unavailable(result["reason"])
        documented = [u for u,link in links.items() if link["basis"]]
        complete = bool(documented) and set(documented)==set(result["matched_ids"])
        for u in documented:
            sources = getattr(self,"sources",{}).get(u)
            if sources:
                links[u]["source"]=sources[0]
        return dict(result, identity_scope="Documented" if complete else "Provisional", status="Conditional", shared=result["matched_ids"],
                    identity_evidence=links, documented_ids=documented,
                    assumptions="Documented matches within four generations. Unknown founders assumed unrelated and non-inbred." if complete else "Matching records use registry numbers or supported parent pairs where available. "
                    "Other shared IDs assume compatible names and pedigree roles. "
                    "Unrecorded founders are assumed unrelated and non-inbred.")


def partner_order(h):
    f = h["offspring_coi"]
    return (f is None, f if f is not None else float("inf"),
            -h["completeness"], -h["clinical_count"], -h["reported_count"], h["id"])
