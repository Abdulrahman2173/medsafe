import hmac, hashlib, os, uuid
from dataclasses import dataclass
from fastapi import APIRouter, Depends, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core import security
from app.core.config import get_settings
from app.core.deps import client_ip
from app.database.session import get_db, SessionLocal
from app.models import (CounterDevice, CommunicationSession, PatientRequest, CommunicationMessage, CommunicationTemplate,
                        Pharmacy, PharmacyBranch, PharmacyStaff, User, UserSession)
from app.services.audit import audit
from app.services.counter_buttons import BUTTONS, KEYS
from app.services.hub import hub
import jwt

router = APIRouter(prefix="/counter", tags=["counter"])
STAFF_ROLES = {"pharmacist", "receptionist", "pharmacy_owner", "device_operator"}
REPLY_ROLES = {"pharmacist", "pharmacy_owner", "receptionist"}


@dataclass
class Actor:
    kind: str  # device | staff
    pharmacy_id: uuid.UUID
    device: CounterDevice | None = None
    user: User | None = None
    roles: frozenset = frozenset()


def _staff_from_token(db: Session, token: str) -> User | None:
    try:
        data = security.decode_access_token(token)
    except jwt.PyJWTError:
        return None
    s = db.get(UserSession, uuid.UUID(data["sid"]))
    if not s or s.revoked_at:
        return None
    u = db.get(User, uuid.UUID(data["sub"]))
    return u if u and u.is_active else None


def resolve_actor(db: Session, device_token: str | None, bearer: str | None) -> Actor:
    if device_token:
        d = db.scalar(select(CounterDevice).where(CounterDevice.token_hash == security.sha256(device_token)))
        if d and d.is_active:
            d.last_seen_at = security.now()
            return Actor("device", d.pharmacy_id, device=d)
        raise HTTPException(401, "Invalid device token")
    if bearer:
        u = _staff_from_token(db, bearer)
        if u:
            roles = frozenset(r.role for r in u.roles if r.pharmacy_id and r.role in STAFF_ROLES)
            if roles:
                return Actor("staff", None, user=u, roles=roles)  # pharmacy checked per session
    raise HTTPException(401, "Not authenticated")


