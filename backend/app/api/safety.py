from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.core.deps import current_user, current_patient, client_ip
from app.database.session import get_db
from app.models import Medication, PatientMedication, PatientProfile, User, InteractionCheckLog
from app.safety.allergy import check_allergies
from app.safety.interactions import check_interactions
from app.safety.conditions import check_conditions
from app.schemas.clinical import AllergyCheckIn, InteractionCheckIn, MedicationCheckIn
from app.services import clinical as svc
from app.services.audit import audit

router = APIRouter(prefix="/safety", tags=["safety"])


def _med(db, mid) -> Medication:
    m = db.get(Medication, mid)
    if not m or not m.is_active:
        raise HTTPException(404, "Medication not found")
    return m


def run_allergy(db, p, m):
    av = svc.allergy_views(db, p.id)
    mv = svc.med_view(m)
    svc.attach_allergen_classes(db, mv, av)
    return check_allergies(mv, av)


def run_interactions(db, p, meds: list[Medication]):
    recs, avail, name = svc.interaction_records(db)
    return check_interactions(svc.meds_ingredients(meds), recs, avail, name)


def current_catalog_meds(db, p) -> list[Medication]:
    rows = db.scalars(select(PatientMedication).where(PatientMedication.patient_id == p.id,
                                                      PatientMedication.status == "current")).all()
    return [r.medication for r in rows if r.medication]


def _log(db, p, kind, ids, res, status):
    db.add(InteractionCheckLog(patient_id=p.id, check_type=kind, medication_ids=[str(i) for i in ids],
                               overall_level=res.get("overall_level", "review_required"),
                               result=_jsonable(res), data_source_status=status))


def _jsonable(o):
    import json
    return json.loads(json.dumps(o, default=str))


@router.post("/check-allergies")
def check_allergies_ep(body: AllergyCheckIn, request: Request, user: User = Depends(current_user),
                       p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    m = _med(db, body.medication_id)
    res = run_allergy(db, p, m)
    _log(db, p, "allergy", [m.id], res, "n/a")
    audit(db, "safety.check_allergies", user.id, "medication", m.id, client_ip(request))
    db.commit()
    return res


@router.post("/check-interactions")
def check_interactions_ep(body: InteractionCheckIn, request: Request, user: User = Depends(current_user),
                          p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    meds = [_med(db, i) for i in body.medication_ids]
    if body.include_current:
        have = {m.id for m in meds}
        meds += [m for m in current_catalog_meds(db, p) if m.id not in have]
    if len(meds) < 2:
        raise HTTPException(422, "At least two medications are needed to check interactions")
    res = run_interactions(db, p, meds)
    _log(db, p, "interaction", [m.id for m in meds], res, res["status"])
    audit(db, "safety.check_interactions", user.id, "patient", p.id, client_ip(request))
    db.commit()
    return res


def _ai_review(db, p, m, mdict, others):
    from app.ai import safety_review
    if not safety_review.enabled():
        return {"status": "off", "concerns": []}
    allergies = [x for a in svc.allergy_views(db, p.id) for x in [a.active_ingredient or a.medication_name] if x]
    conds = [c.condition.name for c in p.conditions if c.condition]
    meds = []
    for r in db.scalars(select(PatientMedication).where(PatientMedication.patient_id == p.id, PatientMedication.status == "current")):
        if r.medication and r.medication.id == m.id:
            continue
        nm = r.custom_name or (r.medication.name if r.medication else None)
        if r.medication:
            ings = [i.active.name for i in r.medication.ingredients if i.active]
            nm = f"{nm} ({', '.join(ings)})" if ings else nm
        if nm:
            meds.append(nm)
    return safety_review.review(mdict.get("active_ingredients") or [], allergies, conds, meds)


@router.post("/check-medication")
def check_medication(body: MedicationCheckIn, request: Request, user: User = Depends(current_user),
                     p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    """Combined allergy + interaction check. Requires the patient to have confirmed the medication identity."""
    if not body.confirmed_by_patient:
        raise HTTPException(422, "The patient must confirm the medication identity before a safety check")
    m = _med(db, body.medication_id)
    allergy = run_allergy(db, p, m)
    others = [x for x in current_catalog_meds(db, p) if x.id != m.id]
    inter = run_interactions(db, p, [m] + others) if others else \
        {"status": "not_applicable", "interactions": [], "duplicates": [], "gaps": [], "dataset": None,
         "overall_level": "no_known_match", "message_en": "No other current medications are recorded to compare with.",
         "message_ar": "لا توجد أدوية حالية مسجلة للمقارنة.", "emergency_guidance": None}
    from app.safety.common import LEVELS
    mdict = svc.med_to_dict(m)
    cond = check_conditions(db, p, mdict["active_ingredients"])
    overall = max([allergy["overall_level"], inter["overall_level"], cond["overall_level"]], key=LEVELS.index)
    pre_ai = overall
    ai = _ai_review(db, p, m, mdict, others)
    ai["level_without_ai"] = pre_ai
    if ai["concerns"]:  # AI can only raise the level, never lower it
        floor = "high" if any(c["serious"] for c in ai["concerns"]) else "review_required"
        overall = max([overall, floor], key=LEVELS.index)
    res = {"medication": mdict, "overall_level": overall, "ai_review": ai, "allergy": allergy, "interactions": inter, "conditions": cond,
           "disclaimer_en": "This is a medication safety support tool, not a diagnosis or prescription. "
                            "Consult a pharmacist or physician before taking any medication.",
           "disclaimer_ar": "هذه أداة مساعدة للسلامة الدوائية وليست تشخيصا أو وصفة طبية. استشر الصيدلي أو الطبيب قبل تناول أي دواء."}
    _log(db, p, "combined", [m.id] + [x.id for x in others], res, inter["status"])
    audit(db, "safety.check_medication", user.id, "medication", m.id, client_ip(request))
    db.commit()
    return res


@router.get("/history")
def history(page: int = 1, page_size: int = 20, p: PatientProfile = Depends(current_patient),
            db: Session = Depends(get_db)):
    page, page_size = max(page, 1), min(max(page_size, 1), 50)
    q = select(InteractionCheckLog).where(InteractionCheckLog.patient_id == p.id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(InteractionCheckLog.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [{"id": str(r.id), "type": r.check_type, "overall_level": r.overall_level, "created_at": r.created_at,
                       "data_source_status": r.data_source_status, "medication_ids": r.medication_ids} for r in rows],
            "total": total, "page": page, "page_size": page_size}
