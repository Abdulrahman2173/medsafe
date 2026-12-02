import uuid
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core import security
from app.models import User, UserSession, PatientProfile

bearer = HTTPBearer(auto_error=False)


def current_user(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if cred is None:
        raise HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    try:
        data = security.decode_access_token(cred.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    sess = db.get(UserSession, uuid.UUID(data["sid"]))
    if not sess or sess.revoked_at is not None:
        raise HTTPException(401, "Session ended")
    user = db.get(User, uuid.UUID(data["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "Account unavailable")
    request.state.user_id = user.id
    return user


def roles_of(user: User) -> set[str]:
    return {r.role for r in user.roles}


def require_roles(*allowed: str):
    def dep(user: User = Depends(current_user)) -> User:
        if not (roles_of(user) & set(allowed)):
            raise HTTPException(403, "Insufficient permissions")
        return user
    return dep


def current_patient(user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)) -> PatientProfile:
    p = db.scalar(select(PatientProfile).where(PatientProfile.user_id == user.id))
    if not p:
        raise HTTPException(404, "Patient profile not found")
    return p


def pharmacy_ids_for(user: User, *roles: str) -> set[uuid.UUID]:
    return {r.pharmacy_id for r in user.roles if r.pharmacy_id and (not roles or r.role in roles)}


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
