from collections import Counter
from io import BytesIO
from typing import Any

from openpyxl import load_workbook

UNIQUE_KEYS = {
    "horses": "horse_uid", "parentage_claims": "claim_uid", "genetic_tests": "test_uid",
    "source_dna_whatif": "whatif_uid", "mating_scenarios": "scenario_uid",
    "ml_ready": "scenario_uid", "issue_log": "issue_uid", "change_log": "change_uid",
}
PARENT_FIELDS = ("sire_uid", "dam_uid", "sire_id", "dam_id")


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _source_class(sheet: str, row: dict[str, Any]) -> str:
    normalized_sheet = sheet.casefold()
    declared_class = _text(row.get("source_class"))
    if declared_class:
        return declared_class.upper()
    if normalized_sheet.startswith(("p5_sim_", "p5_mating_benchmark")) or normalized_sheet == "p4_ml_records":
        return "SYNTHETIC_DEMO"

    role = _text(row.get("p3_record_role")).upper()
    if role.startswith(("LEGACY_SYNTHETIC", "LEGACY_WHATIF")):
        return "SYNTHETIC_DEMO"
    if role == "CANONICAL_REAL_DISEASE_STATUS_PLUS_SIM_OVERLAY":
        return "SOURCE_METADATA"
    if role == "LEGACY_REAL_UNKNOWN__HISTORICAL":
        return "SOURCE_CLAIM_UNVERIFIED"
    scenario_type = _text(row.get("scenario_type")).upper()
    if scenario_type and any(token in scenario_type for token in ("SYNTHETIC", "SIMULATED", "DEMONSTRATION", "WHAT_IF")):
        return "SYNTHETIC_DEMO"

    verification = _text(row.get("verification_status")).casefold()
    graph_status = _text(row.get("p1_graph_status")).upper()
    origin = _text(row.get("p1_origin")).upper()
    if "synthetic placeholder" in verification or "fabricated" in verification:
        return "SYNTHETIC_DEMO"
    if normalized_sheet == "pedigree":
        if graph_status == "REVIEW_EXCLUDED_FROM_APPROVED_GRAPH" or origin == "DERIVED_FROM_OTHER_ROWS":
            return "SOURCE_CLAIM_UNVERIFIED"
        if verification.startswith(("verified -", "externally verified -")) and graph_status == "ELIGIBLE_INTERNAL_GRAPH":
            return "REGISTRY_VERIFIED"
        return "SOURCE_CLAIM_UNVERIFIED"
    if normalized_sheet == "horses":
        if verification.startswith(("verified -", "externally verified -")):
            return "REGISTRY_VERIFIED"
        return "SOURCE_CLAIM_UNVERIFIED"

    for field in ("source_class", "data_classification", "evidence_class", "scenario_class", "ground_truth_class"):
        raw = _text(row.get(field))
        if not raw:
            continue
        normalized = raw.upper()
        if field == "source_class":
            return normalized
        if "SYNTHETIC" in normalized or "SIMULAT" in normalized or "DEMO" in normalized or normalized.startswith("FABRICATED"):
            return "SYNTHETIC_DEMO"
        return normalized
    source_origin = _text(row.get("record_origin")).upper()
    if "PROXY" in source_origin:
        return "ANCESTOR_PROXY_SYNTHETIC"
    if "SYNTHETIC" in source_origin or "SIMULAT" in source_origin:
        return "SYNTHETIC"
    if normalized_sheet == "source_raw":
        return "SOURCE_CLAIM_UNVERIFIED"
    return "SOURCE_METADATA"


