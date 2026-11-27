"""Indexed, read-only projection of the approved PostgreSQL source batch."""

from collections import Counter, defaultdict
from functools import lru_cache
from threading import Lock

from sqlalchemy import column, create_engine, func, select, table
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.research.science import CONDITIONS, TOLERANCE, coefficient, local_graph

FILENAME = "Arabian_Horse_Master_Dataset_FINAL_Research_Prototype.xlsx"
VERSION = "00cdc05709d998d16b6173306bbdc017d23b991fa529ad401d530ee0a9964d0a"
EXPECTED = {
    "Horses": 1639,
    "Pedigree": 47637,
    "Genetic_Health": 9854,
    "COI": 1639,
    "Disease_Classification": 4,
    "P1_Review_Queue": 387,
    "P5_Sim_Horses": 2160,
    "P5_Sim_Pedigree": 2880,
    "P5_Mating_Benchmark": 1200,
    "P5_Family_Cohorts": 30,
}
LOCK = Lock()


def unique(rows, key):
    out = {row[key]: row for row in rows}
    if None in out or "" in out or len(out) != len(rows):
        raise ValueError(f"Missing or duplicate {key}")
    return out


class Dataset:
    def __init__(self, session):
        release = table(
            "research_release_rows",
            column("batch_id"),
            column("source_sheet"),
            column("source_row_number"),
            column("raw_values"),
        ).c
        batch = session.execute(select(release.batch_id).distinct()).scalar_one()
        self.batch = str(batch)
        q = select(release.source_sheet, func.count()).where(release.batch_id == batch)
        self.counts = dict(session.execute(q.group_by(release.source_sheet)).all())
        if len(self.counts) != 28 or any(
            self.counts.get(k) != v for k, v in EXPECTED.items()
        ):
            raise ValueError(
                "Approved workbook coverage differs from its release manifest."
            )

        def rows(sheet):
            return list(
                session.scalars(
                    select(release.raw_values)
                    .where(release.batch_id == batch, release.source_sheet == sheet)
                    .order_by(release.source_row_number)
                )
            )

        self.horses = unique(rows("Horses"), "Horse_ID")
        self.ancestors = unique(rows("P1_Ancestor_Registry"), "Ancestor_ID")
        self.p1 = {
            (r["Child_Ancestor_ID"], r["Parent_Role"]): r
            for r in rows("P1_Parent_Edges")
        }
        self.reviews = defaultdict(list)
        for row in rows("P1_Review_Queue"):
            self.reviews[row["Entity_ID"]].append(row)
        self.slots = defaultdict(dict)
        for row in rows("Pedigree"):
            hid, pos = row["Horse_ID"], row["Pedigree_Position"]
            if (
                hid not in self.horses
                or not pos
                or set(pos) - set("SD")
                or len(pos) != int(row["Generation"])
                or len(pos) > 4
                or pos in self.slots[hid]
            ):
                raise ValueError("Invalid or duplicated pedigree position")
            aid = row["P1_Analysis_Ancestor_ID"]
            if aid and aid not in self.ancestors:
                raise ValueError(f"Unresolved analysis ancestor {aid}")
            self.slots[hid][pos] = row
        if len(self.p1) != self.counts["P1_Parent_Edges"]:
            raise ValueError("Duplicate P1 parent role")
        for slots in self.slots.values():
            for pos, row in slots.items():
                child = slots.get(pos[:-1], {}).get("P1_Analysis_Ancestor_ID")
                parent = row["P1_Analysis_Ancestor_ID"]
                if child and parent:
                    edge = self.p1[child, pos[-1]]
                    if edge["P1_Parent_ID"] != parent or edge[
                        "P1_Edge_Decision"
                    ] not in {
                        "UNANIMOUS_INTERNAL_EVIDENCE",
                        "PROVISIONAL_STRONG_PARENT_CONSENSUS",
                    }:
                        raise ValueError(
                            "An eligible pedigree position contradicts its P1 decision"
                        )
        self.reference = unique(rows("COI"), "Horse_ID")
        self.conditions = unique(rows("Disease_Classification"), "Condition_Code")
        self.clinical = {}
        for row in rows("Genetic_Health"):
            if (
                row["P3_Record_Role"]
                == "CANONICAL_REAL_DISEASE_STATUS_PLUS_SIM_OVERLAY"
            ):
                key = row["Horse_ID"], row["P3_Condition_Code"]
                if key in self.clinical or row["P3_Real_Genotype"] != "UNKNOWN":
                    raise ValueError(
                        "Unexpected clinical evidence in this pinned release"
                    )
                self.clinical[key] = row["P3_Real_Genotype"]
        if set(self.clinical) != {(hid, c) for hid in self.horses for c in CONDITIONS}:
            raise ValueError("Incomplete canonical disease-status coverage")
        self.sim = unique(rows("P5_Sim_Horses"), "Sim_Horse_ID")
        self.families = unique(rows("P5_Family_Cohorts"), "Family_ID")
        edges = {
            (r["Sim_Horse_ID"], r["Sim_Parent_ID"], r["Relationship"])
            for r in rows("P5_Sim_Pedigree")
        }
        expected = set()
        for hid, r in self.sim.items():
            if hid in self.horses or r["Family_ID"] not in self.families:
                raise ValueError("Invalid synthetic identity")
            for role in ("Sire", "Dam"):
                pid = r[f"Sim_{role}_ID"]
                if pid:
                    p = self.sim[pid]
                    if (
                        p["Family_ID"] != r["Family_ID"]
                        or p["Generation"] >= r["Generation"]
                        or p["Sex"] != ("M" if role == "Sire" else "F")
                    ):
                        raise ValueError("Invalid simulated parent")
                    expected.add((hid, pid, role.upper()))
        if edges != expected or len(edges) != self.counts["P5_Sim_Pedigree"]:
            raise ValueError("Simulation edges disagree with horse identities")
        self.benchmark = unique(rows("P5_Mating_Benchmark"), "Scenario_ID")
        self.scenarios = unique(rows("Mating_Scenarios"), "Scenario_ID")
        self.disputes = [
            r
            for r in self.scenarios.values()
            if "DIVERGES" in str(r["P3_Stage2_COI_Alignment"])
        ]
        self.archive = {
            sheet: rows(sheet)
            for sheet in (
                "P1_Overview",
                "P4_Group_CV",
                "P5_ML_Evaluation",
                "P5_Quality_Gates",
                "P5_Method_Dictionary",
                "P5_Sim_Overrides",
                "P5_Executive_Summary",
            )
        }
        if set(self.reference) != set(self.horses) or set(self.conditions) != set(
            CONDITIONS
        ):
            raise ValueError("Reference scope differs from the signed-off release")
        gates = Counter(r["STATUS"] for r in self.archive["P5_Quality_Gates"])
        if gates != {
            "PASS": 10,
            "OPEN_EXTERNAL_EVIDENCE": 4,
            "PASS__SIMULATED": 1,
            "PASS__SYNTHETIC_ONLY": 1,
            "NOT_CLAIMED": 1,
        }:
            raise ValueError("The workbook quality gate manifest has changed")
        self.alias = {}
        # Registration numbers can be reused across registries. Resolve only unique EAHS
        # registrations with corroborating identical source name and a single registry record.
        reg = lambda v: str(v or "").strip().casefold()
        identity = defaultdict(list)
        for aid, a in self.ancestors.items():
            identity[reg(a["Official_Registration_Number_If_Unambiguous"])].append(
                (aid, reg(a["Preferred_Source_Name"]))
            )
        counts = Counter(reg(h["Registration_Number"]) for h in self.horses.values())
        for hid, h in self.horses.items():
            number = reg(h["Registration_Number"])
            matches = identity[number]
            if (
                number.isdigit()
                and h["Registry"].startswith("EAHS")
                and counts[number] == 1
                and len(matches) == 1
                and matches[0][1] == reg(h["Horse_Name_English"])
            ):
                self.alias[hid] = matches[0][0]

    def horse(self, hid):
        if hid in self.horses:
            r = self.horses[hid]
            return {
                "id": hid,
                "name": r["Horse_Name_English"],
                "arabic": r["Horse_Name_Arabic"],
                "sex": r["Sex"],
                "registration": r["Registration_Number"],
                "year": r["Birth_Year"],
                "registry": r["Registry"],
                "source": r["Data_Source"],
                "evidence": "REAL RECORD",
                "verification": r["Verification_Status"],
            }
        r = self.sim[hid]
        return {
            "id": hid,
            "name": hid,
            "arabic": "",
            "sex": "Stallion" if r["Sex"] == "M" else "Mare",
            "registration": None,
            "year": None,
            "family": r["Family_ID"],
            "evidence": "SYNTHETIC",
        }

    def graph(self, hid):
        if hid in self.horses:
            return local_graph(hid, self.slots[hid])[0]
        graph = {}

        def visit(node):
            if node not in graph:
                r = self.sim[node]
                graph[node] = [r["Sim_Sire_ID"], r["Sim_Dam_ID"]]
                for parent in graph[node]:
                    if parent:
                        visit(parent)

        visit(hid)
        return graph

    def individual(self, hid):
        ref = self.reference[hid]
        value = ref["COI_Value"]
        result = {
            "reference": value,
            "reference_status": ref["COI_Status"],
            "completeness": ref["Pedigree_Completeness"],
            "assumptions": ref["P2_Assumptions_And_Limits"],
            "coi": None,
            "paths": [],
        }
        if value is None or "NOT_CALCULABLE" in ref["COI_Status"]:
            return dict(result, status="NOT CALCULABLE")
        graph = self.graph(hid)
        if not all(graph[hid]):
            return dict(result, status="NOT CALCULABLE")
        try:
            calc = coefficient(hid, graph)
        except ValueError as e:
            return dict(result, status="REVIEW REQUIRED", reason=str(e))
        if abs(calc["coi"] - float(value)) > TOLERANCE:
            return dict(result, status="REVIEW REQUIRED", computed=calc["coi"])
        return {**result, **calc}

    def prospective(self, sire, dam):
        a, b = self.horse(sire), self.horse(dam)
        if (
            sire == dam
            or a["sex"] != "Stallion"
            or b["sex"] != "Mare"
            or a["evidence"] != b["evidence"]
        ):
            raise ValueError(
                "Choose a stallion and a distinct mare from the same cohort type."
            )
        parents = {}
        id_map = {h: self.alias[h] for h in (sire, dam) if h in self.alias}
        sources = [self.graph(h) for h in (sire, dam)]
        shared = sorted(
            {id_map.get(k, k) for k in sources[0]}
            & {id_map.get(k, k) for k in sources[1]}
        )
        base = {
            "sire": a,
            "dam": b,
            "shared": shared,
            "coi": None,
            "paths": [],
            "kinship": None,
            "additive": None,
            "completeness": [
                self.reference[h]["Pedigree_Completeness"]
                if h in self.reference
                else None
                for h in (sire, dam)
            ],
            "assumptions": "Within the recorded scope, unlinked founders are modeled as unrelated and non-inbred.",
        }
        if sire in self.horses:
            base["assumptions"] += (
                " Each parent contributes up to four recorded generations. "
                "Direct identity between studbook and ancestor namespaces requires a unique "
                "EAHS registration with a corroborating name. Unlinked identities or deeper "
                "ancestors can change this estimate."
            )
        pair = (id_map.get(sire, sire), id_map.get(dam, dam))
        for r in self.disputes:
            if pair == (r["Sire_ID"], r["Dam_ID"]):
                return dict(base, status="REVIEW REQUIRED", reason=r["Scenario_ID"])
        for hid, graph in zip((sire, dam), sources):
            if hid in self.horses and self.individual(hid)["coi"] is None:
                return dict(
                    base,
                    status="NOT CALCULABLE",
                    reason=f"Insufficient or disputed ancestry for {hid}",
                )
            for node, links in graph.items():
                dest = parents.setdefault(id_map.get(node, node), [None, None])
                for side, link in enumerate(links):
                    if link and dest[side] not in (None, link):
                        return dict(
                            base,
                            status="REVIEW REQUIRED",
                            reason=f"Conflicting parent of {node}",
                        )
                    if link:
                        dest[side] = link
        parents["offspring"] = pair
        try:
            result = coefficient("offspring", parents)
        except ValueError as e:
            return dict(base, status="REVIEW REQUIRED", reason=str(e))
        return {
            **base,
            **result,
            "kinship": result["coi"],
            "additive": 2 * result["coi"],
        }


@lru_cache(maxsize=1)
def _load(version):
    if version == "P10":
        from app.research.p10_dataset import P10Dataset
        url = get_settings().p10_read_url
        if not url:
            raise ValueError("P10 read connection required")
        engine = create_engine(url,connect_args={"options":"-c default_transaction_read_only=on"})
        try:
            with Session(engine) as session:
                return P10Dataset(session)
        finally:
            engine.dispose()
    if version != "P5":
        raise ValueError("Unknown research release")
    with Session(get_engine()) as session:
        return Dataset(session)


def dataset():
    with LOCK:
        return _load(get_settings().research_release)
