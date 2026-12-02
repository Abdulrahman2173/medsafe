import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.core.deps import require_roles, client_ip, pharmacy_ids_for
from app.database.session import get_db
from app.models import (User, Medication, MedicationBrand, MedicationIngredient, ActiveIngredient, DataSource,
                        PharmacyBranch, PharmacyStaff, CommunicationSession)
from app.services.audit import audit
from app.services.clinical import med_to_dict, get_or_create_active
from app.services.importer import get_source

router = APIRouter(prefix="/owner", tags=["owner"], dependencies=[Depends(require_roles("pharmacy_owner", "admin"))])
OWNER_SOURCE = {"name": "Entered by pharmacy owner (not clinically reviewed)", "version": "owner-entry"}


class MedIn(BaseModel):
    name: str = Field(min_length=2, max_length=300)
    name_ar: str | None = Field(default=None, max_length=300)
    strength: str | None = Field(default=None, max_length=100)
    dosage_form: str | None = Field(default=None, max_length=100)
    manufacturer: str | None = Field(default=None, max_length=200)
    barcode: str | None = Field(default=None, max_length=64)
    active_ingredients: list[str] = Field(default_factory=list, max_length=20)


def _clean(v):
    v = (v or "").strip()
    return v or None


def _apply(db, m: Medication, b: MedIn):
    m.name, m.name_ar, m.strength = b.name.strip(), _clean(b.name_ar), _clean(b.strength)
    m.dosage_form, m.manufacturer, m.barcode = _clean(b.dosage_form), _clean(b.manufacturer), _clean(b.barcode)
    src = get_source(db, OWNER_SOURCE, "catalog")
    m.source_id = src.id
    m.last_verified = None
    db.flush()
    if m.id:
        for ing in [i for i in m.ingredients if i.active_ingredient_id]:
            m.ingredients.remove(ing)
        db.flush()
    seen = set()
    for a in b.active_ingredients:
        a = a.strip()
        if a and a.lower() not in seen:
            seen.add(a.lower())
            ai = get_or_create_active(db, a)
            m.ingredients.append(MedicationIngredient(active_ingredient_id=ai.id))


@router.get("/overview")
def overview(user: User = Depends(require_roles("pharmacy_owner", "admin")), db: Session = Depends(get_db)):
    n = lambda q: db.scalar(q) or 0
    act = Medication.is_active.is_(True)
    total = n(select(func.count()).select_from(Medication).where(act))
    with_ing = n(select(func.count(func.distinct(MedicationIngredient.medication_id))).join(
        Medication, Medication.id == MedicationIngredient.medication_id).where(act, MedicationIngredient.active_ingredient_id.is_not(None)))
    forms = db.execute(select(Medication.dosage_form, func.count()).where(act).group_by(Medication.dosage_form)
                       .order_by(func.count().desc()).limit(12)).all()
    mfr = db.execute(select(Medication.manufacturer, func.count()).where(act, Medication.manufacturer.is_not(None))
                     .group_by(Medication.manufacturer).order_by(func.count().desc()).limit(10)).all()
    top_ing = db.execute(select(ActiveIngredient.name, func.count()).join(
        MedicationIngredient, MedicationIngredient.active_ingredient_id == ActiveIngredient.id).join(
        Medication, Medication.id == MedicationIngredient.medication_id).where(act)
        .group_by(ActiveIngredient.name).order_by(func.count().desc()).limit(10)).all()
    classes = db.execute(select(ActiveIngredient.class_name, func.count()).where(ActiveIngredient.class_name.is_not(None))
                         .group_by(ActiveIngredient.class_name).order_by(func.count().desc()).limit(10)).all()
    srcs = db.execute(select(DataSource.name, func.count()).join(Medication, Medication.source_id == DataSource.id)
                      .where(act).group_by(DataSource.name).order_by(func.count().desc()).limit(8)).all()
    pids = pharmacy_ids_for(user, "pharmacy_owner")
    branches = n(select(func.count()).select_from(PharmacyBranch).where(PharmacyBranch.pharmacy_id.in_(pids))) if pids else 0
    staff = n(select(func.count()).select_from(PharmacyStaff).where(PharmacyStaff.pharmacy_id.in_(pids))) if pids else 0
    sess = n(select(func.count()).select_from(CommunicationSession).where(CommunicationSession.pharmacy_id.in_(pids))) if pids else 0
    return {"medications": total, "with_active_ingredients": with_ing, "without_active_ingredients": total - with_ing,
            "inactive_removed": n(select(func.count()).select_from(Medication).where(Medication.is_active.is_(False))),
            "by_form": [{"label": f, "count": c} for f, c in forms], "by_manufacturer": [{"label": f, "count": c} for f, c in mfr],
            "top_ingredients": [{"label": f, "count": c} for f, c in top_ing],
            "ingredient_classes": [{"label": f, "count": c} for f, c in classes],
            "by_source": [{"label": f, "count": c} for f, c in srcs],
            "pharmacy_ids": [str(p) for p in pids], "branches": branches, "staff": staff, "counter_sessions": sess}


@router.get("/medications")
def list_meds(q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(15, ge=1, le=50), db: Session = Depends(get_db)):
    qq = select(Medication).where(Medication.is_active.is_(True)).order_by(Medication.name)
    if q:
        qq = qq.where(Medication.name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(qq.order_by(None).subquery()))
    rows = db.scalars(qq.limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [med_to_dict(m) for m in rows], "total": total, "page": page, "page_size": page_size}


@router.post("/medications", status_code=201)
def add_med(body: MedIn, request: Request, user: User = Depends(require_roles("pharmacy_owner", "admin")), db: Session = Depends(get_db)):
    dup = db.scalar(select(Medication).where(Medication.name == body.name.strip(), Medication.strength == _clean(body.strength),
                                              Medication.dosage_form == _clean(body.dosage_form), Medication.manufacturer == _clean(body.manufacturer)))
    if dup:
        raise HTTPException(409, "This medicine is already in the list")
    m = Medication(name=body.name.strip())
    db.add(m)
    db.flush()
    _apply(db, m, body)
    audit(db, "owner.medication_add", user.id, "medication", m.id, client_ip(request))
    db.commit()
    return med_to_dict(m)


@router.put("/medications/{mid}")
def edit_med(mid: uuid.UUID, body: MedIn, request: Request, user: User = Depends(require_roles("pharmacy_owner", "admin")), db: Session = Depends(get_db)):
    m = db.get(Medication, mid)
    if not m or not m.is_active:
        raise HTTPException(404, "Not found")
    _apply(db, m, body)
    audit(db, "owner.medication_edit", user.id, "medication", m.id, client_ip(request))
    db.commit()
    return med_to_dict(m)


@router.delete("/medications/{mid}")
def delete_med(mid: uuid.UUID, request: Request, user: User = Depends(require_roles("pharmacy_owner", "admin")), db: Session = Depends(get_db)):
    m = db.get(Medication, mid)
    if not m or not m.is_active:
        raise HTTPException(404, "Not found")
    m.is_active = False  # hidden from search and checks; kept so patient records that point to it stay valid
    audit(db, "owner.medication_remove", user.id, "medication", m.id, client_ip(request))
    db.commit()
    return {"success": True}
