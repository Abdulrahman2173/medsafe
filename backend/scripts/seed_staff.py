"""Create a pharmacy with an owner and a pharmacist (staff accounts). Passwords come from env, never printed.
Usage: OWNER_PASSWORD=... PHARMACIST_PASSWORD=... python -m scripts.seed_staff "Pharmacy name" owner@x.com pharmacist@x.com"""
import os, sys
from sqlalchemy import select
from app.core import security
from app.database.session import SessionLocal
from app.models import Pharmacy, PharmacyBranch, PharmacyStaff, User, UserRole
from app.schemas.auth import _check_pw

name, owner_email, ph_email = sys.argv[1], sys.argv[2].lower(), sys.argv[3].lower()
for k in ("OWNER_PASSWORD", "PHARMACIST_PASSWORD"):
    _check_pw(os.environ[k])
with SessionLocal() as db:
    pharm = db.scalar(select(Pharmacy).where(Pharmacy.name == name)) or Pharmacy(name=name)
    db.add(pharm); db.flush()
    if not pharm.branches:
        db.add(PharmacyBranch(pharmacy_id=pharm.id, name="Main", city="Cairo"))
    for email, role, full, pw in ((owner_email, "pharmacy_owner", "Pharmacy Owner", os.environ["OWNER_PASSWORD"]),
                                  (ph_email, "pharmacist", "Pharmacist", os.environ["PHARMACIST_PASSWORD"])):
        if db.scalar(select(User).where(User.email == email)):
            print("exists:", email); continue
        u = User(email=email, password_hash=security.hash_password(pw), full_name=full, email_verified=True, preferred_language="ar")
        u.roles.append(UserRole(role=role, pharmacy_id=pharm.id))
        db.add(u); db.flush()
        db.add(PharmacyStaff(pharmacy_id=pharm.id, user_id=u.id, role=role))
        print("created:", email, role)
    db.commit()
