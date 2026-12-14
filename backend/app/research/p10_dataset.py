"""Pinned P10 read model. Scoped trees with a documentary identity overlay."""

from collections import Counter, defaultdict

from sqlalchemy import text

from app.research.dataset import Dataset, unique
from app.research.science import coefficient
from app.research.identity_candidates import identity_candidates

VERSION = "28551163d2fce700f6d037b51383bb6ca0f58ac53ff8c2869a04200163b0ba59"
FILENAME = "Arabian_Horse_P10_Final_Academic_Dataset.xlsx"


class P10Dataset(Dataset):
    version = VERSION
    filename = FILENAME

    def __init__(self, session):
        self.batch = session.scalar(
            text("SELECT excel_hash FROM p10.release_manifest WHERE version='P10'")
        )
        if self.batch != VERSION:
            raise ValueError("P10 manifest mismatch")

        def rows(sheet, synthetic=False):
            table = "synthetic_rows" if synthetic else "workbook_rows"
            return list(
                session.scalars(
                    text(
                        f"SELECT payload FROM p10.{table} WHERE sheet=:sheet ORDER BY row_no"
                    ),
                    {"sheet": sheet},
                )
            )

        self.counts = dict(
            session.execute(
                text(
                    "SELECT sheet,count(*) FROM (SELECT sheet FROM p10.workbook_rows UNION ALL SELECT sheet FROM p10.synthetic_rows) s GROUP BY sheet"
                )
            ).all()
        )
        self.horses = unique(rows("Horses_Import"), "Horse_ID")
        self.sim = unique(rows("Synthetic_Horses", True), "Sim_Horse_ID")
        self.benchmark = unique(rows("Synthetic_ML_Benchmark", True), "Scenario_ID")
        self.reference = {
            r["Horse_ID"]: dict(
                r,
                COI_Value=r["COI_tabular_fraction"],
                Pedigree_Completeness=100 * r["Completeness_fraction"],
            )
            for r in rows("COI_Import")
        }
        self.clinical = {
            (r["Horse_ID"], r["Condition"]): r["Test_Status"]
            for r in rows("Clinical_Import")
        }
        self.scenarios = defaultdict(dict)
        for r in rows("Genetic_Scenarios"):
            self.scenarios[r["Horse_ID"]][r["Disease"]] = r
        self.priors = unique(rows("Prior_Assumptions"), "Condition")
        self.conditions = {
            r["Condition"]: dict(
                r,
                Disease_Name=r["Disease"],
                Variant_Detail=r["Variant_or_gene"] + " · " + r["Scope"],
                P3_Reference_Source=r["URL"],
            )
            for r in rows("Disease_Reference")
        }
        self.reviews = defaultdict(list)
        for r in rows("Review_Disposition"):
            self.reviews[r["Entity_ID"]].append(
                {k: r[k] for k in ("Entity_ID", "Issue", "Final_disposition", "Status")}
            )
        self.archive = {
            "P4_Group_CV": [],
            "P5_ML_Evaluation": [],
            "P5_Quality_Gates": [
                {
                    "QUALITY_GATE": r["Check"],
                    "STATUS": r["Status"],
                    "METHOD_OR_EVIDENCE": r["Scope / limitation"],
                }
                for r in rows("Final_Validation")
            ],
        }
        self.disputes = []
        self.alias = {}
        self.p1 = {}
        self.slots = defaultdict(dict)
        self.graphs = defaultdict(dict)
        for root, uid in session.execute(
            text("SELECT root_id,node_id FROM p10.local_nodes")
        ):
            self.graphs[root][uid] = [None, None]
        for root, child, role, parent in session.execute(
            text("SELECT root_id,child_id,role,parent_id FROM p10.local_edges")
        ):
            self.graphs[root][child][int(role == "D")] = parent
        for root, pos, uid, name, status, source in session.execute(
            text(
                "SELECT horse_id,position,ancestor_id,ancestor_name,status,source FROM p10.pedigree_positions"
            )
        ):
            self.slots[root][pos] = {
                "Ancestor_ID": uid,
                "P1_Analysis_Ancestor_ID": uid,
                "Ancestor_Name": name,
                "Verification_Status": status,
                "Source": source
                if source and source.startswith("https://")
                else "Workbook pedigree record",
            }

        self.statistics = {
            "registries": dict(Counter(r["Registry"] for r in self.horses.values())),
            "coi_status": dict(Counter(r["Status"] for r in self.reference.values())),
            "coi_distribution": dict(
                Counter(
                    "Withheld"
                    if r["COI_Value"] is None
                    else "Zero under founder assumptions"
                    if r["COI_Value"] == 0
                    else "Positive"
                    for r in self.reference.values()
                )
            ),
            "genetic_evidence": dict(
                Counter(
                    r["Scenario_Type"]
                    for group in self.scenarios.values()
                    for r in group.values()
                )
            ),
            "mean_completeness_percent": sum(
                r["Pedigree_Completeness"] for r in self.reference.values()
            )
            / len(self.reference),
        }

        from app.research.global_identity import IdentityIndex
        self.identities = IdentityIndex(self)
        from app.research.ancestor_evidence import enrich
        enrich(self.identities, rows("P7_Applied_Patches"))
        from app.research.canonical import install
        install(self, rows)

    def horse(self, hid):
        if hid not in self.horses:
            return super().horse(hid)
        r = self.horses[hid]
        year = str(r["DOB"])[:4]
        return {
            "id": hid,
            "name": r["Name_English"],
            "arabic": r["Name_Arabic"],
            "sex": r["Sex"],
            "registration": r["Registration"],
            "year": int(year) if year.isdecimal() else None,
            "registry": r["Registry"],
            "source": r["Registry"],
            "evidence": "REAL RECORD",
            "verification": self.reference[hid]["Status"],
        }

    def graph(self, hid):
        return self.graphs[hid] if hid in self.horses else super().graph(hid)

    def individual(self, hid):
        r = self.reference[hid]
        base = {
            "reference": r["COI_Value"],
            "reference_status": r.get("archive_status",r["Status"]),
            "completeness": r["Pedigree_Completeness"],
            "assumptions": r["Caution"],
            "coi": None,
            "paths": [],
            "status": r["Status"],
        }
        if r["COI_Value"] is None:
            return base
        return {**base, **coefficient(hid, self.graph(hid)), "status": r["Status"]}

    def identity_scenario(self, sire, dam):
        from app.research.identity_scenario import conditional_coi
        pair=self.identities.pair(sire,dam)
        if pair.get("identity_scope")=="Documented" or self.identities.direct(sire,dam):
            return pair
        return conditional_coi(sire, dam, self.graphs, self.slots, self.reference, self.reviews)

    def prospective(self, sire, dam):
        if sire in self.sim and dam in self.sim:
            return super().prospective(sire, dam)
        a, b = self.horse(sire), self.horse(dam)
        if a["sex"] != "Stallion" or b["sex"] != "Mare" or sire == dam:
            raise ValueError("Select a distinct stallion and mare.")
        return {
            "sire": a,
            "dam": b,
            **self.identities.pair(sire, dam),
            "identity_candidates": identity_candidates(
                self.graph(sire), self.graph(dam), self.slots[sire], self.slots[dam]
            ),
            "completeness": [
                self.reference[h]["Pedigree_Completeness"] for h in (sire, dam)
            ],
        }