def actor_dep(request: Request, x_device_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> Actor:
    auth = request.headers.get("authorization", "")
    bearer = auth[7:] if auth.lower().startswith("bearer ") else None
    return resolve_actor(db, x_device_token, bearer)


def _staff_pharmacies(a: Actor) -> set[uuid.UUID]:
    return {r.pharmacy_id for r in a.user.roles if r.pharmacy_id and r.role in STAFF_ROLES}


def _staff_sees(db: Session, a: Actor, s: CommunicationSession) -> bool:
    """Branch scoping, enforced on the server. Owners see every branch of their pharmacy. Other staff see a branched
    session only if they are assigned to that exact branch (PharmacyStaff.branch_id). Old sessions with no branch
    stay pharmacy-wide."""
    roles = {r.role for r in a.user.roles if r.pharmacy_id == s.pharmacy_id and r.role in STAFF_ROLES}
    if not roles:
        return False
    if "pharmacy_owner" in roles or s.branch_id is None:
        return True
    assigned = db.scalar(select(PharmacyStaff.id).where(PharmacyStaff.user_id == a.user.id, PharmacyStaff.pharmacy_id == s.pharmacy_id,
                                                        PharmacyStaff.branch_id == s.branch_id))
    return assigned is not None


def get_session_for(db: Session, a: Actor, sid: uuid.UUID) -> CommunicationSession:
    s = db.get(CommunicationSession, sid)
    ok = False
    if s:
        if a.kind == "device":
            ok = s.device_id == a.device.id
        else:
            ok = _staff_sees(db, a, s)
    if not ok:
        raise HTTPException(404, "Session not found")
    return s


def _staff_role_in(a: Actor, pharmacy_id) -> set[str]:
    return {r.role for r in a.user.roles if r.pharmacy_id == pharmacy_id}


class SessionIn(BaseModel):
    language: str = Field(default="ar", pattern="^(ar|en)$")


class RequestIn(BaseModel):
    button_keys: list[str] = Field(min_length=1, max_length=15)
    free_text: str | None = Field(default=None, max_length=500)


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    sender: str = Field(default="staff", pattern="^(staff|patient)$")
    source: str = Field(default="typed", pattern="^(typed|speech_to_text)$")
    confirmed: bool = True  # sender reviewed/corrected the text before it is shown


class ConsentIn(BaseModel):
    consent_to_store: bool


def _sess(s: CommunicationSession) -> dict:
    return {"id": str(s.id), "device_id": str(s.device_id), "pharmacy_id": str(s.pharmacy_id), "branch_id": str(s.branch_id) if s.branch_id else None, "language": s.language,
            "status": s.status, "started_at": s.started_at, "ended_at": s.ended_at, "consent_to_store": s.consent_to_store,
            "staff_assistance_requested": s.staff_assistance_requested,
            "requests": [{"id": str(r.id), "button_keys": r.button_keys, "free_text": r.free_text, "redacted": r.redacted,
                          "created_at": r.created_at} for r in sorted(s.requests, key=lambda x: x.created_at)],
            "messages": [_msg(m) for m in sorted(s.messages, key=lambda x: x.created_at)]}


def _msg(m: CommunicationMessage) -> dict:
    out = {"id": str(m.id), "sender": m.sender, "text": m.text, "source": m.source, "redacted": m.redacted,
           "created_at": m.created_at}
    if m.source == "speech_to_text":
        out["notice"] = "Automatic transcription reviewed by the speaker. Not a verified medical instruction."
    return out


@router.get("/buttons")
def buttons(a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    ph = db.get(Pharmacy, a.pharmacy_id) if a.pharmacy_id else None
    guidance = (ph.emergency_guidance if ph and ph.emergency_guidance else get_settings().emergency_guidance)
    return {"buttons": BUTTONS, "emergency_guidance": guidance,
            "notice": "For communication only. Selecting a button never recommends a medication."}


@router.get("/templates")
def templates(a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    return [{"key": t.key, "ar": t.text_ar, "en": t.text_en} for t in db.scalars(select(CommunicationTemplate))]


@router.post("/sessions", status_code=201)
def open_session(body: SessionIn, request: Request, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    if a.kind != "device":
        raise HTTPException(403, "Sessions are opened by a registered counter device")
    s = CommunicationSession(device_id=a.device.id, pharmacy_id=a.device.pharmacy_id, branch_id=a.device.branch_id, language=body.language,
                             started_at=security.now())
    db.add(s)
    audit(db, "counter.session_open", None, "communication_session", None, client_ip(request), actor_label=f"device:{a.device.id}")
    db.commit()
    return _sess(s)


@router.get("/sessions")
def list_sessions(status: str = "active", a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    """Staff: active sessions of their pharmacies. History (closed) is only returned for consented sessions
    and only to pharmacists/owners."""
    if a.kind != "staff":
        raise HTTPException(403, "Staff only")
    phs = _staff_pharmacies(a)
    q = select(CommunicationSession).where(CommunicationSession.pharmacy_id.in_(phs), CommunicationSession.status == status)
    if status == "closed":
        q = q.where(CommunicationSession.consent_to_store.is_(True))
        if not any(_staff_role_in(a, p) & {"pharmacist", "pharmacy_owner"} for p in phs):
            raise HTTPException(403, "Session history is limited to pharmacists and owners")
    rows = db.scalars(q.order_by(CommunicationSession.started_at.desc()).limit(300))
    return [_sess(s) for s in rows if _staff_sees(db, a, s)][:100]


@router.get("/sessions/{sid}")
def get_session(sid: uuid.UUID, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    return _sess(get_session_for(db, a, sid))


@router.post("/sessions/{sid}/consent")
def consent(sid: uuid.UUID, body: ConsentIn, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    if a.kind != "device":
        raise HTTPException(403, "Consent is given on the patient's screen")
    s = get_session_for(db, a, sid)
    if s.status != "active":
        raise HTTPException(409, "Session closed")
    s.consent_to_store = body.consent_to_store
    s.consent_at = security.now()
    from app.models import ConsentRecord
    db.add(ConsentRecord(user_id=None, kind="counter_session_storage", granted=body.consent_to_store,
                         scope={"session_id": str(s.id)}))
    db.commit()
    return {"consent_to_store": s.consent_to_store}


@router.post("/sessions/{sid}/requests", status_code=201)
async def add_request(sid: uuid.UUID, body: RequestIn, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    s = get_session_for(db, a, sid)
    if a.kind != "device":
        raise HTTPException(403, "Requests come from the patient's counter screen")
    if s.status != "active":
        raise HTTPException(409, "Session closed")
    bad = [k for k in body.button_keys if k not in KEYS]
    if bad:
        raise HTTPException(422, f"Unknown button keys: {bad}")
    keys = list(dict.fromkeys(body.button_keys))
    r = PatientRequest(session_id=s.id, button_keys=keys, free_text=body.free_text)
    db.add(r)
    if "emergency" in keys:
        s.staff_assistance_requested = True
    db.commit()
    ph = db.get(Pharmacy, s.pharmacy_id)
    out = {"id": str(r.id), "button_keys": keys, "free_text": r.free_text, "staff_assistance_requested": s.staff_assistance_requested,
           "emergency": "emergency" in keys,
           "emergency_guidance": (ph.emergency_guidance or get_settings().emergency_guidance) if "emergency" in keys else None}
    await hub.broadcast(s.id, {"type": "request", "request": out})
    return out


@router.post("/sessions/{sid}/staff-assistance")
async def staff_assistance(sid: uuid.UUID, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    s = get_session_for(db, a, sid)
    if a.kind != "device" or s.status != "active":
        raise HTTPException(403, "Not allowed")
    s.staff_assistance_requested = True
    db.commit()
    await hub.broadcast(s.id, {"type": "staff_assistance_requested"})
    return {"staff_assistance_requested": True}


@router.post("/sessions/{sid}/messages", status_code=201)
async def add_message(sid: uuid.UUID, body: MessageIn, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    s = get_session_for(db, a, sid)
    if s.status != "active":
        raise HTTPException(409, "Session closed")
    if a.kind == "device" and body.sender != "patient":
        raise HTTPException(403, "The counter screen can only send patient messages")
    if a.kind == "staff":
        if body.sender != "staff":
            raise HTTPException(403, "Staff cannot send patient messages")
        if not (_staff_role_in(a, s.pharmacy_id) & REPLY_ROLES):
            raise HTTPException(403, "Your role cannot reply to patients")
    if body.source == "speech_to_text" and not body.confirmed:
        raise HTTPException(422, "Review and confirm the transcription before it is displayed")
    m = CommunicationMessage(session_id=s.id, sender=body.sender, text=body.text.strip(), source=body.source,
                             confirmed_by_sender=True)
    db.add(m)
    db.commit()
    await hub.broadcast(s.id, {"type": "message", "message": _msg(m)})
    return _msg(m)


@router.post("/sessions/{sid}/close")
async def close(sid: uuid.UUID, request: Request, a: Actor = Depends(actor_dep), db: Session = Depends(get_db)):
    s = get_session_for(db, a, sid)
    if s.status == "closed":
        return _sess(s)
    s.status, s.ended_at = "closed", security.now()
    if not s.consent_to_store:
        # No consent: remove identifiable conversation content; keep non-identifying metadata only.
        for r in s.requests:
            r.button_keys, r.free_text, r.redacted = [], None, True
        for m in s.messages:
            m.text, m.redacted = None, True
    audit(db, "counter.session_close", a.user.id if a.user else None, "communication_session", s.id, client_ip(request),
          actor_label=f"device:{a.device.id}" if a.device else None, detail={"stored": s.consent_to_store})
    db.commit()
    await hub.broadcast(s.id, {"type": "closed"})
    return _sess(s)


@router.websocket("/sessions/{sid}/ws")
async def ws(websocket: WebSocket, sid: uuid.UUID):
    """Auth via first client message {"device_token":...} or {"access_token":...} (tokens never in URLs/logs)."""
    await websocket.accept()
    db = SessionLocal()
    try:
        try:
            first = await websocket.receive_json()
            actor = resolve_actor(db, first.get("device_token"), first.get("access_token"))
            get_session_for(db, actor, sid)
        except Exception:
            await websocket.close(code=4401)
            return
        await websocket.send_json({"type": "ready"})
        await hub.join(sid, websocket)
        try:
            while True:
                await websocket.receive_text()  # keep-alive only; writes go through REST for validation
        except WebSocketDisconnect:
            pass
    finally:
        hub.leave(sid, websocket)
        db.close()


@router.post("/demo/pair")
def demo_pair(db: Session = Depends(get_db)):
    """Simulated demo counter for presentations. Only when DEMO_COUNTER=1 (never in production). No real device:
    it returns the token of a device labelled 'Demo counter (simulated)' that belongs to the first pharmacy with an owner."""
    if os.environ.get("DEMO_COUNTER") != "1" or get_settings().app_env == "production":
        raise HTTPException(404, "Not found")
    from app.models import PharmacyStaff
    raw = hmac.new(get_settings().jwt_secret.encode(), b"demo-counter", hashlib.sha256).hexdigest()
    h = security.sha256(raw)
    d = db.scalar(select(CounterDevice).where(CounterDevice.token_hash == h))
    if not d:
        st = db.scalar(select(PharmacyStaff).where(PharmacyStaff.role == "pharmacy_owner"))
        if not st:
            raise HTTPException(409, "No pharmacy with an owner exists yet")
        d = CounterDevice(pharmacy_id=st.pharmacy_id, label="Demo counter (simulated)", token_hash=h)
        db.add(d)
        db.commit()
    return {"device_token": raw, "label": d.label, "simulated": True}


@router.get("/public/branches")
def public_branches(db: Session = Depends(get_db)):
    """Patient-facing: the branches a patient can choose from. Names and cities only."""
    out = []
    for b in db.scalars(select(PharmacyBranch).order_by(PharmacyBranch.name)):
        ph = db.get(Pharmacy, b.pharmacy_id)
        out.append({"id": str(b.id), "name": b.name, "city": b.city, "address": b.address, "pharmacy": ph.name if ph else None})
    return out


class EnterIn(BaseModel):
    branch_id: uuid.UUID


@router.post("/public/enter")
def public_enter(body: EnterIn, db: Session = Depends(get_db)):
    """Patient picks a branch and gets a counter token locked to that branch. Requests then go to that branch only."""
    b = db.get(PharmacyBranch, body.branch_id)
    if not b:
        raise HTTPException(404, "Branch not found")
    raw = hmac.new(get_settings().jwt_secret.encode(), b"web-counter:" + str(b.id).encode(), hashlib.sha256).hexdigest()
    h = security.sha256(raw)
    d = db.scalar(select(CounterDevice).where(CounterDevice.token_hash == h))
    if not d:
        d = CounterDevice(pharmacy_id=b.pharmacy_id, branch_id=b.id, label=f"Patient web counter - {b.name}", token_hash=h)
        db.add(d)
        db.commit()
    return {"device_token": raw, "branch": {"id": str(b.id), "name": b.name, "city": b.city}}
