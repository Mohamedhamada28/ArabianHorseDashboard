"""Load a pinned research release. P10 is restricted to a local staging database."""

import argparse
import hashlib
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import psycopg
from openpyxl import load_workbook
from psycopg.types.json import Jsonb
from validate_p10 import FIELDS, require, validate

P5 = "00cdc05709d998d16b6173306bbdc017d23b991fa529ad401d530ee0a9964d0a"
P10 = "28551163d2fce700f6d037b51383bb6ca0f58ac53ff8c2869a04200163b0ba59"
SQLITE = "f4f5a425762220fea94c2165a39faca76565ac1064507a00282ebfae4a9a9779"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(pg, source, book):
    pg.execute("SELECT pg_advisory_xact_lock(100010)")
    existing = pg.execute(
        "SELECT excel_hash,sqlite_hash FROM p10.release_manifest WHERE version='P10'"
    ).fetchone()
    if existing:
        require(existing == (P10, SQLITE), "Release fingerprint conflict")
    else:
        for table in FIELDS:
            with pg.cursor().copy(f"COPY p10.{table} FROM STDIN") as stream:
                for row in source.execute(f"SELECT * FROM {table}"):
                    stream.write_row(row)
        for sheet in book:
            rows = iter(sheet.values)
            header = next(rows)
            require(
                len(set(header)) == len(header) and all(header),
                f"Invalid headers in {sheet.title}",
            )
            table = (
                "synthetic_rows"
                if sheet.title.startswith(("Synthetic_", "ML_"))
                else "workbook_rows"
            )
            with pg.cursor().copy(f"COPY p10.{table} FROM STDIN") as stream:
                for i, row in enumerate(rows, 2):
                    stream.write_row((sheet.title, i, Jsonb(dict(zip(header, row)))))
        pg.execute(
            "INSERT INTO p10.release_manifest VALUES ('P10',%s,%s)", (P10, SQLITE)
        )
    validate(pg, source, book)
    return "existing release verified" if existing else "staged and verified"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--sqlite", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    version = digest(args.workbook)
    if version == P5:
        subprocess.run(
            [
                sys.executable,
                Path(__file__).with_name("import_research_prototype.py"),
                args.workbook,
                "--apply" if args.apply else "--dry-run",
            ],
            check=True,
        )
        return
    require(
        version == P10 and args.sqlite and digest(args.sqlite) == SQLITE,
        "Unrecognized release files",
    )
    require(args.apply, "Pass --apply for isolated staging")
    with (
        closing(
            sqlite3.connect(
                args.sqlite.resolve().as_uri() + "?mode=ro&immutable=1", uri=True
            )
        ) as source,
        closing(load_workbook(args.workbook, read_only=True, data_only=True)) as book,
        psycopg.connect(os.environ["P10_STAGE_DSN"]) as pg,
    ):
        require(
            pg.info.dbname == "p10_stage"
            and pg.info.host in ("127.0.0.1", "localhost", "::1"),
            "Local p10_stage required",
        )
        print(load(pg, source, book))


if __name__ == "__main__":
    main()
