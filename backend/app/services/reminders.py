from datetime import datetime, timedelta, time, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import MedicationReminder, ReminderEvent, Notification, PatientProfile, PatientMedication


def process(db: Session, patient: PatientProfile, now: datetime | None = None) -> None:
    """Materialise due reminder slots and mark overdue unconfirmed ones as missed (+ notification)."""
    now = now or datetime.now(timezone.utc)
    rems = db.scalars(select(MedicationReminder).where(MedicationReminder.patient_id == patient.id,
                                                       MedicationReminder.is_active.is_(True))).all()
    for r in rems:
        tz = ZoneInfo(r.timezone)
        local_now = now.astimezone(tz)
        for back in (1, 0):  # yesterday + today covers slots near midnight
            day = local_now.date() - timedelta(days=back)
            if day < r.start_date or (r.end_date and day > r.end_date):
                continue
            if r.frequency in ("weekly", "custom") and r.days_of_week and day.weekday() not in r.days_of_week:
                continue
            for hhmm in r.times_of_day:
                h, m = map(int, hhmm.split(":"))
                at = datetime.combine(day, time(h, m), tzinfo=tz).astimezone(timezone.utc)
                if at > now:
                    continue
                exists = db.scalar(select(ReminderEvent).where(ReminderEvent.reminder_id == r.id,
                                                               ReminderEvent.scheduled_for == at))
                if not exists:
                    db.add(ReminderEvent(reminder_id=r.id, scheduled_for=at, status="pending"))
        db.flush()
    user_id = patient.user_id
    for ev in db.scalars(select(ReminderEvent).join(MedicationReminder, MedicationReminder.id == ReminderEvent.reminder_id)
                         .where(MedicationReminder.patient_id == patient.id, ReminderEvent.status == "pending")):
        r = db.get(MedicationReminder, ev.reminder_id)
        if ev.scheduled_for + timedelta(minutes=r.grace_minutes) < now:
            ev.status = "missed"
            pm = db.get(PatientMedication, r.patient_medication_id)
            name = (pm.medication.name if pm and pm.medication else pm.custom_name) if pm else "medication"
            db.add(Notification(user_id=user_id, kind="missed_reminder", title="Missed medication reminder",
                                body=f"You did not confirm {name} scheduled at {ev.scheduled_for.isoformat()}. "
                                     f"Do not double up; ask a pharmacist or physician if unsure."))
    db.commit()
