"""Forward Mendelian genotype moments on one root-scoped pedigree."""

from functools import lru_cache
from graphlib import TopologicalSorter
from math import isfinite


def forward_distribution(root, parents, founder_q, fixed):
    """Founder alleles are independent draws; a report fixes dosage only in this scenario."""
    if not isfinite(founder_q) or not 0 <= founder_q <= 1:
        raise ValueError("Invalid founder allele frequency")
    order = tuple(
        TopologicalSorter(
            {n: tuple(p for p in pair if p) for n, pair in parents.items()}
        ).static_order()
    )
    rank = {n: i for i, n in enumerate(order)}
    means = {}
    squares = {}
    probabilities = {}

    @lru_cache(None)
    def product(left, right):
        if left is None or right is None:
            return means.get(left, founder_q) * means.get(right, founder_q)
        if left == right:
            return squares[left]
        if rank[left] < rank[right]:
            return product(right, left)
        if left in fixed or not any(parents[left]):
            return means[left] * means[right]
        a, b = parents[left]
        return (product(a, right) + product(b, right)) / 2

    for node in order:
        if node in fixed:
            dose = fixed[node]
            if dose not in (0, 1, 2):
                raise ValueError("Invalid fixed dosage")
            clear, carrier, affected = (int(dose == i) for i in range(3))
        else:
            a, b = parents[node]
            affected = product(a, b)
            carrier = means.get(a, founder_q) + means.get(b, founder_q) - 2 * affected
            clear = 1 - carrier - affected
        means[node] = carrier / 2 + affected
        squares[node] = carrier / 4 + affected
        probabilities[node] = (clear, carrier, affected)
    return probabilities[root]


def _validated_marginal(distribution):
    if (
        len(distribution) != 3
        or any(not isfinite(x) or not 0 <= x <= 1 for x in distribution)
        or abs(sum(distribution) - 1) > 1e-10
    ):
        raise ValueError("Expected three normalized genotype probabilities")
    total = sum(distribution)
    return tuple(x / total for x in distribution)


def _extreme_joint_moment(sire, dam, *, reverse):
    """Extremize E[X*Y], X,Y in {0, 1/2, 1}, over all joint distributions.

    The rearrangement inequality gives exact extremes by coupling ordered
    marginal probability masses in the same or opposite order.
    """
    left = list(sire)
    right = list(dam)
    i, j = 0, 2 if reverse else 0
    step = -1 if reverse else 1
    moment = 0.0
    while i < 3 and 0 <= j < 3:
        mass = min(left[i], right[j])
        moment += mass * i * j / 4
        left[i] -= mass
        right[j] -= mass
        if left[i] == 0:
            i += 1
        if right[j] == 0:
            j += step
    return moment


def offspring_scenario(sire, dam, *, assume_independence=False):
    """Research bounds conditional on parental marginal genotype scenarios.

    Bounds allow arbitrary dependence between parents and are not confidence
    intervals, calibrated clinical risks, or evidence of actual genotypes.
    The existing point estimates remain withheld unless explicitly requested.
    """
    result = {
        "status": "Insufficient Data",
        "clear": None,
        "carrier": None,
        "affected": None,
        "reason": "Joint parental genotype probabilities are unavailable.",
    }
    if sire is None or dam is None:
        return result
    sire, dam = map(_validated_marginal, (sire, dam))
    a, b = (d[1] / 2 + d[2] for d in (sire, dam))
    lo = _extreme_joint_moment(sire, dam, reverse=True)
    hi = _extreme_joint_moment(sire, dam, reverse=False)

    def unit(x):
        # Only correct floating-point endpoint roundoff.
        return min(1.0, max(0.0, x))

    result["bounds"] = {
        "clear": [unit(1 - a - b + lo), unit(1 - a - b + hi)],
        "carrier": [unit(a + b - 2 * hi), unit(a + b - 2 * lo)],
        "affected": [unit(lo), unit(hi)],
    }
    result["bounds_method"] = "EXACT_MARGINAL_COUPLING"
    result["bounds_scope"] = (
        "Conditional on supplied parental research marginals and Mendelian "
        "transmission. All parental dependencies are allowed; these are not "
        "clinical probabilities or confidence intervals. Extremes for different "
        "outcomes need not occur together."
    )
    if assume_independence:
        result.update(
            status="Assumption-based scenario",
            clear=(1 - a) * (1 - b),
            carrier=a * (1 - b) + b * (1 - a),
            affected=a * b,
            assumption="Independent parental genotypes. Shared ancestry can invalidate this scenario.",
        )
        result.pop("reason")
    return result
