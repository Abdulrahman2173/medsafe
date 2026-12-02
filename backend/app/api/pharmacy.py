import uuid
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.core import security
from app.core.deps import current_user, require_roles, client_ip, roles_of
from app.database.session import get_db
from app.models import User, UserRole, Pharmacy, PharmacyBranch, PharmacyStaff, CounterDevice, CommunicationSession
from app.schemas.auth import _check_pw
from app.services.audit import audit

router = APIRouter(prefix="/pharmacies", tags=["pharmacy-management"])
MANAGE = {"pharmacy_owner"}
STAFF_ROLES = ("pharmacist", "receptionist", "device_operator")


def _scope(db, user: User, pid: uuid.UUID, *roles: str) -> Pharmacy:
    ph = db.get(Pharmacy, pid)
    allowed = ("admin" in roles_of(user)) or any(r.pharmacy_id == pid and r.role in roles for r in user.roles)
    if not ph or not allowed:
        raise HTTPException(404, "Pharmacy not found")  # no existence leak across tenants
    return ph


class PharmacyIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    license_number: str | None = None
    owner_email: EmailStr
    emergency_guidance: str | None = Field(default=None, max_length=500)


class PharmacyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    emergency_guidance: str | None = Field(default=None, max_length=500)


class BranchIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str | None = None
    city: str | None = None


