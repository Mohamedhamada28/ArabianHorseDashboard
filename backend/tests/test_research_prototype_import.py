from io import BytesIO

from openpyxl import Workbook

from app.imports.inspect import _source_class
from app.imports.service import workbook_records


def test_final_prototype_horse_status_is_classified_from_its_source_label():
    assert _source_class(
        "Horses", {"verification_status": "Verified - EAHS Official Registry Record"}
    ) == "REGISTRY_VERIFIED"
    assert _source_class(
        "Horses", {"verification_status": "Source Record - EAHS Registry Screenshot Extract"}
    ) == "SOURCE_CLAIM_UNVERIFIED"


def test_final_prototype_synthetic_sheets_do_not_fall_back_to_source_metadata():
    assert _source_class("P5_Sim_Horses", {"evidence": "SIMULATED"}) == "SYNTHETIC_DEMO"
    assert _source_class(
        "Genetic_Health", {"p3_record_role": "LEGACY_SYNTHETIC__NOT_REVALIDATED"}
    ) == "SYNTHETIC_DEMO"
    assert _source_class(
        "Genetic_Health", {"p3_record_role": "CANONICAL_REAL_DISEASE_STATUS_PLUS_SIM_OVERLAY"}
    ) == "SOURCE_METADATA"
    assert _source_class("Mating_Scenarios", {"scenario_type": "SYNTHETIC_DEMO"}) == "SYNTHETIC_DEMO"


def test_workbook_records_maps_research_prototype_ids_and_source_status():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Horses"
    sheet.append(["Horse_ID", "Horse_Name_English", "Verification_Status"])
    sheet.append(["AHF-00001", "Lafah", "Verified - EAHS Official Registry Record"])
    stream = BytesIO()
    workbook.save(stream)

    record = next(workbook_records(stream.getvalue()))

    assert record["source_record_key"] == "AHF-00001"
    assert record["data_classification"] == "REGISTRY_VERIFIED"
    assert record["verification_status"] == "Verified"
    assert record["raw_values"]["Verification_Status"] == "Verified - EAHS Official Registry Record"


def test_long_source_verification_label_is_bounded_without_losing_raw_value():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Other"
    source_status = "Review: " + ("detail " * 30)
    sheet.append(["Verification_Status"])
    sheet.append([source_status])
    stream = BytesIO()
    workbook.save(stream)

    record = next(workbook_records(stream.getvalue()))

    assert len(record["verification_status"]) <= 120
    assert record["raw_values"]["Verification_Status"] == source_status
