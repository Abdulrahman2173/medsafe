from sqlalchemy.exc import IntegrityError
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select, delete
from sqlalchemy.orm import Session
from app.core.deps import current_user, current_patient, client_ip
from app.database.session import get_db
from app.models import User, PatientProfile, MedicalCondition, PatientCondition, EmergencyContact, PatientMedication, Medication, PatientAllergy, AdverseReaction, ReactionSymptom, ConsentRecord, Notification
from app.schemas.clinical import (PatientUpdate, PatientMedicationIn, AllergyIn, ReactionIn)
from app.services.audit import audit
from app.services.clinical import med_to_dict

router = APIRouter(prefix="/patients/me", tags=["patient"])


def age_of(dob: date) -> int:
    t = date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def profile_dict(user: User, p: PatientProfile) -> dict:
    ec = p.emergency_contact
    return {"id": str(p.id), "full_name": user.full_name, "email": user.email, "phone": user.phone,
            "preferred_language": user.preferred_language, "date_of_birth": p.date_of_birth.isoformat(),
            "age": age_of(p.date_of_birth), "notes": p.notes,
            "conditions": [{"id": str(c.id), "name": c.condition.name, "key": c.condition.code if c.condition.code_system == "medsafe" else None, "verification_status": c.verification_status,
                            "notes": c.notes} for c in p.conditions],
            "emergency_contact": {"name": ec.name, "phone": ec.phone, "relationship": ec.relationship_} if ec else None,
            "email_verified": user.email_verified}


