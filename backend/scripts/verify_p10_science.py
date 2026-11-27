"""Independent P10 scientific release gate. Reads one consistent staging snapshot."""

import os
from collections import defaultdict, Counter
from math import isclose

import psycopg

from app.research.p10_genetics import forward_distribution
from app.research.science import coefficient, TOLERANCE

BLOCKED = {"AHF-00382", "AHF-00396", "AHF-00403", "AHF-00427"}


def check_stage(db):
    graphs = defaultdict(dict)
    for root, uid in db.execute("SELECT root_id,node_id FROM p10.local_nodes"):
        graphs[root][uid] = [None, None]
    for root, child, role, parent in db.execute(
        "SELECT root_id,child_id,role,parent_id FROM p10.local_edges"
    ):
        graphs[root][child][int(role == "D")] = parent
    positions = defaultdict(dict)
    for root, path, uid in db.execute(
        "SELECT horse_id,position,ancestor_id FROM p10.pedigree_positions"
    ):
        positions[root][path] = uid
    errors = defaultdict(list)
    totals = Counter()
    for root, known, completeness, tabular, recursive, status in db.execute(
        "SELECT * FROM p10.coi ORDER BY horse_id"
    ):
        graph = graphs[root]
        if root in BLOCKED:
            if (tabular, recursive, status) != (
                None,
                None,
                "BLOCKED_PARENT_OR_DUPLICATE",
            ):
                errors["blocked status"].append(root)
            totals["blocked"] += 1
            continue
        try:
            result = coefficient(root, graph)
        except ValueError as exc:
            errors[str(exc)].append(root)
            continue
        if not all(
            ref is not None and isclose(result[key], ref, abs_tol=TOLERANCE, rel_tol=0)
            for key, ref in (("coi", recursive), ("tabular", tabular))
        ):
            errors["COI mismatch"].append(root)
        else:
            totals["matched COI"] += 1
        slots = positions[root]
        if (
            len(slots) != 30
            or known != sum(uid is not None for uid in slots.values())
            or not isclose(completeness, known / 30)
        ):
            errors["completeness"].append(root)
        for path, expected in slots.items():
            node = root
            for role in path:
                node = graph[node][int(role == "D")] if node else None
            if node != expected:
                errors["position differs from rooted graph"].append((root, path))
        if root == "AHF-00328" and (result["coi"], status) != (
            0.25,
            "CERT_LOCAL_IDENTITY_SCENARIO",
        ):
            errors["conditional result"].append(root)
    evidence = {
        (r["Ancestor_ID"], r["Condition"]): r
        for (r,) in db.execute(
            "SELECT payload FROM p10.workbook_rows WHERE sheet='Ancestor_Genetic_Evidence'"
        )
    }
    for (r,) in db.execute(
        "SELECT payload FROM p10.workbook_rows WHERE sheet='Genetic_Scenarios'"
    ):
        root = r["Horse_ID"]
        disease = r["Disease"]
        ids = (
            []
            if r["Reported_Ancestor_IDs"] == "NONE"
            else r["Reported_Ancestor_IDs"].split(" | ")
        )
        fixed = {
            uid: {"CLEAR": 0, "CARRIER": 1, "AFFECTED": 2}[
                evidence[uid, disease]["Reported_Status"]
            ]
            for uid in ids
        }
        graph = {root: [None, None]} if root in BLOCKED else graphs[root]
        if set(fixed) - graph.keys():
            errors["reported ancestor outside scoped graph"].append((root, disease))
            continue
        actual = forward_distribution(root, graph, r["Founder_q"], fixed)
        expected = tuple(r[k] for k in ("P_Clear", "P_Carrier", "P_Affected"))
        if not all(
            isclose(a, b, rel_tol=0, abs_tol=TOLERANCE)
            for a, b in zip(actual, expected)
        ):
            errors["genotype distribution"].append((root, disease, actual, expected))
        else:
            totals["matched genetic scenarios"] += 1
    print(dict(totals))
    for reason, items in errors.items():
        print(reason, len(items), items[:5])
    if errors or totals != {
        "matched COI": 1635,
        "blocked": 4,
        "matched genetic scenarios": 6556,
    }:
        raise ValueError("P10 scientific gate failed")


if __name__ == "__main__":
    with psycopg.connect(os.environ["P10_STAGE_DSN"]) as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if db.info.dbname != "p10_stage" or db.info.host not in (
            "localhost",
            "127.0.0.1",
            "::1",
        ):
            raise ValueError("Local P10 staging required")
        check_stage(db)
