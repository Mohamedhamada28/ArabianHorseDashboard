"""Report presentation checks; fixtures are not scientific recomputations.

Only the report module is imported: these tests need no application, database,
workbook or ML model. Values reproduce the supplied example's display inputs.
"""
import base64
import copy
import re

import pytest

from app.research import report


DISEASE_REFS = {
    code: {"P3_Reference_Source": "https://vgl.ucdavis.edu/test/" + slug}
    for code, slug in (("CA", "ca"), ("LFS", "lfs"), ("SCID", "scid"), ("OAAM1", "oaam"))
}


def fixture_result():
    """A presentation fixture transcribed from the user's two reports."""
    ranges = {
        "CA": ((.954175, .964302), (.025572, .045825), (0., .010127)),
        "LFS": ((.875214, .908357), (.058500, .124786), (0., .033143)),
        "SCID": ((.969726, .976359), (.017008, .030274), (0., .006633)),
        "OAAM1": ((.900000, .926250), (.047500, .100000), (0., .026250)),
    }
    parents = {
        "sire": dict(name="SERAJ AL BAHYA", id="AHF-00031", registration="23108", year=2021),
        "dam": dict(name="MANAR AL HAWAJER", id="AHF-00029", registration="18170", year=2017),
    }
    for horse in parents.values():
        horse.update(arabic="Not Stated in Source", registry="EAHS - Emirates Arabian Horse Society",
                     verification="PROVISIONAL_4GEN", evidence="REAL RECORD")
    return {
        "evidence": "REAL RECORD", "clinical_risk": "UNKNOWN", "screening": "UNKNOWN",
        "model": {"status": "ABSTAIN", "reason": "Model requires a synthetic benchmark pairing."},
        "dataset_sha256": "28551163d2fce700f6d037b51383bb6ca0f58ac53ff8c2869a04200163b0ba59",
        "pedigree": {
            **parents, "coi": None, "kinship": None, "additive": None,
            "status": "Insufficient Data", "common": None, "paths": [],
            "completeness": [100., 100.],
            "identity_scenario": {
                "status": "CONDITIONAL_UNVERIFIED_IDENTITY_SCENARIO",
                "coi": .021240234375, "tabular": .021240234375, "path_count": 8,
                "matched_ids": ["ANC-00035", "ANC-00043", "ANC-00044"], "review_ids": [],
            },
        },
        "diseases": {
            code: dict(clear=None, carrier=None, affected=None, status="UNKNOWN", evidence="REAL RECORD")
            for code in report.CODES
        },
        "population_scenarios": {
            code: {
                "status": "RESEARCH_SCENARIO", "clear": None, "carrier": None, "affected": None,
                "bounds": dict(zip(("clear", "carrier", "affected"), values)),
                "parent_evidence": {
                    "sire": {"scenario_type": "FORWARD_FIXED_REPORT_SCENARIO" if code in {"CA", "SCID"}
                             else "PRIOR_ONLY_SCENARIO", "clinical_status": "UNKNOWN"},
                    "dam": {"scenario_type": "PRIOR_ONLY_SCENARIO", "clinical_status": "UNKNOWN"},
                },
            }
            for code, values in ranges.items()
        },
    }


@pytest.fixture
def capture(monkeypatch):
    """Observe actual rendered drawing calls and direction, including page breaks."""
    calls = []

    class ObservedReport(report._Report):
        def record(self, method, args, kwargs):
            value = kwargs.get("text", kwargs.get("txt", args[2] if len(args) > 2 else ""))
            direction = (self.text_shaping or {}).get("direction")
            calls.append((method, str(value), getattr(direction, "value", direction)))

        def cell(self, *args, **kwargs):
            self.record("cell", args, kwargs)
            return super().cell(*args, **kwargs)

        def multi_cell(self, *args, **kwargs):
            self.record("multi_cell", args, kwargs)
            return super().multi_cell(*args, **kwargs)

    monkeypatch.setattr(report, "_Report", ObservedReport)
    return calls


