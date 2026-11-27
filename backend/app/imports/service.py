from collections.abc import Iterator
from datetime import date, datetime, time
from io import BytesIO
from typing import Any

from openpyxl import load_workbook

from app.imports.inspect import UNIQUE_KEYS, _source_class, _text


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    return value


def workbook_records(content: bytes) -> Iterator[dict[str, Any]]:
    """Yield every non-empty workbook row without mapping it into canonical records."""
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    try:
        for worksheet in workbook.worksheets:
            rows = worksheet.iter_rows(values_only=True)
            headers = [_text(value) for value in next(rows, ())]
            normalized = [header.lower() for header in headers]
            key_name = UNIQUE_KEYS.get(worksheet.title.lower())
            if worksheet.title.lower() == "horses" and (not key_name or key_name not in normalized) and "horse_id" in normalized:
                key_name = "horse_id"
            key_index = normalized.index(key_name) if key_name in normalized else None
            for excel_row, values in enumerate(rows, start=2):
                if not any(value is not None and _text(value) for value in values):
                    continue
                raw_values = {header: _json_value(values[index]) for index, header in enumerate(headers) if header and index < len(values)}
                normalized_values = {key: raw_values.get(headers[index]) for index, key in enumerate(normalized) if key and index < len(headers)}
                record_key = _text(values[key_index]) if key_index is not None and key_index < len(values) else ""
                source_verification = _text(normalized_values.get("evidence_status") or normalized_values.get("verification_status"))
                data_classification = _source_class(worksheet.title, normalized_values)
                if data_classification == "REGISTRY_VERIFIED":
                    verification_status = "Verified"
                elif "SYNTHETIC" in data_classification or "DEMO" in data_classification:
                    verification_status = "Synthetic"
                else:
                    verification_status = source_verification or "Needs Review"
                # The database status column is intentionally compact; preserve
                # the complete source wording inside raw_values for provenance.
                verification_status = verification_status[:120]
                yield {
                    "source_sheet": worksheet.title,
                    "source_row_number": excel_row,
                    "source_record_key": record_key or None,
                    "record_type": worksheet.title,
                    "data_classification": data_classification,
                    "verification_status": verification_status,
                    "raw_values": raw_values,
                }
    finally:
        workbook.close()
