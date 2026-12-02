import uuid
from sqlalchemy.orm import Session
from app.models import AuditLog, AccessLog


def audit(db: Session, action: str, actor_id: uuid.UUID | None = None, resource_type: str | None = None,
          resource_id=None, ip: str | None = None, actor_label: str | None = None, detail: dict | None = None):
    """Audit entries carry identifiers and action names only, never health content."""
    db.add(AuditLog(actor_user_id=actor_id, actor_label=actor_label, action=action, resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id else None, ip=ip, detail=detail))


def access(db: Session, accessor_id, patient_id, resource: str, purpose: str | None = None, consent_id=None):
    db.add(AccessLog(accessor_user_id=accessor_id, patient_id=patient_id, resource=resource, purpose=purpose,
                     authorized_by_consent_id=consent_id))
