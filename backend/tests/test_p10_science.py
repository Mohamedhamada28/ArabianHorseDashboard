import pytest
from app.research.p10_genetics import forward_distribution, offspring_scenario
from app.research.science import coefficient


def test_shared_ancestor_genotype_dependence():
    graph = {"f": (None, None), "s": ("f", None), "d": ("f", None), "x": ("s", "d")}
    q = 0.1
    f = coefficient("x", graph)["coi"]
    assert f == 0.125
    probabilities = forward_distribution("x", graph, q, {})
    assert sum(probabilities) == pytest.approx(1)
    assert probabilities[2] == pytest.approx(q * q + f * q * (1 - q))


def test_marginals_require_assumption():
    assert offspring_scenario((0, 1, 0), (0, 1, 0))["affected"] is None
    assert (
        offspring_scenario((0, 1, 0), (0, 1, 0), assume_independence=True)["affected"]
        == 0.25
    )
    with pytest.raises(ValueError):
        offspring_scenario((0, 1, 1), (0, 1, 0), assume_independence=True)
