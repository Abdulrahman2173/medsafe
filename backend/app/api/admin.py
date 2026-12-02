from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.core import security
from app.core.deps import require_roles, client_ip
from app.database.session import get_db
from app.models import User, UserRole, PatientProfile, Pharmacy, CounterDevice, AuditLog, Medication, DataSource, DrugInteraction, MedicationScan, InteractionCheckLog, CommunicationSession, PatientMedication, PatientAllergy, SystemSetting, MedicalReport, ActiveIngredient, InactiveIngredient
from app.services import importer
from app.services.audit import audit

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_roles("admin"))])


def _page(q, db, page, size, fn):
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    rows = db.execute(q.limit(size).offset((page - 1) * size)).all()
    return {"items": [fn(r) for r in rows], "total": total, "page": page, "page_size": size}


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    c = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w))
    since = security.now() - timedelta(days=30)
    levels = dict(db.execute(select(InteractionCheckLog.overall_level, func.count()).group_by(InteractionCheckLog.overall_level)).all())
    daily: dict[str, dict] = {}
    for ts in db.scalars(select(MedicationScan.created_at).where(MedicationScan.created_at >= since)):
        daily.setdefault(ts.date().isoformat(), {"scans": 0, "checks": 0, "sessions": 0})["scans"] += 1
    for ts in db.scalars(select(InteractionCheckLog.created_at).where(InteractionCheckLog.created_at >= since)):
        daily.setdefault(ts.date().isoformat(), {"scans": 0, "checks": 0, "sessions": 0})["checks"] += 1
    for ts in db.scalars(select(CommunicationSession.started_at).where(CommunicationSession.started_at >= since)):
        daily.setdefault(ts.date().isoformat(), {"scans": 0, "checks": 0, "sessions": 0})["sessions"] += 1
    return {"registered_users": c(User), "patients": c(PatientProfile), "pharmacies": c(Pharmacy),
            "active_devices": c(CounterDevice, CounterDevice.is_active.is_(True)), "medication_scans": c(MedicationScan),
            "safety_checks": c(InteractionCheckLog),
            "interaction_checks": c(InteractionCheckLog, InteractionCheckLog.check_type.in_(["interaction", "combined"])),
            "allergy_warning_levels": levels, "accessibility_sessions": c(CommunicationSession),
            "medications_in_catalog": c(Medication), "interaction_records": c(DrugInteraction),
            "usage_trend_30d": [{"date": d, **v} for d, v in sorted(daily.items())]}


@router.get("/users")
def users(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), role: str | None = None,
          email: str | None = None, db: Session = Depends(get_db)):
    q = select(User).order_by(User.created_at.desc())
    if role:
        q = q.where(User.id.in_(select(UserRole.user_id).where(UserRole.role == role)))
    if email:
        q = q.where(User.email.ilike(f"%{email}%"))
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    rows = db.scalars(q.limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [{"id": str(u.id), "email": u.email, "full_name": u.full_name, "is_active": u.is_active,
                       "roles": sorted({r.role for r in u.roles}), "created_at": u.created_at} for u in rows],
            "total": total, "page": page, "page_size": page_size}


