"""Compare every imported source row to the supplied original and validate the science."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.imports.service import workbook_records
from app.models import BatchRecord
from app.research.dataset import FILENAME, VERSION, dataset
from app.research.training import training_arrays


def verify(path):
    content = path.read_bytes()
    if path.name != FILENAME or hashlib.sha256(content).hexdigest() != VERSION:
        raise ValueError("Workbook does not match the approved release.")
    d = dataset()
    schema = defaultdict(lambda: defaultdict(Counter))
    counts = Counter()
    with Session(get_engine()) as session:
        iterator = iter(())
        previous = None
        for row in workbook_records(content):
            sheet = row["source_sheet"]
            if previous != sheet:
                if previous and next(iterator, None) is not None:
                    raise ValueError(f"Extra PostgreSQL rows in {previous}")
                query = (
                    select(BatchRecord.source_row_number, BatchRecord.raw_values)
                    .where(
                        BatchRecord.batch_id == UUID(d.batch),
                        BatchRecord.source_sheet == sheet,
                    )
                    .order_by(BatchRecord.source_row_number)
                )
                iterator = iter(session.execute(query.execution_options(yield_per=500)))
                previous = sheet
            stored = next(iterator, None)
            if (
                not stored
                or stored[0] != row["source_row_number"]
                or stored[1] != row["raw_values"]
            ):
                raise ValueError(
                    f"Source mismatch at {sheet} row {row['source_row_number']}"
                )
            counts[sheet] += 1
            for key, value in stored[1].items():
                schema[sheet][key][type(value).__name__] += 1
        if next(iterator, None) is not None or counts != d.counts:
            raise ValueError("Workbook / database row counts differ")
    stage2 = Counter()
    for uid in d.horses:
        r = d.individual(uid)
        if r["status"] == "REVIEW REQUIRED" or (
            r["reference"] is not None and r["coi"] is None
        ):
            raise ValueError(f"Stage 2 disagreement for {uid}")
        stage2[r["status"]] += 1
    x, _, groups = training_arrays(d)
    return {
        "sha256": VERSION,
        "rows": sum(counts.values()),
        "counts": counts,
        "schema": schema,
        "stage2": stage2,
        "p5_cases": len(x),
        "families": len(set(groups)),
        "batch": d.batch,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = verify(args.workbook)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print({k: v for k, v in result.items() if k not in ("schema", "counts")})
