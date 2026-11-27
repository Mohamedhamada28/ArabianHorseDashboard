"""Non-authoritative cross-root identity review candidates. Never merges graphs."""


def identity_candidates(sire_graph, dam_graph, sire_slots, dam_slots):
    """List repeated workbook ancestor IDs and local occurrence paths for review.

    Same IDs and names are not proof of identity across scoped trees. No edge,
    coefficient, clinical status, or approved identity is created here.
    """
    def occurrences(slots, uid):
        return [
            (position, row.get("Ancestor_Name"))
            for position, row in sorted(slots.items())
            if row.get("P1_Analysis_Ancestor_ID") == uid
        ]

    result = []
    for uid in sorted(set(sire_graph) & set(dam_graph)):
        left, right = occurrences(sire_slots, uid), occurrences(dam_slots, uid)
        if not left or not right:
            continue
        names = sorted({str(name) for _, name in left + right if name})
        result.append({
            "candidate_id": uid,
            "names": names,
            "sire_positions": [p for p, _ in left],
            "dam_positions": [p for p, _ in right],
            "status": "UNVERIFIED_CROSS_ROOT_CANDIDATE",
        })
    return result
