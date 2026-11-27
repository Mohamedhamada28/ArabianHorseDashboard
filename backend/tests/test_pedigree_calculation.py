import pytest

from app.services.pedigree import calculate_wright_f


def test_wright_f_uses_only_supplied_verified_relationships_and_counts_common_ancestor():
    parents = {
        "A": (None, None), "B": ("A", "B_DAM"), "B_DAM": (None, None),
        "C": ("A", "C_DAM"), "C_DAM": (None, None), "D": ("B", "C"),
    }

    result = calculate_wright_f("D", parents, depth=3)

    assert result["coefficient"] == 0.125
    assert result["status"] == "Calculated"
    assert result["common_ancestor_uids"] == ["A"]
    assert result["known_ancestor_slots"] == result["total_ancestor_slots"] == 6
    assert result["generations_checked"] == 3


def test_wright_f_rejects_generation_nine():
    with pytest.raises(ValueError, match="between 2 and 8"):
        calculate_wright_f("D", {"D": (None, None)}, depth=9)


def test_wright_f_withholds_coefficient_when_target_parent_is_missing():
    result = calculate_wright_f("D", {"D": ("S", None), "S": (None, None)}, depth=3)

    assert result["coefficient"] is None
    assert result["status"] == "Insufficient Pedigree Evidence"


def test_wright_f_stops_on_cycles():
    result = calculate_wright_f("A", {"A": ("B", None), "B": ("A", None)}, depth=4)

    assert result["coefficient"] is None
    assert result["status"] == "Invalid Pedigree"


def test_common_ancestor_two_generations_from_each_parent_contributes_3_125_percent():
    parents = {
        "T": ("S", "D"),
        "S": ("S2", "S3"), "D": ("D2", "D3"),
        "S2": ("A", "B"), "S3": ("C", "E"),
        "D2": ("A", "F"), "D3": ("G", "H"),
        **{uid: (None, None) for uid in "ABCEFGH"},
    }

    result = calculate_wright_f("T", parents, depth=4)

    assert result["coefficient"] == 0.03125
    contribution = next(item for item in result["path_contributions"] if item["ancestor_uid"] == "A")
    assert contribution["contribution"] == 0.03125
    assert contribution["sire_generations"] == contribution["dam_generations"] == 2
    assert contribution["ancestral_inbreeding"] == 0
    assert result["matrix_validation"]["status"] == "Matched"
    assert result["matrix_validation"]["absolute_difference"] == 0


def test_multiple_common_ancestors_report_separate_independent_contributions():
    parents = {
        "T": ("S", "D"), "S": ("A", "B"), "D": ("A", "B"),
        "A": (None, None), "B": (None, None),
    }

    result = calculate_wright_f("T", parents, depth=3)

    assert result["coefficient"] == 0.25
    assert {item["ancestor_uid"] for item in result["path_contributions"]} == {"A", "B"}
    assert sum(item["contribution"] for item in result["path_contributions"]) == result["coefficient"]


def test_known_ancestral_inbreeding_is_included_in_path_contribution():
    parents = {
        "T": ("S", "D"), "S": ("A", "X"), "D": ("A", "Y"),
        "A": ("M", "N"), "M": ("Q", "MX"), "N": ("Q", "NX"),
        **{uid: (None, None) for uid in ("X", "Y", "Q", "MX", "NX")},
    }

    result = calculate_wright_f("T", parents, depth=3)

    assert result["coefficient"] == 0.140625
    contribution = next(item for item in result["path_contributions"] if item["ancestor_uid"] == "A")
    assert contribution["ancestral_inbreeding"] == 0.125
    assert contribution["contribution"] == 0.140625
    assert result["matrix_validation"]["status"] == "Matched"


def test_incomplete_parent_slots_do_not_publish_a_numerical_coefficient():
    result = calculate_wright_f("T", {"T": ("S", "D"), "S": ("A", None), "D": ("B", None), "A": (None, None), "B": (None, None)}, depth=4)

    assert result["coefficient"] is None
    assert result["status"] == "Insufficient Pedigree Evidence"
    assert result["generation_coverage"][-1]["missing_slots"] > 0
    assert result["founder_assumptions"]


def test_repeated_ancestor_nodes_are_unique_in_matrix_and_paths_use_horse_ids():
    # A appears on separate sire and dam paths; names are irrelevant because IDs differ.
    parents = {
        "T": ("S", "D"), "S": ("A", "B"), "D": ("A", "C"),
        "A": (None, None), "B": (None, None), "C": (None, None),
    }

    result = calculate_wright_f("T", parents, depth=3)

    assert result["coefficient"] == 0.125
    assert len(result["common_ancestor_uids"]) == len(set(result["common_ancestor_uids"]))
    assert sum(item["contribution"] for item in result["path_contributions"]) == result["coefficient"]


def test_long_recorded_lineage_is_cycle_checked_without_python_recursion():
    parents = {"T": ("S", "D"), "S": ("A0", None), "D": (None, "B0")}
    for prefix in ("A", "B"):
        for index in range(1100):
            parents[f"{prefix}{index}"] = (f"{prefix}{index + 1}", None)
        parents[f"{prefix}1100"] = (None, None)

    result = calculate_wright_f("T", parents, depth=4)

    assert result["status"] == "Insufficient Pedigree Evidence"
    assert result["coefficient"] is None
