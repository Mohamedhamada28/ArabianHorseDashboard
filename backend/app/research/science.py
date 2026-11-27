"""The three scientific calculations operate on a scoped, directed pedigree."""

from collections import defaultdict
from functools import lru_cache
from math import isclose

from app.services.pedigree import _ancestor_paths, _check_graph, _matrix_for

CONDITIONS = ("CA", "LFS", "SCID", "OAAM1")
TOLERANCE = 1e-10
RANK = ("LOW", "MEDIUM", "HIGH")


def inheritance(sire, dam):
    if sire is None or dam is None:
        return {
            "status": "UNKNOWN",
            "clear": None,
            "carrier": None,
            "affected": None,
            "square": None,
        }
    if any(type(d) is not int or d not in (0, 1, 2) for d in (sire, dam)):
        raise ValueError("Select a dosage of 0, 1 or 2.")
    p, q = sire / 2, dam / 2
    probabilities = ((1 - p) * (1 - q), p * (1 - q) + (1 - p) * q, p * q)
    assert isclose(sum(probabilities), 1.0)
    alleles = ((0, 0), (0, 1), (1, 1))
    return {
        "status": "HYPOTHETICAL",
        "clear": probabilities[0],
        "carrier": probabilities[1],
        "affected": probabilities[2],
        "square": [[a + b for b in alleles[dam]] for a in alleles[sire]],
    }


def coi_tier(f):
    return "HIGH" if f >= 0.125 else "MEDIUM" if f >= 0.03125 else "LOW"


def features(f, doses):
    if f is None or any(d not in (0, 1, 2) for code in CONDITIONS for d in doses[code]):
        return None
    overlaps = [int(all(d > 0 for d in doses[code])) for code in CONDITIONS]
    return (
        [d for code in CONDITIONS for d in doses[code]] + overlaps + [sum(overlaps), f]
    )


FEATURE_NAMES = (
    [f"{role}_{code}" for code in CONDITIONS for role in ("Sire", "Dam")]
    + [f"shared_{c}" for c in CONDITIONS]
    + ["overlap_count", "offspring_coi"]
)


def screening(f, doses):
    if features(f, doses) is None:
        return None
    # With known diploid dosages every nonzero affected probability is >= 0.25.
    variant = (
        "HIGH"
        if max(inheritance(*pair)["affected"] for pair in doses.values()) >= 0.25
        else "LOW"
    )
    return max((coi_tier(f), variant), key=RANK.index)


def coefficient(root, parents):
    """Wright loops with recursive ancestral F, independently compared with A diagonal."""
    issue = _check_graph(root, parents)
    if issue:
        raise ValueError(issue)
    limit = len(parents)

    @lru_cache(None)
    def loops(child):
        sire, dam = parents[child]
        if not sire or not dam:
            return ()
        left = _ancestor_paths(sire, parents, limit)
        right = _ancestor_paths(dam, parents, limit)
        contributions = []
        for ancestor in sorted(left.keys() & right.keys()):
            fa = sum(item["contribution"] for item in loops(ancestor))
            for a in left[ancestor]:
                for b in right[ancestor]:
                    if set(a[:-1]).isdisjoint(b[:-1]):
                        value = 0.5 ** (len(a) + len(b) - 1) * (1 + fa)
                        contributions.append(
                            {
                                "ancestor": ancestor,
                                "sire_path": a,
                                "dam_path": b,
                                "ancestral_f": fa,
                                "contribution": value,
                            }
                        )
        return tuple(contributions)

    paths = loops(root)
    f = sum(p["contribution"] for p in paths)
    matrix, _ = _matrix_for(root, parents, limit + 1)
    check = matrix[root][root] - 1
    if abs(f - check) > TOLERANCE:
        raise ValueError("Independent COI calculations disagree.")
    return {
        "coi": f,
        "tabular": check,
        "paths": paths,
        "status": "CALCULATED",
        "tolerance": TOLERANCE,
        "tier": coi_tier(f),
    }


def local_graph(root, slots):
    graph = defaultdict(lambda: [None, None])
    graph[root]
    seen = {"": root}
    for pos, row in sorted(slots.items(), key=lambda item: len(item[0])):
        uid = row["P1_Analysis_Ancestor_ID"]
        if (
            pos[:-1] not in seen
            or not uid
            or row["P1_Graph_Status"]
            not in {"ELIGIBLE_INTERNAL_GRAPH", "DERIVED_INTERNAL_GRAPH"}
        ):
            continue
        child = seen[pos[:-1]]
        side = int(pos[-1] == "D")
        if graph[child][side] not in (None, uid):
            raise ValueError(f"Conflicting pedigree identities at {pos}")
        graph[child][side] = uid
        graph[uid]
        seen[pos] = uid
    return graph, seen