def inspect_workbook(content: bytes, *, filename: str = "upload.xlsx") -> dict[str, Any]:
    if not content:
        raise ValueError("The uploaded workbook is empty.")
    if not filename.lower().endswith(".xlsx"):
        raise ValueError("Only .xlsx workbooks are supported for workbook inspection.")
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("The uploaded file is not a readable XLSX workbook.") from exc

    sheets: list[dict[str, Any]] = []
    row_classes: Counter[str] = Counter()
    horses_ids: set[str] = set()
    source_ancestor_ids: set[str] = set()
    parent_refs: set[str] = set()
    duplicate_errors: list[str] = []
    duplicate_warnings: list[str] = []
    has_snp_matrix = False
    total_rows = 0
    try:
        for worksheet in workbook.worksheets:
            rows = worksheet.iter_rows(values_only=True)
            first = next(rows, ())
            headers = [_text(value) for value in first]
            if not any(headers):
                continue
            keys = [value.lower() for value in headers]
            header_map = {key: index for index, key in enumerate(keys) if key}
            rows_count = 0
            ids: list[str] = []
            class_counts: Counter[str] = Counter()
            lab_verified_rows = 0
            synthetic_rows = 0
            key_name = UNIQUE_KEYS.get(worksheet.title.lower())
            if worksheet.title.lower() == "horses" and not key_name and "horse_id" in header_map:
                key_name = "horse_id"
            key_index = header_map.get(key_name) if key_name else None
            genotype_fields = {"marker_id", "snp_id", "rsid"} & set(keys)
            genotype_calls = {"genotype", "dosage"} & set(keys)
            has_snp_matrix = has_snp_matrix or bool(genotype_fields and genotype_calls)
            for values in rows:
                if not any(value is not None and _text(value) for value in values):
                    continue
                rows_count += 1
                total_rows += 1
                row = {header: values[index] if index < len(values) else None for index, header in enumerate(keys) if header}
                source_class = _source_class(worksheet.title, row)
                class_counts[source_class] += 1
                row_classes[source_class] += 1
                if "SYNTHETIC" in source_class or source_class == "SYNTHETIC_DEMO":
                    synthetic_rows += 1
                if str(row.get("is_lab_verified", "")).strip().lower() in {"true", "1", "yes", "verified"}:
                    lab_verified_rows += 1
                if key_index is not None and key_index < len(values):
                    identifier = _text(values[key_index])
                    if identifier:
                        ids.append(identifier)
                if worksheet.title.lower() == "horses":
                    uid = _text(row.get("horse_uid") or row.get("horse_id"))
                    if uid:
                        horses_ids.add(uid)
                    for field in PARENT_FIELDS:
                        ref = _text(row.get(field))
                        if ref and ref.lower() not in {"none", "null", "na", "n/a"}:
                            parent_refs.add(ref)
                if worksheet.title.lower() == "pedigree":
                    for field in ("ancestor_id", "p1_analysis_ancestor_id"):
                        ancestor_id = _text(row.get(field))
                        if ancestor_id and ancestor_id.lower() not in {"none", "null", "na", "n/a"}:
                            source_ancestor_ids.add(ancestor_id)
            duplicates = sorted(value for value, count in Counter(ids).items() if count > 1)
            if duplicates:
                message = f"{worksheet.title}: duplicate {key_name} value(s): {', '.join(duplicates[:20])}."
                (duplicate_errors if worksheet.title.lower() == "horses" else duplicate_warnings).append(message)
            sheets.append({
                "sheet": worksheet.title, "row_count": rows_count, "column_count": len(headers),
                "headers": [value for value in headers if value], "unique_key": key_name,
                "duplicate_ids": duplicates, "record_class_counts": dict(class_counts),
                "synthetic_rows": synthetic_rows, "lab_verified_rows": lab_verified_rows,
            })
    finally:
        workbook.close()

    unresolved = sorted(parent_refs - horses_ids - source_ancestor_ids)
    warnings = list(duplicate_warnings)
    if unresolved:
        warnings.append(f"{len(unresolved)} parent identifier(s) do not resolve to a horse_uid in the Horses sheet.")
    if not has_snp_matrix:
        warnings.append("No SNP genotype matrix detected; genomic analyses and population-model training will not run on workbook rows.")
    if len(row_classes) > 1:
        warnings.append("Multiple source classes are present; records will remain separately classified.")
    return {
        "filename": filename, "sheet_count": len(sheets), "total_data_rows": total_rows,
        "sheets": sheets, "record_class_counts": dict(row_classes), "has_snp_matrix": has_snp_matrix,
        "unresolved_parent_ids": unresolved[:100], "duplicate_errors": duplicate_errors,
        "duplicate_warnings": duplicate_warnings, "warnings": warnings,
    }
