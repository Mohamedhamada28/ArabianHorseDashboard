from collections import deque
from collections.abc import Mapping
from typing import Any

METHOD = "Wright path method, checked against the tabular numerator relationship matrix"
ALGORITHM_VERSION = "wright-path-and-tabular-v2"
_MAX_MATRIX_NODES = 5000
_MAX_PATHS_PER_ANCESTOR = 10000
_MAX_INDEPENDENT_PATH_PAIRS = 100000

Parents = Mapping[str, tuple[str | None, str | None]]


def _matrix_for(start: str, parents: Parents, max_generation: int) -> tuple[dict[str, dict[str, float]], dict[str, int]]:
    """Build the tabular numerator relationship matrix for a bounded ancestor closure."""
    minimum_generation = {start: 0}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        generation = minimum_generation[node]
        if generation >= max_generation:
            continue
        for parent in parents.get(node, (None, None)):
            if parent is not None and parent not in minimum_generation:
                minimum_generation[parent] = generation + 1
                queue.append(parent)
    if len(minimum_generation) > _MAX_MATRIX_NODES:
        raise OverflowError("The recorded ancestry exceeds the safe matrix limit.")

    order: list[str] = []
    complete: set[str] = set()
    active: set[str] = set()

    def visit(node: str) -> None:
        if node in complete:
            return
        if node in active:
            raise ValueError("Cycle detected in verified parent relationships.")
        active.add(node)
        if minimum_generation[node] < max_generation:
            for parent in parents.get(node, (None, None)):
                if parent is not None and parent in minimum_generation:
                    visit(parent)
        active.remove(node)
        complete.add(node)
        order.append(node)

    visit(start)
    scoped = {
        node: parents.get(node, (None, None)) if minimum_generation[node] < max_generation else (None, None)
        for node in order
    }
    matrix: dict[str, dict[str, float]] = {}

    def related(left: str | None, right: str | None) -> float:
        if left is None or right is None:
            return 0.0
        return matrix.get(left, {}).get(right, matrix.get(right, {}).get(left, 0.0))

    for index, node in enumerate(order):
        sire, dam = scoped[node]
        row = {other: (related(sire, other) + related(dam, other)) / 2 for other in order[:index]}
        row[node] = 1 + (related(sire, dam) / 2 if sire is not None and dam is not None else 0)
        matrix[node] = row
    return matrix, minimum_generation


def _ancestor_paths(start: str, parents: Parents, max_edges: int) -> dict[str, list[list[str]]]:
    found: dict[str, list[list[str]]] = {}
    path = [start]
    visited = {start}

    def walk(node: str, edges: int) -> None:
        found.setdefault(node, []).append(path.copy())
        if len(found[node]) > _MAX_PATHS_PER_ANCESTOR:
            raise OverflowError("Too many distinct pedigree paths to enumerate safely.")
        if edges >= max_edges:
            return
        for parent in parents.get(node, (None, None)):
            if parent is None or parent in visited:
                continue
            visited.add(parent)
            path.append(parent)
            walk(parent, edges + 1)
            path.pop()
            visited.remove(parent)

    walk(start, 0)
    return found


def _generation_coverage(horse_uid: str, parents: Parents, depth: int) -> tuple[list[dict[str, int]], int, int]:
    frontier = [horse_uid]
    rows: list[dict[str, int]] = []
    known_total = 0
    expected_total = 0
    for generation in range(1, depth):
        expected = 2**generation
        known = 0
        next_frontier: list[str] = []
        for node in frontier:
            sire, dam = parents.get(node, (None, None))
            for parent in (sire, dam):
                if parent is not None:
                    known += 1
                    next_frontier.append(parent)
        rows.append({"generation": generation + 1, "known_slots": known, "expected_slots": expected, "missing_slots": max(0, expected - known)})
        known_total += known
        expected_total += expected
        frontier = next_frontier
    return rows, known_total, expected_total


def _check_graph(horse_uid: str, parents: Parents) -> str | None:
    active: set[str] = set()
    visited: set[str] = set()
    stack: list[tuple[str, bool]] = [(horse_uid, False)]
    while stack:
        node, exiting = stack.pop()
        if exiting:
            active.discard(node)
            visited.add(node)
            continue
        if node in active:
            return "Cycle detected in verified parent relationships."
        if node in visited:
            continue
        if node not in parents:
            return f"Verified parent ID {node} is not present in the registry."
        sire, dam = parents.get(node, (None, None))
        if sire is not None and dam is not None and sire == dam:
            return f"Horse {node} is recorded as both sire and dam."
        active.add(node)
        stack.append((node, True))
        for parent in (dam, sire):
            if parent is not None and parent not in visited:
                if parent in active:
                    return "Cycle detected in verified parent relationships."
                stack.append((parent, False))
    return None