class DeviceIn(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    branch_id: uuid.UUID | None = None


class StaffIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str
    role: str = Field(pattern="^pharmacist$")
    branch_id: uuid.UUID | None = None


@router.post("", status_code=201)
def create(body: PharmacyIn, request: Request, admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    owner = db.scalar(select(User).where(User.email == body.owner_email.lower()))
    if not owner:
        raise HTTPException(404, "Owner account not found; the owner must register first")
    ph = Pharmacy(name=body.name, license_number=body.license_number, emergency_guidance=body.emergency_guidance)
    db.add(ph)
    db.flush()
    db.add(UserRole(user_id=owner.id, role="pharmacy_owner", pharmacy_id=ph.id))
    db.add(PharmacyStaff(pharmacy_id=ph.id, user_id=owner.id, role="pharmacy_owner"))
    audit(db, "pharmacy.create", admin.id, "pharmacy", ph.id, client_ip(request))
    db.commit()
    return {"id": str(ph.id), "name": ph.name}


@router.get("")
def mine(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = {r.pharmacy_id for r in user.roles if r.pharmacy_id}
    return [{"id": str(p.id), "name": p.name, "emergency_guidance": p.emergency_guidance}
            for p in db.scalars(select(Pharmacy).where(Pharmacy.id.in_(ids)))] if ids else []


@router.put("/{pid}")
def update(pid: uuid.UUID, body: PharmacyUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ph = _scope(db, user, pid, "pharmacy_owner")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(ph, k, v)
    db.commit()
    return {"id": str(ph.id), "name": ph.name, "emergency_guidance": ph.emergency_guidance}


@router.post("/{pid}/branches", status_code=201)
def add_branch(pid: uuid.UUID, body: BranchIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner")
    b = PharmacyBranch(pharmacy_id=pid, **body.model_dump())
    db.add(b)
    db.commit()
    return {"id": str(b.id), "name": b.name}


@router.get("/{pid}/branches")
def branches(pid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner", "pharmacist")
    return [{"id": str(b.id), "name": b.name, "address": b.address, "city": b.city}
            for b in db.scalars(select(PharmacyBranch).where(PharmacyBranch.pharmacy_id == pid))]


@router.post("/{pid}/devices", status_code=201)
def register_device(pid: uuid.UUID, body: DeviceIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner", "device_operator")
    if body.branch_id:
        b = db.get(PharmacyBranch, body.branch_id)
        if not b or b.pharmacy_id != pid:
            raise HTTPException(422, "Branch does not belong to this pharmacy")
    raw = security.new_opaque_token()
    d = CounterDevice(pharmacy_id=pid, branch_id=body.branch_id, label=body.label, token_hash=security.sha256(raw))
    db.add(d)
    db.flush()
    audit(db, "device.register", user.id, "counter_device", d.id, client_ip(request))
    db.commit()
    return {"id": str(d.id), "label": d.label, "device_token": raw,
            "note": "Store this token on the counter tablet now. It cannot be shown again."}


@router.get("/{pid}/devices")
def devices(pid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner", "pharmacist", "device_operator")
    now = security.now()
    return [{"id": str(d.id), "label": d.label, "is_active": d.is_active, "last_seen_at": d.last_seen_at,
             "status": ("offline" if not d.last_seen_at or now - d.last_seen_at > timedelta(minutes=10) else "online")
             if d.is_active else "disabled"}
            for d in db.scalars(select(CounterDevice).where(CounterDevice.pharmacy_id == pid))]


@router.post("/{pid}/devices/{did}/deactivate")
def deactivate(pid: uuid.UUID, did: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner", "device_operator")
    d = db.get(CounterDevice, did)
    if not d or d.pharmacy_id != pid:
        raise HTTPException(404, "Not found")
    d.is_active = False
    db.commit()
    return {"success": True}


@router.post("/{pid}/staff", status_code=201)
def add_staff(pid: uuid.UUID, body: StaffIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner")
    try:
        _check_pw(body.password)
    except ValueError as e:
        raise HTTPException(422, str(e))
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not u:
        u = User(email=body.email.lower(), password_hash=security.hash_password(body.password), full_name=body.full_name,
                 email_verified=False)
        db.add(u)
        db.flush()
    u.roles.append(UserRole(role=body.role, pharmacy_id=pid))
    db.add(PharmacyStaff(pharmacy_id=pid, user_id=u.id, role=body.role, branch_id=body.branch_id))
    audit(db, "pharmacy.add_staff", user.id, "user", u.id, client_ip(request), detail={"role": body.role})
    db.commit()
    return {"id": str(u.id), "email": u.email, "role": body.role}


@router.get("/{pid}/staff")
def staff(pid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner")
    rows = db.execute(select(PharmacyStaff, User).join(User, User.id == PharmacyStaff.user_id)
                      .where(PharmacyStaff.pharmacy_id == pid)).all()
    return [{"user_id": str(u.id), "full_name": u.full_name, "email": u.email, "role": s.role,
             "branch_id": str(s.branch_id) if s.branch_id else None} for s, u in rows]


@router.get("/{pid}/analytics")
def analytics(pid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _scope(db, user, pid, "pharmacy_owner", "pharmacist")
    total = db.scalar(select(func.count()).select_from(CommunicationSession).where(CommunicationSession.pharmacy_id == pid))
    active = db.scalar(select(func.count()).select_from(CommunicationSession).where(
        CommunicationSession.pharmacy_id == pid, CommunicationSession.status == "active"))
    sessions = db.scalars(select(CommunicationSession).where(CommunicationSession.pharmacy_id == pid)).all()
    per_day: dict[str, int] = {}
    durations = []
    for s in sessions:
        per_day[s.started_at.date().isoformat()] = per_day.get(s.started_at.date().isoformat(), 0) + 1
        if s.ended_at:
            durations.append((s.ended_at - s.started_at).total_seconds())
    return {"total_sessions": total, "active_sessions": active, "sessions_per_day": per_day,
            "avg_session_seconds": round(sum(durations) / len(durations), 1) if durations else None,
            "staff_assistance_requests": sum(1 for s in sessions if s.staff_assistance_requested),
            "note": "Aggregates only. Button choices are not stored unless the patient consented."}


class StaffBranchIn(BaseModel):
    branch_id: uuid.UUID | None = None


@router.put("/{pid}/staff/{uid}/branch")
def set_staff_branch(pid: uuid.UUID, uid: uuid.UUID, body: StaffBranchIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Owner assigns a staff member to a branch. Counter requests for that branch are then visible to them."""
    _scope(db, user, pid, "pharmacy_owner")
    if body.branch_id:
        b = db.get(PharmacyBranch, body.branch_id)
        if not b or b.pharmacy_id != pid:
            raise HTTPException(404, "Branch not found in this pharmacy")
    st = db.scalar(select(PharmacyStaff).where(PharmacyStaff.pharmacy_id == pid, PharmacyStaff.user_id == uid))
    if not st:
        raise HTTPException(404, "Staff member not found")
    st.branch_id = body.branch_id
    db.commit()
    return {"user_id": str(uid), "branch_id": str(body.branch_id) if body.branch_id else None}
