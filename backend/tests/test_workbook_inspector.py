from io import BytesIO

from openpyxl import Workbook

from app.imports.inspect import inspect_workbook
from app.imports.service import workbook_records


def make_workbook() -> bytes:
    workbook = Workbook()
    horses = workbook.active
    horses.title = "Horses"
    horses.append(["horse_uid", "source_class", "sire_uid", "dam_uid"])
    horses.append(["CLAIM-1", "SOURCE_CLAIM_UNVERIFIED", None, None])
    horses.append(["SYN-1", "SYNTHETIC", "NO-SUCH-SIRE", None])
    tests = workbook.create_sheet("Genetic_Tests")
    tests.append(["test_uid", "horse_uid", "evidence_class", "is_lab_verified"])
    tests.append(["GT-1", "SYN-1", "SIMULATED_GENOTYPE_NOT_A_LAB_TEST", False])
    tests.append(["GT-2", "SYN-1", "SIMULATED_GENOTYPE_NOT_A_LAB_TEST", False])
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def test_inspection_preserves_all_rows_and_distinguishes_repeated_horse_test_ids():
    report = inspect_workbook(make_workbook(), filename="dataset.xlsx")

    assert report["sheet_count"] == 2
    assert report["total_data_rows"] == 4
    assert report["record_class_counts"]["SOURCE_CLAIM_UNVERIFIED"] == 1
    assert report["record_class_counts"]["SYNTHETIC"] == 1
    assert report["record_class_counts"]["SYNTHETIC_DEMO"] == 2
    assert report["has_snp_matrix"] is False
    assert report["duplicate_errors"] == []
    assert report["unresolved_parent_ids"] == ["NO-SUCH-SIRE"]


def test_inspection_does_not_treat_simulated_tests_as_observed_labels():
    report = inspect_workbook(make_workbook(), filename="dataset.xlsx")
    tests = next(sheet for sheet in report["sheets"] if sheet["sheet"] == "Genetic_Tests")

    assert tests["lab_verified_rows"] == 0
    assert tests["synthetic_rows"] == 2


def test_source_import_yields_every_nonempty_row_with_raw_values_and_classification():
    records = list(workbook_records(make_workbook()))

    assert len(records) == 4
    assert records[0]["source_sheet"] == "Horses"
    assert records[0]["source_row_number"] == 2
    assert records[0]["raw_values"]["horse_uid"] == "CLAIM-1"
    assert records[1]["data_classification"] == "SYNTHETIC"
    assert records[2]["data_classification"] == "SYNTHETIC_DEMO"