@router.get("/completeness")
def completeness(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    """Each patient must have at least one recorded condition or medicine."""
    from app.models import PatientMedication
    n_med = db.scalar(select(func.count()).select_from(PatientMedication).where(PatientMedication.patient_id == p.id,
                                                                              PatientMedication.status == "current"))
    n_cond = len(p.conditions)
    return {"conditions": n_cond, "current_medications": n_med, "complete": (n_cond + n_med) > 0}


@router.get("")
def get_me(user: User = Depends(current_user), p: PatientProfile = Depends(current_patient)):
    return profile_dict(user, p)


@router.put("")
def update_me(body: PatientUpdate, request: Request, user: User = Depends(current_user),
              p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.phone is not None:
        user.phone = body.phone
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
    if body.date_of_birth is not None:
        p.date_of_birth = body.date_of_birth
    if body.notes is not None:
        p.notes = body.notes
    if body.emergency_contact is not None:
        if p.emergency_contact:
            p.emergency_contact.name, p.emergency_contact.phone = body.emergency_contact.name, body.emergency_contact.phone
            p.emergency_contact.relationship_ = body.emergency_contact.relationship
        else:
            p.emergency_contact = EmergencyContact(name=body.emergency_contact.name, phone=body.emergency_contact.phone,
                                                   relationship_=body.emergency_contact.relationship)
    if body.conditions is not None:
        p.conditions.clear()
        db.flush()
        for c in body.conditions:
            name = c.name.strip()
            mc = db.scalar(select(MedicalCondition).where(MedicalCondition.name == name))
            if not mc:
                try:  # two patients can add the same new condition at once: the loser re-reads the winner's row
                    with db.begin_nested():
                        mc = MedicalCondition(name=name, code_system="medsafe" if c.key else None, code=c.key)
                        db.add(mc)
                        db.flush()
                except IntegrityError:
                    mc = db.scalar(select(MedicalCondition).where(MedicalCondition.name == name))
            elif c.key and not mc.code:
                mc.code_system, mc.code = "medsafe", c.key
            if any(x.condition_id == mc.id for x in p.conditions):
                continue
            p.conditions.append(PatientCondition(condition_id=mc.id, verification_status=c.verification_status,
                                                 notes=c.notes))
    audit(db, "patient.update_profile", user.id, "patient", p.id, client_ip(request))
    db.commit()
    db.refresh(p)
    return profile_dict(user, p)


@router.delete("", status_code=200)
def delete_me(request: Request, user: User = Depends(current_user), p: PatientProfile = Depends(current_patient),
              db: Session = Depends(get_db)):
    """Right to erasure: removes the account and all health records. The audit trail keeps only an
    opaque id and the action name (no health content, no name/email)."""
    uid, pid = user.id, p.id
    audit(db, "patient.account_deleted", uid, "patient", pid, client_ip(request))
    db.execute(delete(Notification).where(Notification.user_id == uid))
    db.delete(p)  # cascades: conditions, medications, allergies, reactions, reports, reminders, scans, logs
    db.flush()
    db.execute(delete(ConsentRecord).where(ConsentRecord.user_id == uid))
    db.delete(user)
    db.commit()
    return {"success": True, "message": "Account and health records deleted"}


@router.get("/export")
def export_me(request: Request, user: User = Depends(current_user), p: PatientProfile = Depends(current_patient),
              db: Session = Depends(get_db)):
    audit(db, "patient.export", user.id, "patient", p.id, client_ip(request))
    db.commit()
    return {"profile": profile_dict(user, p), "medications": [_pm(m) for m in _pms(db, p)],
            "allergies": [_allergy(a) for a in _allergies(db, p)], "reactions": [_reaction(r) for r in _reactions(db, p)],
            "exported_on": date.today().isoformat(),
            "notice": "Self-reported and verified items are labelled by verification_status."}


# ---------------- medications ----------------
def _pms(db, p):
    return db.scalars(select(PatientMedication).where(PatientMedication.patient_id == p.id)
                      .order_by(PatientMedication.created_at.desc())).all()


def _pm(m: PatientMedication) -> dict:
    return {"id": str(m.id), "status": m.status, "start_date": m.start_date, "end_date": m.end_date,
            "custom_name": m.custom_name, "patient_entered_instructions": m.patient_entered_instructions,
            "medication": med_to_dict(m.medication) if m.medication else None,
            "identity_verified_against_catalog": m.medication_id is not None}


@router.get("/medications")
def list_meds(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    return [_pm(m) for m in _pms(db, p)]


@router.post("/medications", status_code=201)
def add_med(body: PatientMedicationIn, request: Request, user: User = Depends(current_user),
            p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    if not body.medication_id and not body.custom_name:
        raise HTTPException(422, "Provide medication_id or custom_name")
    if body.medication_id and not db.get(Medication, body.medication_id):
        raise HTTPException(404, "Medication not found")
    pm = PatientMedication(patient_id=p.id, **body.model_dump())
    db.add(pm)
    audit(db, "patient.add_medication", user.id, "patient_medication", None, client_ip(request))
    db.commit()
    db.refresh(pm)
    return _pm(pm)


@router.delete("/medications/{mid}", status_code=204)
def del_med(mid: uuid.UUID, request: Request, user: User = Depends(current_user),
            p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    pm = db.get(PatientMedication, mid)
    if not pm or pm.patient_id != p.id:  # object-level authorization: same 404 for foreign ids
        raise HTTPException(404, "Not found")
    db.delete(pm)
    audit(db, "patient.delete_medication", user.id, "patient_medication", mid, client_ip(request))
    db.commit()


# ---------------- allergies ----------------
def _allergies(db, p):
    return db.scalars(select(PatientAllergy).where(PatientAllergy.patient_id == p.id)
                      .order_by(PatientAllergy.created_at.desc())).all()


def _allergy(a: PatientAllergy) -> dict:
    return {"id": str(a.id), "medication_name": a.medication_name, "active_ingredient": a.active_ingredient,
            "inactive_ingredient": a.inactive_ingredient, "reaction_type": a.reaction_type, "symptoms": a.symptoms,
            "severity_reported": a.severity_reported, "reaction_date": a.reaction_date, "notes": a.notes,
            "information_source": a.information_source, "verification_status": a.verification_status}


@router.get("/allergies")
def list_allergies(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    return [_allergy(a) for a in _allergies(db, p)]


@router.post("/allergies", status_code=201)
def add_allergy(body: AllergyIn, request: Request, user: User = Depends(current_user),
                p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    a = PatientAllergy(patient_id=p.id, **body.model_dump())
    db.add(a)
    audit(db, "patient.add_allergy", user.id, "patient_allergy", None, client_ip(request))
    db.commit()
    db.refresh(a)
    return _allergy(a)


def _own_allergy(db, p, aid):
    a = db.get(PatientAllergy, aid)
    if not a or a.patient_id != p.id:
        raise HTTPException(404, "Not found")
    return a


@router.put("/allergies/{aid}")
def edit_allergy(aid: uuid.UUID, body: AllergyIn, request: Request, user: User = Depends(current_user),
                 p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    a = _own_allergy(db, p, aid)
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    audit(db, "patient.edit_allergy", user.id, "patient_allergy", aid, client_ip(request))
    db.commit()
    return _allergy(a)


@router.delete("/allergies/{aid}", status_code=204)
def del_allergy(aid: uuid.UUID, request: Request, user: User = Depends(current_user),
                p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    a = _own_allergy(db, p, aid)
    db.delete(a)
    audit(db, "patient.delete_allergy", user.id, "patient_allergy", aid, client_ip(request))
    db.commit()


# ---------------- reactions ----------------
def _reactions(db, p):
    return db.scalars(select(AdverseReaction).where(AdverseReaction.patient_id == p.id)
                      .order_by(AdverseReaction.created_at.desc())).all()


def _reaction(r: AdverseReaction) -> dict:
    return {"id": str(r.id), "medication_name": r.medication_name, "active_ingredient": r.active_ingredient,
            "taken_on": r.taken_on, "what_happened": r.what_happened, "symptoms": [s.symptom for s in r.symptoms],
            "onset_after": r.onset_after, "stopped_medication": r.stopped_medication,
            "sought_medical_attention": r.sought_medical_attention, "hospitalized": r.hospitalized,
            "recurred": r.recurred, "confirmed_by_professional": r.confirmed_by_professional,
            "severity_reported": r.severity_reported}


def reaction_report(r: AdverseReaction) -> dict:
    """Structured, non-diagnostic summary. It records what the patient said and what is missing."""
    d = _reaction(r)
    missing = [k for k in ("active_ingredient", "taken_on", "onset_after", "stopped_medication",
                           "sought_medical_attention", "hospitalized", "recurred", "confirmed_by_professional")
               if d[k] is None]
    verified = "Confirmed by a healthcare professional" if r.confirmed_by_professional else \
        ("Not confirmed by a healthcare professional" if r.confirmed_by_professional is False else "Verification status not provided")
    return {"patient_reported_medication": r.medication_name, "reported_reaction": r.what_happened,
            "reported_symptoms": d["symptoms"],
            "timeline": {"taken_on": r.taken_on, "onset_after_taking": r.onset_after, "stopped_medication": r.stopped_medication,
                         "reaction_recurred": r.recurred},
            "severity_reported_by_patient": r.severity_reported,
            "supporting_information": {"sought_medical_attention": r.sought_medical_attention, "hospitalized": r.hospitalized},
            "missing_information": missing, "verification_status": verified,
            "classification_note": "This record is not classified as an allergy and does not state a cause. "
                                   "Please review it with a physician or pharmacist."}


@router.get("/reactions")
def list_reactions(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    return [_reaction(r) for r in _reactions(db, p)]


@router.post("/reactions", status_code=201)
def add_reaction(body: ReactionIn, request: Request, user: User = Depends(current_user),
                 p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    data = body.model_dump(exclude={"symptoms"})
    r = AdverseReaction(patient_id=p.id, **data)
    for s in body.symptoms:
        r.symptoms.append(ReactionSymptom(symptom=s.strip()))
    db.add(r)
    audit(db, "patient.add_reaction", user.id, "adverse_reaction", None, client_ip(request))
    db.commit()
    db.refresh(r)
    out = _reaction(r)
    out["report"] = reaction_report(r)
    return out


@router.get("/reactions/{rid}")
def get_reaction(rid: uuid.UUID, p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    r = db.get(AdverseReaction, rid)
    if not r or r.patient_id != p.id:
        raise HTTPException(404, "Not found")
    out = _reaction(r)
    out["report"] = reaction_report(r)
    return out
