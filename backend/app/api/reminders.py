import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core import security
from app.core.deps import current_user, current_patient, client_ip
from app.database.session import get_db
from app.models import (User, PatientProfile, MedicationReminder, PatientMedication, ReminderEvent, Notification)
from app.schemas.clinical import ReminderIn
from app.services import reminders as svc
from app.services.audit import audit

router = APIRouter(tags=["reminders"])


def _d(r: MedicationReminder) -> dict:
    return {"id": str(r.id), "patient_medication_id": str(r.patient_medication_id), "times_of_day": r.times_of_day,
            "frequency": r.frequency, "days_of_week": r.days_of_week, "start_date": r.start_date, "end_date": r.end_date,
            "schedule_source": r.schedule_source, "patient_entered_instructions": r.patient_entered_instructions,
            "is_active": r.is_active, "timezone": r.timezone, "grace_minutes": r.grace_minutes,
            "note": "Schedule entered by the patient from a prescription or professional instructions; the app does not set doses."}


def _own_pm(db, p, pmid):
    pm = db.get(PatientMedication, pmid)
    if not pm or pm.patient_id != p.id:
        raise HTTPException(404, "Medication not found")


@router.get("/reminders")
def list_(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    return [_d(r) for r in db.scalars(select(MedicationReminder).where(MedicationReminder.patient_id == p.id))]


@router.post("/reminders", status_code=201)
def create(body: ReminderIn, request: Request, user: User = Depends(current_user), p: PatientProfile = Depends(current_patient),
           db: Session = Depends(get_db)):
    _own_pm(db, p, body.patient_medication_id)
    data = body.model_dump(exclude={"confirm_schedule_from_professional"})
    r = MedicationReminder(patient_id=p.id, **data)
    db.add(r)
    audit(db, "reminder.create", user.id, "medication_reminder", None, client_ip(request))
    db.commit()
    return _d(r)


def _own(db, p, rid):
    r = db.get(MedicationReminder, rid)
    if not r or r.patient_id != p.id:
        raise HTTPException(404, "Not found")
    return r


@router.put("/reminders/{rid}")
def update(rid: uuid.UUID, body: ReminderIn, p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    r = _own(db, p, rid)
    _own_pm(db, p, body.patient_medication_id)
    for k, v in body.model_dump(exclude={"confirm_schedule_from_professional"}).items():
        setattr(r, k, v)
    db.commit()
    return _d(r)


@router.delete("/reminders/{rid}", status_code=204)
def delete(rid: uuid.UUID, p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    db.delete(_own(db, p, rid))
    db.commit()


@router.get("/reminders/due")
def due(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    svc.process(db, p)
    rows = db.scalars(select(ReminderEvent).join(MedicationReminder, MedicationReminder.id == ReminderEvent.reminder_id)
                      .where(MedicationReminder.patient_id == p.id, ReminderEvent.status == "pending")
                      .order_by(ReminderEvent.scheduled_for)).all()
    return [{"event_id": str(e.id), "reminder_id": str(e.reminder_id), "scheduled_for": e.scheduled_for, "status": e.status} for e in rows]


@router.post("/reminders/events/{eid}/confirm")
def confirm(eid: uuid.UUID, p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    ev = db.get(ReminderEvent, eid)
    r = db.get(MedicationReminder, ev.reminder_id) if ev else None
    if not ev or r.patient_id != p.id:
        raise HTTPException(404, "Not found")
    ev.status, ev.confirmed_at = "confirmed", security.now()
    db.commit()
    return {"success": True}


@router.get("/notifications")
def notifications(unread_only: bool = False, p: PatientProfile = Depends(current_patient), user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    svc.process(db, p)
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    return [{"id": str(n.id), "kind": n.kind, "title": n.title, "body": n.body, "read": n.read_at is not None,
             "created_at": n.created_at} for n in db.scalars(q.order_by(Notification.created_at.desc()).limit(100))]


@router.post("/notifications/{nid}/read")
def read(nid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Not found")
    n.read_at = security.now()
    db.commit()
    return {"success": True}
