"""Create an administrator. Usage: python -m scripts.create_admin admin@example.com   (password read from prompt/env ADMIN_PASSWORD)"""
import getpass, os, sys
from sqlalchemy import select
from app.core import security
from app.database.session import SessionLocal
from app.models import User, UserRole

email = sys.argv[1].lower()
pw = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password (min 10 chars, letters+digits): ")
from app.schemas.auth import _check_pw
_check_pw(pw)
with SessionLocal() as db:
    if db.scalar(select(User).where(User.email == email)):
        sys.exit("User exists")
    u = User(email=email, password_hash=security.hash_password(pw), full_name="Administrator", email_verified=True)
    u.roles.append(UserRole(role="admin"))
    db.add(u)
    db.commit()
    print("Admin created:", email)
