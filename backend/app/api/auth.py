from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core import security
from app.core.config import get_settings
from app.core.deps import current_user, client_ip, bearer
from app.database.session import get_db
from app.models import (User, UserRole, UserSession, PatientProfile, EmergencyContact, PasswordResetToken,
                        ConsentRecord)
from app.schemas.auth import RegisterIn, LoginIn, RefreshIn, ForgotIn, ResetIn, VerifyEmailIn, TokenOut
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_FAILS, LOCK_MIN = 5, 15


def _issue(db: Session, user: User, request: Request) -> TokenOut:
    s = get_settings()
    raw = security.new_opaque_token()
    sess = UserSession(user_id=user.id, refresh_token_hash=security.sha256(raw),
                       expires_at=security.now() + timedelta(days=s.refresh_token_days),
                       user_agent=(request.headers.get("user-agent") or "")[:300])
    db.add(sess)
    db.flush()
    roles = sorted({r.role for r in user.roles})
    return TokenOut(access_token=security.create_access_token(user.id, roles, sess.id), refresh_token=raw,
                    expires_in=s.access_token_minutes * 60, roles=roles)


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    if body.phone and db.scalar(select(User).where(User.phone == body.phone)):
        raise HTTPException(409, "An account with this phone already exists")
    verify_raw = security.new_opaque_token()
    user = User(email=email, phone=body.phone, password_hash=security.hash_password(body.password),
                full_name=body.full_name, preferred_language=body.preferred_language,
                email_verification_token_hash=security.sha256(verify_raw))
    user.roles.append(UserRole(role="patient"))
    db.add(user)
    db.flush()
    consent = ConsentRecord(user_id=user.id, kind="health_data_processing", granted=True,
                            scope={"purpose": "medication safety support"})
    db.add(consent)
    prof = PatientProfile(user_id=user.id, date_of_birth=body.date_of_birth, health_data_consent_at=security.now())
    if body.emergency_contact:
        prof.emergency_contact = EmergencyContact(name=body.emergency_contact.name, phone=body.emergency_contact.phone,
                                                  relationship_=body.emergency_contact.relationship)
    db.add(prof)
    audit(db, "auth.register", user.id, "user", user.id, client_ip(request))
    db.commit()
    out = {"id": str(user.id), "email": user.email, "email_verification_required": True}
    if not get_settings().is_prod:
        # No email/SMS provider is configured in this build: the token is only exposed outside production.
        out["dev_email_verification_token"] = verify_raw
    return out


@router.post("/verify-email")
def verify_email(body: VerifyEmailIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email_verification_token_hash == security.sha256(body.token)))
    if not user:
        raise HTTPException(400, "Invalid verification token")
    user.email_verified = True
    user.email_verification_token_hash = None
    db.commit()
    return {"success": True}


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    generic = HTTPException(401, "Invalid email or password")
    if not user or not user.is_active:
        security.verify_password(body.password, security.hash_password("x"))  # equalise timing
        raise generic
    if user.locked_until and user.locked_until > security.now():
        raise HTTPException(429, "Account temporarily locked. Try again later.")
    if not security.verify_password(body.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILS:
            user.locked_until = security.now() + timedelta(minutes=LOCK_MIN)
            user.failed_logins = 0
            audit(db, "auth.lockout", user.id, "user", user.id, client_ip(request))
        db.commit()
        raise generic
    user.failed_logins = 0
    user.locked_until = None
    tok = _issue(db, user, request)
    audit(db, "auth.login", user.id, "user", user.id, client_ip(request))
    db.commit()
    return tok


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, request: Request, db: Session = Depends(get_db)):
    sess = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == security.sha256(body.refresh_token)))
    if not sess or sess.revoked_at is not None or sess.expires_at < security.now():
        if sess and sess.revoked_at is not None:  # reuse of a rotated token: revoke the whole family of this user
            for s2 in db.scalars(select(UserSession).where(UserSession.user_id == sess.user_id,
                                                            UserSession.revoked_at.is_(None))):
                s2.revoked_at = security.now()
            audit(db, "auth.refresh_reuse_detected", sess.user_id, "user", sess.user_id, client_ip(request))
            db.commit()
        raise HTTPException(401, "Invalid refresh token")
    user = db.get(User, sess.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Account unavailable")
    sess.revoked_at = security.now()  # rotation
    tok = _issue(db, user, request)
    db.commit()
    return tok


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), cred: HTTPAuthorizationCredentials = Depends(bearer),
           db: Session = Depends(get_db)):
    import uuid
    sid = uuid.UUID(security.decode_access_token(cred.credentials)["sid"])
    sess = db.get(UserSession, sid)
    if sess:
        sess.revoked_at = security.now()
    audit(db, "auth.logout", user.id, "user", user.id, client_ip(request))
    db.commit()
    return {"success": True}


@router.post("/forgot-password")
def forgot(body: ForgotIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    out = {"success": True, "message": "If the account exists, reset instructions were sent."}
    if user and user.is_active:
        raw = security.new_opaque_token()
        db.add(PasswordResetToken(user_id=user.id, token_hash=security.sha256(raw),
                                  expires_at=security.now() + timedelta(minutes=30)))
        db.commit()
        if not get_settings().is_prod:
            out["dev_reset_token"] = raw  # no email provider configured; never returned in production
    return out


@router.post("/reset-password")
def reset(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    t = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == security.sha256(body.token)))
    if not t or t.used_at or t.expires_at < security.now():
        raise HTTPException(400, "Invalid or expired reset token")
    user = db.get(User, t.user_id)
    user.password_hash = security.hash_password(body.new_password)
    user.failed_logins, user.locked_until = 0, None
    t.used_at = security.now()
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))):
        s.revoked_at = security.now()
    audit(db, "auth.password_reset", user.id, "user", user.id, client_ip(request))
    db.commit()
    return {"success": True}


from pydantic import BaseModel, Field


class MeUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ()-]{7,20}$")
    preferred_language: str | None = Field(default=None, pattern="^(ar|en)$")


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": str(user.id), "email": user.email, "full_name": user.full_name, "phone": user.phone,
            "preferred_language": user.preferred_language,
            "roles": sorted({r.role for r in user.roles}),
            "pharmacy_ids": sorted({str(r.pharmacy_id) for r in user.roles if r.pharmacy_id})}


@router.put("/me")
def update_me_account(body: MeUpdate, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.phone is not None:
        user.phone = body.phone
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
    audit(db, "account.update", user.id, "user", user.id, client_ip(request))
    db.commit()
    return me(user)


@router.post("/change-password")
def change_password(body: PasswordChangeIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from app.schemas.auth import _check_pw
    if not security.verify_password(body.current_password, user.password_hash):
        raise HTTPException(401, "Current password is incorrect")
    try:
        _check_pw(body.new_password)
    except ValueError as e:
        raise HTTPException(422, str(e))
    user.password_hash = security.hash_password(body.new_password)
    audit(db, "account.change_password", user.id, "user", user.id, client_ip(request))
    db.commit()
    return {"ok": True}
