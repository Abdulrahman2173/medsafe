"""Create or reset staff accounts; passwords are read from files (never printed).
Usage: python -m scripts.set_staff_accounts "MedSafe Pharmacy" role:email:/path/to/passwordfile ...
roles: pharmacy_owner, pharmacist, receptionist"""
import sys
from sqlalchemy import select
from app.core import security
from app.database.session import SessionLocal
from app.models import Pharmacy, PharmacyBranch, PharmacyStaff, User, UserRole
from app.schemas.auth import _check_pw

name = sys.argv[1]
with SessionLocal() as db:
    pharm = db.scalar(select(Pharmacy).where(Pharmacy.name == name)) or Pharmacy(name=name)
    db.add(pharm); db.flush()
    if not pharm.branches:
        db.add(PharmacyBranch(pharmacy_id=pharm.id, name="Main", city="Cairo"))
    for spec in sys.argv[2:]:
        role, email, path = spec.split(":", 2)
        pw = open(path).read().strip(); _check_pw(pw)
        u = db.scalar(select(User).where(User.email == email.lower()))
        if u:
            u.password_hash = security.hash_password(pw); print("password reset:", email)
        else:
            u = User(email=email.lower(), password_hash=security.hash_password(pw), full_name=role.replace("_", " ").title(), email_verified=True, preferred_language="ar")
            u.roles.append(UserRole(role=role, pharmacy_id=pharm.id)); db.add(u); db.flush()
            db.add(PharmacyStaff(pharmacy_id=pharm.id, user_id=u.id, role=role)); print("created:", email, role)
    db.commit()
