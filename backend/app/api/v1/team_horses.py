"""Team-submitted registry profiles. Scientific dataset readers never consume these records."""
from base64 import b64encode
from datetime import date
from io import BytesIO
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select

from app.auth.dependencies import SessionDep, SuperAdmin, require_super_admin
from app.models import Horse, ParentageClaim
from app.research.dataset import VERSION, dataset

router = APIRouter(prefix="/team-horses", tags=["Horse management"], dependencies=[Depends(require_super_admin)])
SOURCE = "TEAM_SUBMITTED"
LIMIT = 5 * 1024 * 1024


def invalid(message):
    raise HTTPException(422, message)


def clean(value):
    value = value.strip()
    if len(value) > 300 or any(not char.isprintable() for char in value):
        invalid("Invalid name.")
    return value


def thumbnail(file):
    if not file:
        return None
    raw = file.file.read(LIMIT + 1)
    if len(raw) > LIMIT:
        invalid("Photo exceeds 5 MB.")
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as im:
            if im.width * im.height > 12_000_000 or getattr(im, "n_frames", 1) != 1:
                invalid("Unsupported image dimensions.")
            im.load()
            image = ImageOps.exif_transpose(im).convert("RGB")
            image.thumbnail((800, 800))
            out = BytesIO()
            image.save(out, "JPEG", quality=85)
            return b64encode(out.getvalue()).decode("ascii")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        invalid("Select a valid JPEG or PNG photo.")


def team_record(session, uid):
    horse = session.get(Horse, uid)
    return horse if horse and horse.data_classification == SOURCE else None


def parent(session, role, uid, name, birth):
    name = clean(name)
    if uid and name:
        invalid("Choose one parent reference method.")
    evidence = {}
    candidate = None
    if uid:
        expected = "Stallion" if role == "Sire" else "Mare"
        if uid.startswith("TEAM-"):
            h = team_record(session, uid)
            if not h or h.sex != {"Stallion": "Male", "Mare": "Female"}[expected]:
                invalid("Invalid parent selection.")
            name, candidate = h.name, uid
            too_young = h.date_of_birth >= birth
        else:
            d = dataset()
            if uid not in d.horses:
                invalid("Invalid parent selection.")
            h = d.horse(uid)
            if h["sex"] != expected:
                invalid("Invalid parent selection.")
            year = h.get("year")
            too_young = bool(year and int(year) > birth.year)
            name = h["name"]
            evidence["dataset_version"] = getattr(d, "version", VERSION)
        if too_young:
            invalid("A parent must predate the foal.")
        evidence["selected_id"] = uid
    if name:
        return ParentageClaim(parent_role=role, parent_name_raw=name, candidate_parent_uid=candidate,
                              source_reference=evidence, resolution_method="Selected ID" if uid else "Name only",
                              confidence="Unverified", data_classification=SOURCE)


def profile(session, horse):
    claims = session.scalars(select(ParentageClaim).where(ParentageClaim.horse_uid == horse.horse_uid))
    return {"id": horse.horse_uid, "name": horse.name, "sex": "Stallion" if horse.sex == "Male" else "Mare",
            "dob": horse.date_of_birth, "photo": horse.source_reference.get("photo_jpeg"),
            "parents": {c.parent_role: {"name": c.parent_name_raw, "id": c.source_reference.get("selected_id"),
                                        "status": c.confidence} for c in claims}}


@router.get("")
def browse(session: SessionDep, q: str = Query("", max_length=160),
           role: Literal["all", "sire", "dam"] = "all", offset: int = Query(0, ge=0)):
    stmt = select(Horse.horse_uid, Horse.name).where(Horse.data_classification == SOURCE)
    if q.strip():
        stmt = stmt.where(Horse.name.icontains(q.strip(), autoescape=True) |
                          Horse.horse_uid.icontains(q.strip(), autoescape=True))
    if role != "all":
        stmt = stmt.where(Horse.sex == {"sire": "Male", "dam": "Female"}[role])
    rows = session.execute(stmt.order_by(Horse.name, Horse.horse_uid).offset(offset).limit(41)).all()
    return {"items": [{"id": uid, "name": name} for uid, name in rows[:40]], "more": len(rows) > 40}


@router.get("/{uid}")
def get_profile(uid: str, session: SessionDep):
    horse = team_record(session, uid)
    if not horse:
        raise HTTPException(404, "Profile not found.")
    return profile(session, horse)


@router.post("", status_code=201)
def create(session: SessionDep, user: SuperAdmin, name: Annotated[str, Form(max_length=300)],
           gender: Annotated[Literal["Stallion", "Mare"], Form()], dob: Annotated[date, Form()],
           sire_id: Annotated[str, Form(max_length=120)] = "", dam_id: Annotated[str, Form(max_length=120)] = "",
           sire_name: Annotated[str, Form(max_length=300)] = "", dam_name: Annotated[str, Form(max_length=300)] = "",
           photo: Annotated[UploadFile | None, File()] = None):
    name = clean(name)
    if not name or dob > date.today():
        invalid("Enter a name and a valid date of birth.")
    claims = [parent(session, "Sire", sire_id, sire_name, dob), parent(session, "Dam", dam_id, dam_name, dob)]
    horse = Horse(horse_uid="TEAM-" + uuid4().hex, name=name, sex="Male" if gender == "Stallion" else "Female",
                  date_of_birth=dob, birth_year=dob.year, data_classification=SOURCE,
                  source_reference={"submitted_by": str(user.id), "photo_jpeg": thumbnail(photo)})
    session.add(horse)
    session.flush()
    for claim in claims:
        if claim:
            claim.horse_uid = horse.horse_uid
            session.add(claim)
    session.flush()
    result = profile(session, horse)
    session.commit()
    return result