def calculate_wright_f(horse_uid: str, parents: Parents, *, depth: int = 5) -> dict[str, Any]:
    if not isinstance(depth, int) or depth < 2 or depth > 8:
        raise ValueError("Generation depth must be an integer between 2 and 8.")
    total_slots = 2**depth - 2
    empty: dict[str, Any] = {
        "coefficient": None,
        "status": "Insufficient Pedigree Evidence",
        "method": METHOD,
        "algorithm_version": ALGORITHM_VERSION,
        "generations_checked": depth,
        "known_ancestor_slots": 0,
        "total_ancestor_slots": total_slots,
        "pedigree_completeness": 0.0,
        "generation_coverage": [],
        "common_ancestor_uids": [],
        "path_contributions": [],
        "founder_assumptions": ["Only explicitly verified, unique horse IDs are used; unrecorded parent slots are not inferred."],
        "invalid_relationships": [],
        "matrix_validation": {"status": "Not comparable", "coefficient": None, "absolute_difference": None},
        "warnings": [],
    }
    if horse_uid not in parents:
        empty["warnings"].append("Horse is not present in the verified pedigree set.")
        return empty

    issue = _check_graph(horse_uid, parents)
    if issue:
        empty["status"] = "Invalid Pedigree"
        empty["invalid_relationships"] = [issue]
        empty["warnings"] = [issue]
        return empty

    generation_rows, known, total_slots = _generation_coverage(horse_uid, parents, depth)
    completeness = known / total_slots if total_slots else 1.0
    empty.update({
        "known_ancestor_slots": known,
        "total_ancestor_slots": total_slots,
        "pedigree_completeness": completeness,
        "generation_coverage": generation_rows,
    })
    sire, dam = parents.get(horse_uid, (None, None))
    if sire is None or dam is None:
        empty["warnings"].append("Both target parents must have verified horse identifiers; no coefficient was calculated.")
        empty["warnings"].append("The estimate is withheld when selected-generation ancestor slots are missing.")
        return empty

    if known != total_slots:
        empty["warnings"].append("Insufficient Pedigree Evidence: one or more ancestor slots are missing at the selected depth; no overall coefficient is reported.")

    max_edges = depth - 2
    try:
        sire_paths = _ancestor_paths(sire, parents, max_edges)
        dam_paths = _ancestor_paths(dam, parents, max_edges)
        full_matrix, _ = _matrix_for(horse_uid, parents, 20)
    except OverflowError as exc:
        empty["status"] = "Analysis Limit Reached"
        empty["warnings"].append(str(exc))
        return empty

    common = sorted(set(sire_paths) & set(dam_paths))
    f_cache: dict[str, float] = {}
    contributions: list[dict[str, Any]] = []
    pair_count = 0
    for ancestor in common:
        if ancestor not in f_cache:
            ancestor_matrix, _ = _matrix_for(ancestor, parents, 20)
            f_cache[ancestor] = max(0.0, ancestor_matrix[ancestor][ancestor] - 1)
        fa = f_cache[ancestor]
        for sire_path in sire_paths[ancestor]:
            for dam_path in dam_paths[ancestor]:
                # Wright paths must be independent: they may intersect only at A.
                if set(sire_path[:-1]) & set(dam_path[:-1]):
                    continue
                pair_count += 1
                if pair_count > _MAX_INDEPENDENT_PATH_PAIRS:
                    empty["status"] = "Analysis Limit Reached"
                    empty["warnings"].append("Too many independent path pairs to enumerate safely; no coefficient is reported.")
                    return empty
                n1, n2 = len(sire_path) - 1, len(dam_path) - 1
                contribution = (0.5 ** (n1 + n2 + 1)) * (1 + fa)
                contributions.append({
                    "ancestor_uid": ancestor,
                    "sire_path": sire_path,
                    "dam_path": dam_path,
                    "sire_generations": n1,
                    "dam_generations": n2,
                    "ancestral_inbreeding": fa,
                    "contribution": contribution,
                })

    path_total = sum(item["contribution"] for item in contributions)
    full_matrix_coefficient = max(0.0, full_matrix[horse_uid][horse_uid] - 1)
    all_sire_ancestors, _ = _matrix_for(sire, parents, 20)
    all_dam_ancestors, _ = _matrix_for(dam, parents, 20)
    all_common = set(all_sire_ancestors) & set(all_dam_ancestors)
    selected_common = set(common)
    comparable = all_common == selected_common
    matrix_difference = abs(full_matrix_coefficient - path_total)
    matrix_matched = matrix_difference <= 1e-9
    if comparable and not matrix_matched:
        empty["status"] = "Insufficient Pedigree Evidence"
        empty["warnings"].append("Independent path decomposition did not reconcile with the tabular numerator relationship matrix; no overall coefficient is reported.")
        empty["matrix_validation"] = {"status": "Mismatch", "coefficient": full_matrix_coefficient, "absolute_difference": matrix_difference}
        empty["common_ancestor_uids"] = common
        empty["path_contributions"] = contributions
        return empty

    complete = known == total_slots
    founder_assumptions = [
        "Unrecorded parents beyond the selected reporting depth are treated as unrelated, non-inbred base-population founders for the conditional path calculation.",
        "Ancestral inbreeding uses all available verified ancestors, up to 20 generations; unknown ancestry beyond that limit is treated as founder ancestry.",
    ]
    warnings = [] if complete else ["Insufficient Pedigree Evidence: one or more ancestor slots are missing at the selected depth; no overall coefficient is reported."]
    if not comparable:
        warnings.append("The tabular matrix includes shared ancestors deeper than the selected path depth; matrix comparison is not directly comparable to the selected-depth path total.")
    return {
        "coefficient": path_total if complete else None,
        "status": "Calculated" if complete else "Insufficient Pedigree Evidence",
        "method": METHOD,
        "algorithm_version": ALGORITHM_VERSION,
        "generations_checked": depth,
        "known_ancestor_slots": known,
        "total_ancestor_slots": total_slots,
        "pedigree_completeness": completeness,
        "generation_coverage": generation_rows,
        "common_ancestor_uids": common,
        "path_contributions": contributions,
        "founder_assumptions": founder_assumptions,
        "invalid_relationships": [],
        "matrix_validation": {
            "status": "Matched" if matrix_matched else "Not comparable",
            "coefficient": full_matrix_coefficient if matrix_matched else None,
            "absolute_difference": matrix_difference if matrix_matched else None,
        },
        "warnings": warnings,
    }
