from itertools import product
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from app.models.identity import StableFavorite

from app.auth.dependencies import CurrentUser, SessionDep, require_permission
from app.models import AuditLog
from app.research.dataset import FILENAME, VERSION, dataset
from app.research.explanations import explain_coi
from app.research.p10_genetics import offspring_scenario
from app.research.science import CONDITIONS, inheritance, screening
from app.research.training import evaluation, infer

router = APIRouter(
    prefix="/research",
    tags=["breeding research"],
    dependencies=[Depends(require_permission("registry.read"))],
)
guest_router = APIRouter(prefix="/guest/research", tags=["public research"])

Dose = Annotated[int, Field(strict=True, ge=0, le=2)]
Condition = Literal["CA", "LFS", "SCID", "OAAM1"]


class Cross(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condition: Condition
    sire: Dose | None = None
    dam: Dose | None = None


class Mating(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sire: str = Field(min_length=1, max_length=120)
    dam: str = Field(min_length=1, max_length=120)
    mode: Literal["real", "synthetic", "hypothetical"]
    assume_independent_genotypes: bool = False
    assume_workbook_identities: bool = False
    dosages: dict[Condition, tuple[Dose | None, Dose | None]] | None = None


@router.get("/summary")
@guest_router.get("/summary")
def summary():
    d = dataset()
    return {
        "release": "P10" if hasattr(d, "version") else "P5",
        "filename": getattr(d, "filename", FILENAME),
        "version": getattr(d, "version", VERSION),
        "counts": d.counts,
        "identity_registry": getattr(getattr(d,"identities",None),"stats",None),
        "identity_evaluation": getattr(getattr(d,"identities",None),"evaluation",{}),
        "clinical": len(d.clinical),
        "statistics": getattr(d, "statistics", {}),
        "verified_genotypes": sum(x != "UNKNOWN" for x in d.clinical.values()),
        "issues": [r["Scenario_ID"] for r in d.disputes],
        "conditions": d.conditions,
        "quality_gates": d.archive["P5_Quality_Gates"],
        "scenario_reviews": [
            {
                "scenario": row["Scenario_ID"],
                "sire": row["Sire_ID"],
                "dam": row["Dam_ID"],
                "status": "REVIEW REQUIRED",
                "basis": row["P3_Stage2_COI_Alignment"],
            }
            for row in d.disputes
        ],
        "disputed_horses": [
            k for k, r in d.reference.items() if r["COI_Value"] is None
        ],
    }


@router.get("/horses")
@guest_router.get("/horses")
def horses(
    q: str = Query("", max_length=160),
    cohort: Literal["real", "synthetic"] = "real",
    role: Literal["all", "sire", "dam"] = "all",
    min_coi: float | None = Query(None, ge=0, le=1),
    max_coi: float | None = Query(None, ge=0, le=1),
    min_complete: float = Query(0, ge=0, le=100),
    evidence: Literal[
        "all", "blocked", "conditional", "reported", "unknown_clinical"
    ] = "all",
    offset: int = Query(0, ge=0),
):
    d = dataset()
    source = d.sim if cohort == "synthetic" else d.horses
    matches = []
    for uid in source:
        h = d.horse(uid)
        if role != "all" and h["sex"] != {"sire": "Stallion", "dam": "Mare"}[role]:
            continue
        ref = d.reference.get(uid, {})
        f = ref.get("COI_Value")
        if (
            min_coi is not None
            and (f is None or f < min_coi)
            or max_coi is not None
            and (f is None or f > max_coi)
        ):
            continue
        if min_complete and (ref.get("Pedigree_Completeness") or 0) < min_complete:
            continue
        if evidence == "blocked" and (not ref or f is not None):
            continue
        if (
            evidence == "conditional"
            and ref.get("Status") != "CERT_LOCAL_IDENTITY_SCENARIO"
        ):
            continue
        if evidence == "reported" and (
            not hasattr(d, "version")
            or not any(
                r["Scenario_Type"] == "FORWARD_FIXED_REPORT_SCENARIO"
                for r in d.scenarios.get(uid, {}).values()
            )
        ):
            continue
        if evidence == "unknown_clinical" and not all(
            d.clinical.get((uid, c)) == "UNKNOWN" for c in CONDITIONS
        ):
            continue
        if any(
            q.strip().casefold() in str(h[k] or "").casefold()
            for k in ("id", "name", "arabic", "registration")
        ):
            matches.append(h)
    matches.sort(key=lambda h: not any(q.strip().casefold() == str(h.get(k) or "").casefold()
                                       for k in ("id","registration","name","arabic")))
    return {"total": len(matches), "items": matches[offset : offset + 40]}


def real(d, uid):
    if uid not in d.horses:
        raise HTTPException(404, "Real horse ID was not found in this dataset.")


@router.get("/horses/{uid}")
@guest_router.get("/horses/{uid}")
def profile(uid: str, compare: str | None = None):
    d = dataset()
    real(d, uid)
    slots = d.slots[uid]
    sharing = set()
    if compare:
        real(d, compare)
        if compare == uid or not hasattr(d, "version"):
            sharing = (set(d.graph(uid)) - {uid}) & (set(d.graph(compare)) - {compare})
        elif hasattr(d, "identities"):
            sharing = set(d.identities.pair(uid, compare)["shared"])
    positions = []
    for depth in range(1, 5):
        for parts in product("SD", repeat=depth):
            pos = "".join(parts)
            r = slots.get(pos, {})
            aid = r.get("P1_Analysis_Ancestor_ID")
            raw_id = r.get("Ancestor_ID")
            prior = slots.get(pos[:-1], {}).get("P1_Analysis_Ancestor_ID")
            edge = d.p1.get((prior, pos[-1]), {})
            tag = r.get("P1_Graph_Status")
            if tag == "REVIEW_EXCLUDED_FROM_APPROVED_GRAPH":
                label = (
                    "DISPUTED / EXCLUDED"
                    if d.reviews.get(raw_id)
                    or "CONTEST" in str(r.get("P1_Review_Flags"))
                    else "EXCLUDED"
                )
            elif (
                tag == "DERIVED_INTERNAL_GRAPH"
                or aid
                and (
                    edge.get("P1_Edge_Decision")
                    == "PROVISIONAL_STRONG_PARENT_CONSENSUS"
                    or "Same Ancestor" in str(r.get("Verification_Status"))
                )
            ):
                label = "INTERNALLY DERIVED"
            elif aid:
                label = (
                    "VERIFIED EVIDENCE"
                    if str(r["Verification_Status"])
                    .lower()
                    .startswith(("verified -", "externally verified -"))
                    else "SOURCE RECORD"
                )
            else:
                label = "UNKNOWN"
            positions.append(
                {
                    "position": pos,
                    "id": aid,
                    "source_id": r.get("original_id",raw_id),
                    "canonical_id": r.get("canonical_id"),
                    "identity_basis": r.get("identity_basis"),
                    "name": r.get("Ancestor_Name"),
                    "registration": r.get("Ancestor_Registration_Number"),
                    "status": label,
                    "verification": r.get("Verification_Status"),
                    "shared": bool(aid and aid in sharing),
                    "edge": edge.get("P1_Edge_Decision"),
                    "flags": r.get("P1_Review_Flags"),
                    "issues": d.reviews.get(r.get("original_id",raw_id), []),
                    "source": r.get("Source"),
                }
            )
    individual = d.individual(uid)
    return {
        "horse": d.horse(uid),
        "positions": positions,
        "genetic_scenarios": d.scenarios[uid] if hasattr(d, "version") else {},
        "cross_root_status": ("Conditional" if sharing else "Insufficient Data")
        if compare and compare != uid and hasattr(d, "version")
        else None,
        "individual": individual,
        "explanation": explain_coi(individual),
        "clinical": {c: d.clinical[uid, c] for c in CONDITIONS},
        "shared": sorted(sharing),
        "eligible": sum(bool(r["id"]) for r in positions),
        "total": len(positions),
    }


@router.get("/registry")
@guest_router.get("/registry")
def registry(q: str = Query("", max_length=160), offset: int = Query(0, ge=0), audit: bool=False):
    idx=getattr(dataset(),"identities",None)
    items=getattr(idx,"decisions",[]) if audit else getattr(idx,"records",{}).values()
    query=q.strip().casefold()
    matches=[r for r in items if not query or query in str(r).casefold()]
    if query:
        matches.sort(key=lambda r:query not in (str(r.get("local")).casefold(),str(r.get("uid")).casefold(),str(r.get("registration"))))
    return {"total":len(matches),"items":matches[offset:offset+10]}


@router.get("/reviews")
@guest_router.get("/reviews")
def reviews(q: str = Query("", max_length=160), offset: int = Query(0, ge=0)):
    d = dataset()
    rows = [
        r
        for group in d.reviews.values()
        for r in group
        if q.casefold() in str(r).casefold()
    ]
    rows.sort(key=lambda r: -(r.get("anomaly") or 0))
    return {"total": len(rows), "items": rows[offset : offset + 30]}


@router.post("/genetics")
@guest_router.post("/genetics")
def simulate(request: Cross):
    return {
        "condition": request.condition,
        "scope": dataset().conditions[request.condition]["Variant_Detail"],
        **inheritance(request.sire, request.dam),
    }


@router.get("/evaluation")
@guest_router.get("/evaluation")
def model_evaluation():
    d = dataset()
    return {
        "evaluation": evaluation(),
        "historical_p4": d.archive["P4_Group_CV"],
        "historical_p5": d.archive["P5_ML_Evaluation"],
    }


@router.get("/benchmark")
@guest_router.get("/benchmark")
def benchmark(q: str = Query("", max_length=120), offset: int = Query(0, ge=0)):
    rows = [
        r for uid, r in dataset().benchmark.items() if q.casefold() in uid.casefold()
    ]
    return {
        "total": len(rows),
        "items": [
            {k: r[k] for k in ("Scenario_ID", "Sire_ID", "Dam_ID", "Family_ID")}
            for r in rows[offset : offset + 40]
        ],
    }


@router.post("/assessment")
@guest_router.post("/assessment")
def assessment(request: Mating):
    d = dataset()
    if request.mode != "hypothetical" and request.dosages is not None:
        raise HTTPException(422, "Manual dosages require hypothetical mode.")
    source = d.sim if request.mode == "synthetic" else d.horses
    if request.sire not in source or request.dam not in source:
        raise HTTPException(
            404, "Both parents must belong to the selected dataset cohort."
        )
    try:
        calc = d.prospective(request.sire, request.dam)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if request.assume_workbook_identities:
        if request.mode != "real" or not hasattr(d, "identity_scenario"):
            raise HTTPException(422, "Conditional identity scenario requires P10 real-record mode.")
        calc["identity_scenario"] = d.identity_scenario(request.sire, request.dam)
    doses = {c: (None, None) for c in CONDITIONS}
    if request.mode == "synthetic":
        doses = {
            c: tuple(d.sim[p][c + "_Dose"] for p in (request.sire, request.dam))
            for c in CONDITIONS
        }
    elif request.mode == "hypothetical":
        doses.update(request.dosages or {})
    evidence = {
        "real": "REAL RECORD",
        "synthetic": "SYNTHETIC",
        "hypothetical": "HYPOTHETICAL",
    }[request.mode]
    deterministic = screening(calc["coi"], doses)
    return {
        "explanation": explain_coi(calc),
        "dataset_sha256": getattr(d, "version", VERSION),
        "evidence": evidence,
        "clinical_risk": "UNKNOWN",
        "pedigree": calc,
        "diseases": {
            c: {
                **inheritance(*pair),
                "status": evidence if None not in pair else "UNKNOWN",
                "evidence": evidence,
                "variant": d.conditions[c]["Variant_Detail"],
                "source": d.conditions[c]["P3_Reference_Source"],
            }
            for c, pair in doses.items()
        },
        "population_scenarios": {
            c: {
                **offspring_scenario(
                    *[
                        tuple(
                            d.scenarios[h][c][k]
                            for k in ("P_Clear", "P_Carrier", "P_Affected")
                        )
                        for h in (request.sire, request.dam)
                    ],
                    assume_independence=request.assume_independent_genotypes,
                ),
                "parent_evidence": {
                    role: {
                        "scenario_type": d.scenarios[h][c]["Scenario_Type"],
                        "founder_q": d.scenarios[h][c]["Founder_q"],
                        "graph_status": d.scenarios[h][c]["Graph_Status"],
                        "clinical_status": d.clinical[h, c],
                    }
                    for role, h in (("sire", request.sire), ("dam", request.dam))
                },
            }
            for c in CONDITIONS
        }
        if hasattr(d, "version") and request.mode == "real"
        else {},
        "screening": deterministic,
        "model": infer(calc["coi"], doses)
        if request.mode == "synthetic"
        else {
            "status": "ABSTAIN",
            "reason": "Model requires a synthetic benchmark pairing.",
        },
        "next_step": "Review original pedigree evidence and obtain variant-specific parental laboratory reports before a clinical decision.",
    }


@router.post("/reports/breeding")
@guest_router.post("/reports/breeding")
def breeding_report(request: Mating, language: Literal["ar", "en"] = "en"):
    from app.research.report import render_report

    return render_report(assessment(request), dataset().conditions, language)


@router.get("/partners/{uid}")
@guest_router.get("/partners/{uid}")
def partners(
    uid: str, q: str = Query("", max_length=160), offset: int = Query(0, ge=0)
):
    d = dataset()
    real(d, uid)
    sex = d.horse(uid)["sex"]
    opposite = {"Mare": "Stallion", "Stallion": "Mare"}.get(sex)
    candidates = []
    for hid in d.horses:
        h = d.horse(hid)
        if (
            not opposite
            or h["sex"] != opposite
            or not any(
                q.casefold() in str(h.get(k) or "").casefold()
                for k in ("name", "arabic", "id", "registration")
            )
        ):
            continue
        ref = d.reference[hid]
        pair = (uid, hid) if sex == "Stallion" else (hid, uid)
        result = d.identities.pair(*pair) if hasattr(d, "identities") else d.prospective(*pair)
        candidates.append(
            dict(
                h,
                completeness=ref["Pedigree_Completeness"],
                individual_coi=ref["COI_Value"],
                offspring_coi=result["coi"],
                pair_status=result["status"], identity_scope=result.get("identity_scope"),
                documented_count=len(result.get("documented_ids",[])),
                clinical_count=sum(d.clinical.get((hid,c)) in {"CLEAR","CARRIER","AFFECTED"} for c in CONDITIONS),
                reported_count=sum(x.get("Scenario_Type") == "FORWARD_FIXED_REPORT_SCENARIO"
                                   for x in getattr(d, "scenarios", {}).get(hid, {}).values()),
            )
        )
    from app.research.global_identity import partner_order
    candidates.sort(key=partner_order)
    return {
        "items": candidates[offset : offset + 20],
        "total": len(candidates),
        "basis": "Expected offspring COI ascending, then coverage, clinical and ancestor evidence. Unavailable last.",
    }


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    horse_id: str = Field(min_length=1, max_length=100)
    category: Literal["pedigree", "identity", "genetic_test", "horse_record"]
    proposal: str = Field(min_length=4, max_length=1500)
    evidence_reference: str = Field(min_length=2, max_length=300)


@router.post("/admin/review", status_code=201)
def record_review(request: ReviewRequest, session: SessionDep, user: CurrentUser):
    if not any(role.code in {"admin", "super_admin"} for role in user.roles):
        raise HTTPException(403, "Administrator permission required")
    d = dataset()
    real(d, request.horse_id)
    record = AuditLog(
        actor_user_id=user.id,
        action="research.review.submitted",
        entity_type="research_horse",
        entity_id=request.horse_id,
        before_value={
            "release": getattr(d, "version", VERSION),
            "registration": d.horse(request.horse_id)["registration"],
        },
        after_value=dict(request.model_dump(), status="PENDING"),
        source="Local research review",
    )
    session.add(record)
    session.commit()
    return {"id": str(record.id), "status": "PENDING"}


@router.get("/admin/review")
def review_history(
    session: SessionDep, user: CurrentUser, offset: int = Query(0, ge=0)
):
    if not any(role.code in {"admin", "super_admin"} for role in user.roles):
        raise HTTPException(403, "Administrator permission required")
    entries = session.scalars(
        select(AuditLog)
        .where(AuditLog.action == "research.review.submitted")
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .offset(offset)
        .limit(40)
    )
    return [
        {
            "id": str(r.id),
            "horse_id": r.entity_id,
            "record": r.after_value,
            "created": r.created_at,
            "actor": str(r.actor_user_id),
        }
        for r in entries
    ]

@router.get("/stable")
def my_stable(user: CurrentUser, session: SessionDep):
    d = dataset()
    ids = session.scalars(select(StableFavorite.horse_id).where(
        StableFavorite.user_id == user.id, StableFavorite.release == getattr(d, "version", VERSION)
    ).order_by(StableFavorite.horse_id))
    return [d.horse(uid) for uid in ids if uid in d.horses]


@router.put("/stable/{horse_id}")
def save_favorite(horse_id: str, user: CurrentUser, session: SessionDep):
    d = dataset()
    if horse_id not in d.horses:
        raise HTTPException(404, "Studbook horse not found.")
    session.execute(insert(StableFavorite).values(
        user_id=user.id, release=getattr(d, "version", VERSION), horse_id=horse_id
    ).on_conflict_do_nothing())
    session.commit()
    return d.horse(horse_id)


@router.delete("/stable/{horse_id}")
def remove_favorite(horse_id: str, user: CurrentUser, session: SessionDep):
    session.execute(delete(StableFavorite).where(
        StableFavorite.user_id == user.id, StableFavorite.release == getattr(dataset(), "version", VERSION),
        StableFavorite.horse_id == horse_id
    ))
    session.commit()
    return {"removed": True}