@pytest.mark.parametrize("language", ("en", "ar"))
def test_real_report_keeps_evidence_and_numbers_without_empty_statuses(capture, language):
    result = fixture_result()
    before = copy.deepcopy(result)
    rendered = report.render_report(result, DISEASE_REFS, language)
    assert base64.b64decode(rendered["base64"]).startswith(b"%PDF-")
    assert result == before
    assert result["clinical_risk"] == "UNKNOWN"
    assert result["pedigree"]["coi"] is None
    assert all(row["affected"] is None for row in result["diseases"].values())
    text = "\n".join(value for _, value, _ in capture)
    assert not re.search(r"\b(?:unknown|abstain|null|none|nan)\b|Insufficient Data|Not Stated in Source", text, re.I)
    assert "2.12%" in text and "2.124023%" in text
    assert "ANC-00035, ANC-00043, ANC-00044" in text
    assert "SERAJ AL BAHYA" in text and "MANAR AL HAWAJER" in text
    for value in ("95.4175% - 96.4302%", "0.0000% - 3.3143%", "0.0000% - 0.6633%"):
        assert value in text
    numeric = [(value, direction) for method, value, direction in capture
               if method == "cell" and re.match(r"^[<\d].*%", value)]
    assert len(numeric) >= 16
    assert all(direction == "LTR" for _, direction in numeric)
    assert ("unverified identity" in text if language == "en" else "غير موثقة" in text)
    assert ("not DNA test results" in text if language == "en" else "ليست نتائج فحوصات" in text)


@pytest.mark.parametrize("branch", ("recorded", "conditional"))
def test_genuine_zero_is_not_hidden(capture, branch):
    result = fixture_result()
    result["population_scenarios"] = {}
    if branch == "recorded":
        result["pedigree"].update(coi=0., kinship=0., additive=0., identity_scenario=None)
    else:
        result["pedigree"]["identity_scenario"].update(coi=0., tabular=0.)
    report.render_report(result, DISEASE_REFS, "en")
    values = [value for method, value, _ in capture if method == "cell"]
    assert "0.00%" in values
    if branch == "conditional":
        assert "0.000000%" in values


@pytest.mark.parametrize("language", ("en", "ar"))
def test_withheld_scenario_does_not_create_zero(capture, language):
    result = fixture_result()
    result["population_scenarios"] = {}
    result["pedigree"]["identity_scenario"] = {
        "coi": None, "tabular": None, "status": "WITHHELD",
        "reason": "No repeated workbook ancestor IDs; no conditional match established.",
    }
    before = copy.deepcopy(result)
    report.render_report(result, DISEASE_REFS, language)
    assert result == before
    text = "\n".join(value for _, value, _ in capture)
    assert "0.00%" not in [value for method, value, _ in capture if method == "cell"]
    assert ("No repeated workbook ancestor IDs" in text if language == "en"
            else "لا توجد معرفات أسلاف متكررة" in text)
    assert "The genetic values below" not in text
    assert "القيم الوراثية أدناه" not in text


@pytest.mark.parametrize("mode", ("SYNTHETIC", "HYPOTHETICAL"))
def test_nonclinical_modes_keep_their_scope(capture, mode):
    result = fixture_result()
    result["evidence"] = mode
    result["population_scenarios"] = {}
    result["pedigree"].update(coi=.0625, kinship=.0625, additive=.125, identity_scenario=None)
    result["diseases"] = {code: dict(clear=.25, carrier=.5, affected=.25, status=mode)
                          for code in report.CODES}
    result["screening"] = "HIGH"
    result["model"] = {"label": "HIGH", "version": "presentation-fixture"}
    before = copy.deepcopy(result)
    report.render_report(result, DISEASE_REFS, "en")
    assert result == before
    text = "\n".join(value for _, value, _ in capture)
    assert mode in text and "STUDBOOK RECORDS" not in text
    assert "demonstrations, not laboratory results" in text
    assert "25.0000%" in text and "50.0000%" in text
    assert ("Random Forest: HIGH" in text) == (mode == "SYNTHETIC")
    assert not re.search(r"\b(?:unknown|abstain)\b", text, re.I)


def test_invalid_bounds_are_not_printed_as_numbers(capture):
    result = fixture_result()
    result["population_scenarios"]["CA"]["bounds"]["affected"] = (0., float("nan"))
    report.render_report(result, DISEASE_REFS, "en")
    text = "\n".join(value for _, value, _ in capture)
    assert "CA: parental research distributions are required." in text
    assert "95.4175% - 96.4302%" not in text
    assert not re.search(r"\bnan\b", text, re.I)