@router.get("/patients")
def patients(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    """Pseudonymous view: no names, emails or health details. Identifiable health data needs a documented
    authorisation workflow that this release does not provide."""
    q = select(PatientProfile).order_by(PatientProfile.created_at.desc())
    total = db.scalar(select(func.count()).select_from(PatientProfile))
    rows = db.scalars(q.limit(page_size).offset((page - 1) * page_size)).all()
    out = []
    for p in rows:
        out.append({"patient_ref": str(p.id)[:8], "registered": p.created_at,
                    "medications": db.scalar(select(func.count()).select_from(PatientMedication).where(PatientMedication.patient_id == p.id)),
                    "allergies": db.scalar(select(func.count()).select_from(PatientAllergy).where(PatientAllergy.patient_id == p.id)),
                    "reports": db.scalar(select(func.count()).select_from(MedicalReport).where(MedicalReport.patient_id == p.id))})
    return {"items": out, "total": total, "page": page, "page_size": page_size}


@router.get("/pharmacies")
def pharmacies(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    q = select(Pharmacy).order_by(Pharmacy.created_at.desc())
    total = db.scalar(select(func.count()).select_from(Pharmacy))
    rows = db.scalars(q.limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [{"id": str(p.id), "name": p.name, "license_number": p.license_number, "is_active": p.is_active,
                       "branches": [{"id": str(b.id), "name": b.name, "city": b.city} for b in p.branches]} for p in rows],
            "total": total, "page": page, "page_size": page_size}


@router.get("/devices")
def devices(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(CounterDevice))
    rows = db.scalars(select(CounterDevice).order_by(CounterDevice.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    now = security.now()
    return {"items": [{"id": str(d.id), "label": d.label, "pharmacy_id": str(d.pharmacy_id), "is_active": d.is_active,
                       "last_seen_at": d.last_seen_at,
                       "status": ("online" if d.last_seen_at and now - d.last_seen_at <= timedelta(minutes=10) else "offline") if d.is_active else "disabled"}
                      for d in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/audit-logs")
def audit_logs(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), action: str | None = None,
               db: Session = Depends(get_db)):
    q = select(AuditLog).order_by(AuditLog.created_at.desc())
    if action:
        q = q.where(AuditLog.action.like(f"{action}%"))
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    rows = db.scalars(q.limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [{"id": str(a.id), "at": a.created_at, "actor": str(a.actor_user_id) if a.actor_user_id else a.actor_label,
                       "action": a.action, "resource_type": a.resource_type, "resource_id": a.resource_id, "ip": a.ip} for a in rows],
            "total": total, "page": page, "page_size": page_size}


@router.get("/medications")
def meds(q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    from app.services.clinical import med_to_dict
    qq = select(Medication).order_by(Medication.name)
    if q:
        qq = qq.where(Medication.name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(qq.order_by(None).subquery()))
    rows = db.scalars(qq.limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [med_to_dict(m) for m in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/ingredients")
def ingredients(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(ActiveIngredient))
    rows = db.scalars(select(ActiveIngredient).order_by(ActiveIngredient.name).limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [{"id": str(a.id), "name": a.name, "class_name": a.class_name, "rxnorm_id": a.rxnorm_id} for a in rows],
            "total": total, "page": page, "page_size": page_size,
            "inactive_total": db.scalar(select(func.count()).select_from(InactiveIngredient))}


@router.get("/interaction-sources")
def isources(db: Session = Depends(get_db)):
    out = []
    for s in db.scalars(select(DataSource).order_by(DataSource.created_at.desc())):
        n = db.scalar(select(func.count()).select_from(DrugInteraction).where(DrugInteraction.source_id == s.id))
        out.append({"id": str(s.id), "name": s.name, "kind": s.kind, "version": s.version, "license": s.license, "url": s.url,
                    "last_updated": s.last_updated, "is_synthetic_test_data": s.is_synthetic_test_data, "interaction_records": n})
    return out


@router.get("/safety-alerts")
def safety_alerts(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), level: str | None = None,
                  db: Session = Depends(get_db)):
    """Aggregate view; no patient identifiers or medication content."""
    q = select(InteractionCheckLog.created_at, InteractionCheckLog.check_type, InteractionCheckLog.overall_level,
               InteractionCheckLog.data_source_status).order_by(InteractionCheckLog.created_at.desc())
    if level:
        q = q.where(InteractionCheckLog.overall_level == level)
    return _page(q, db, page, page_size, lambda r: {"at": r[0], "type": r[1], "level": r[2], "data_source_status": r[3]})


class SourceMeta(BaseModel):
    name: str = Field(min_length=2)
    url: str | None = None
    license: str | None = None
    version: str | None = None
    last_updated: str | None = None
    is_synthetic_test_data: bool = False


class MedImport(BaseModel):
    source: SourceMeta
    medications: list[dict] = Field(max_length=5000)


class InterImport(BaseModel):
    source: SourceMeta
    interactions: list[dict] = Field(max_length=5000)


@router.post("/medications/import")
def import_meds(body: MedImport, request: Request, admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    res = importer.import_medications(db, body.source.model_dump(), body.medications)
    audit(db, "admin.import_medications", admin.id, "data_source", res["source_id"], client_ip(request), detail={"n": len(body.medications)})
    db.commit()
    return res


@router.post("/interactions/import")
def import_inter(body: InterImport, request: Request, admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    res = importer.import_interactions(db, body.source.model_dump(), body.interactions)
    audit(db, "admin.import_interactions", admin.id, "data_source", res["source_id"], client_ip(request), detail={"n": len(body.interactions)})
    db.commit()
    return res


class SettingIn(BaseModel):
    value: dict


@router.get("/settings")
def get_settings_(db: Session = Depends(get_db)):
    return {s.key: s.value for s in db.scalars(select(SystemSetting))}


@router.put("/settings/{key}")
def put_setting(key: str, body: SettingIn, request: Request, admin: User = Depends(require_roles("admin")),
                db: Session = Depends(get_db)):
    if not key.replace("_", "").replace(".", "").isalnum() or len(key) > 100:
        raise HTTPException(422, "Invalid key")
    s = db.get(SystemSetting, key)
    if s:
        s.value, s.updated_at = body.value, security.now()
    else:
        db.add(SystemSetting(key=key, value=body.value, updated_at=security.now()))
    audit(db, "admin.setting_change", admin.id, "system_setting", key, client_ip(request))
    db.commit()
    return {"key": key, "value": body.value}
