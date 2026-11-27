"""Safely preserve the final research prototype as an additive source batch.

Run from backend with --dry-run first, then --apply. No canonical Horse rows are
created or modified; the import is idempotent by workbook SHA-256.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.imports.inspect import inspect_workbook
from app.imports.service import workbook_records
from app.models import AuditLog, Batch, BatchEvent, BatchFile, BatchRecord, DataSource
from app.research.dataset import FILENAME, VERSION, Dataset
from app.storage import LocalStorage


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument(
        "--apply", action="store_true", help="Commit the additive source batch."
    )
    args = parser.parse_args()
    path = args.workbook.expanduser().resolve(strict=True)
    content = path.read_bytes()
    digest = sha256(content).hexdigest()
    if path.name != FILENAME or digest != VERSION:
        raise SystemExit(
            "Only the approved release filename and SHA-256 can be imported."
        )
    report = inspect_workbook(content, filename=path.name)
    if report["duplicate_errors"]:
        raise SystemExit(
            "Import stopped: duplicate source horse IDs must be reviewed first."
        )
    classes = report["record_class_counts"]
    classification = next(iter(classes)) if len(classes) == 1 else "MIXED_EXPLICIT"
    import_key = f"workbook-sha256:{digest}"
    print(f"Workbook: {path.name} ({len(content):,} bytes)")
    print(
        f"Rows: {report['total_data_rows']:,}; sheets: {report['sheet_count']}; classes: {classes}"
    )
    print(
        f"SNP genotype matrix: {'present' if report['has_snp_matrix'] else 'not present'}"
    )
    if not args.apply:
        print(
            "Dry run only. Re-run with --apply to preserve this workbook as a separate source batch."
        )
        return

    engine = get_engine()
    with engine.connect() as connection:
        existing = connection.scalar(
            select(Batch.id).where(Batch.created_by_import_key == import_key)
        )
    if existing:
        with Session(engine) as session:
            if Dataset(session).batch != str(existing):
                raise ValueError("Published release differs from recorded import")
        print(f"Already imported as batch {existing}; no duplicate rows added.")
        return

    store = LocalStorage(get_settings().storage_dir)
    storage_key, byte_size, stored_digest = store.save_stream(
        BytesIO(content), filename=path.name
    )
    batch_id = None
    try:
        with engine.begin() as connection:
            connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
                {"key": import_key},
            )
            if connection.scalar(
                select(Batch.id).where(Batch.created_by_import_key == import_key)
            ):
                store.delete(storage_key)
                print("Another import already committed the approved workbook.")
                return
            source = DataSource(
                id=uuid4(),
                source_type="workbook",
                source_name=path.name,
                sha256=stored_digest,
                source_classification=classification,
                metadata_json={
                    "import_method": "local_research_prototype_import",
                    "warnings": report["warnings"],
                },
            )
            connection.execute(
                insert(DataSource).values(
                    id=source.id,
                    source_type=source.source_type,
                    source_name=source.source_name,
                    source_uri=source.source_uri,
                    sha256=source.sha256,
                    source_classification=source.source_classification,
                    metadata_json=source.metadata_json,
                )
            )
            batch = Batch(
                id=uuid4(),
                name="Arabian Horse Master Dataset — Final Research Prototype",
                source=path.name,
                data_classification=classification,
                status="Imported",
                validation_status="Needs Review",
                dataset_version=digest[:16],
                record_count=report["total_data_rows"],
                validation_report={
                    "status": "Needs Review",
                    "errors": [],
                    "warnings": report["warnings"],
                    "files": [
                        {"filename": path.name, "kind": "xlsx", "sha256": digest}
                    ],
                    "record_class_counts": classes,
                    "has_genotypes": report["has_snp_matrix"],
                    "sheet_count": report["sheet_count"],
                },
                created_by_import_key=import_key,
            )
            connection.execute(
                insert(Batch).values(
                    id=batch.id,
                    name=batch.name,
                    source=batch.source,
                    data_classification=batch.data_classification,
                    status=batch.status,
                    validation_status=batch.validation_status,
                    dataset_version=batch.dataset_version,
                    uploaded_by=None,
                    record_count=batch.record_count,
                    validation_report=batch.validation_report,
                    created_by_import_key=import_key,
                )
            )
            file = BatchFile(
                id=uuid4(),
                batch_id=batch.id,
                original_filename=path.name,
                data_source_id=source.id,
                storage_key=storage_key,
                media_kind="workbook",
                byte_size=byte_size,
                sha256=digest,
            )
            connection.execute(
                insert(BatchFile).values(
                    id=file.id,
                    batch_id=file.batch_id,
                    original_filename=file.original_filename,
                    data_source_id=file.data_source_id,
                    storage_key=file.storage_key,
                    media_kind=file.media_kind,
                    byte_size=file.byte_size,
                    sha256=file.sha256,
                )
            )
            batch_id = batch.id
            chunk: list[dict] = []
            imported = 0
            for item in workbook_records(content):
                chunk.append({"batch_id": batch.id, "source_file_id": file.id, **item})
                if len(chunk) == 1000:
                    connection.execute(insert(BatchRecord), chunk)
                    imported += len(chunk)
                    chunk.clear()
            if chunk:
                connection.execute(insert(BatchRecord), chunk)
                imported += len(chunk)
            with Session(bind=connection) as session:
                projection = Dataset(session)
                if sum(projection.counts.values()) != imported:
                    raise ValueError("Published release and imported rows differ")
            event = BatchEvent(
                id=uuid4(),
                batch_id=batch.id,
                actor_user_id=None,
                event_type="batch.source_imported",
                status="Imported",
                details={
                    "rows": imported,
                    "canonical_horse_records_created": 0,
                    "sha256": digest,
                },
            )
            connection.execute(
                insert(BatchEvent).values(
                    id=event.id,
                    batch_id=event.batch_id,
                    actor_user_id=None,
                    event_type=event.event_type,
                    status=event.status,
                    details=event.details,
                )
            )
            audit = AuditLog(
                id=uuid4(),
                actor_user_id=None,
                action="batch.source.import",
                entity_type="batch",
                entity_id=str(batch.id),
                after_value={
                    "rows": imported,
                    "sha256": digest,
                    "classification": classification,
                },
                source="Local maintenance import",
            )
            connection.execute(
                insert(AuditLog).values(
                    id=audit.id,
                    actor_user_id=None,
                    action=audit.action,
                    entity_type=audit.entity_type,
                    entity_id=audit.entity_id,
                    before_value=None,
                    after_value=audit.after_value,
                    source=audit.source,
                )
            )
        print(
            f"Imported batch: {batch_id}; source rows: {imported:,}; canonical horses created: 0."
        )
    except Exception:
        store.delete(storage_key)
        raise


if __name__ == "__main__":
    main()
