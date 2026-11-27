"""Compare P10 PostgreSQL projections with independent workbook fields and SQLite."""

import math
from itertools import zip_longest

# Workbook field order for each normalized SQLite/PostgreSQL relation.
FIELDS = {
    "horses": (
        "Horses_Import",
        "Horse_ID Name_English Registration Registry Analysis_Status Duplicate_Flag",
        1,
    ),
    "local_nodes": ("Local_Nodes", "Root_ID Node_ID Name Is_Root Status", 2),
    "local_edges": ("Local_Edges", "Root_ID Child_ID Role Parent_ID Status", 3),
    "pedigree_positions": (
        "Pedigree_Import",
        "Horse_ID Position Generation Ancestor_ID Ancestor_Name Status Source",
        2,
    ),
    "coi": (
        "COI_Import",
        "Horse_ID Known_Positions Completeness_fraction COI_tabular_fraction COI_recursive_fraction Status",
        1,
    ),
    "genetics": (
        "Genetic_Scenarios",
        "Horse_ID Disease Actual_DNA_Status P_Clear P_Carrier P_Affected Scenario_Type",
        2,
    ),
    "clinical": (
        "Clinical_Import",
        "Horse_ID Condition Test_Status Evidence_Status",
        2,
    ),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def equal(a, b):
    if isinstance(a, float) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-14, abs_tol=1e-15)
    return a == b


def validate(pg, sqlite, book):
    for table, (sheet, fields, key_size) in FIELDS.items():
        normalized = {r[:key_size]: r for r in pg.execute(f"SELECT * FROM p10.{table}")}
        source = sqlite.execute(f"SELECT * FROM {table}")
        count = 0
        for row in source:
            require(
                normalized.get(row[:key_size]) == row,
                f"SQLite mismatch: {table} {row[:key_size]}",
            )
            count += 1
        require(count == len(normalized), f"SQLite count mismatch: {table}")
        rows = iter(book[sheet].values)
        header = next(rows)
        indices = [header.index(f) for f in fields.split()]
        for record in rows:
            row = [record[i] for i in indices]
            if table == "pedigree_positions" and row[3] == "UNKNOWN":
                row[3] = None
            key = tuple(row[:key_size])
            target = normalized.pop(key, ())
            require(
                len(target) == len(row)
                and all(equal(a, b) for a, b in zip(row, target)),
                f"Workbook mismatch: {table} {key}",
            )
        require(not normalized, f"Missing workbook keys: {table}")
    for sheet in book:
        table = (
            "synthetic_rows"
            if sheet.title.startswith(("Synthetic_", "ML_"))
            else "workbook_rows"
        )
        saved = pg.execute(
            f"SELECT row_no,payload FROM p10.{table} WHERE sheet=%s ORDER BY row_no",
            (sheet.title,),
        )
        rows = iter(sheet.values)
        header = next(rows)
        for row_no, (record, stored) in enumerate(zip_longest(rows, saved), 2):
            require(
                record is not None and stored == (row_no, dict(zip(header, record))),
                f"Raw mismatch: {sheet.title} row {row_no}",
            )
    for table, expected in zip(FIELDS, (1639, 44850, 44628, 49170, 1639, 6556, 6556)):
        require(
            pg.execute(f"SELECT count(*) FROM p10.{table}").fetchone()[0] == expected,
            f"Count: {table}",
        )
    require(
        pg.execute(
            "SELECT count(*) FROM p10.clinical WHERE actual_status='UNKNOWN'"
        ).fetchone()[0]
        == 6556,
        "Clinical status",
    )
    coi = pg.execute(
        "SELECT horse_id,coi_tabular,coi_recursive FROM p10.coi WHERE status LIKE 'BLOCKED%'"
    ).fetchall()
    require(
        set(coi)
        == {
            (x, None, None)
            for x in ("AHF-00382", "AHF-00396", "AHF-00403", "AHF-00427")
        },
        "Blocked COI",
    )
    require(
        pg.execute(
            "SELECT coi_tabular,coi_recursive,status FROM p10.coi WHERE horse_id='AHF-00328'"
        ).fetchone()
        == (0.25, 0.25, "CERT_LOCAL_IDENTITY_SCENARIO"),
        "Conditional COI",
    )
