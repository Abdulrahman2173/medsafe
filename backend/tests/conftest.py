import os
os.environ.update({"APP_ENV": "test", "JWT_SECRET": "t" * 48, "RATE_LIMIT_ENABLED": "false",
                   "DATABASE_URL": "sqlite://"})
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from app.core.config import get_settings
get_settings.cache_clear()
from app.database import session as dbs
from app.database.session import Base, make_engine, get_db
import app.models  # noqa
from app.models import User, UserRole, Pharmacy, CommunicationTemplate
from app.core import security
from app.main import create_app, seed_templates
import app.api.counter as counter_api

SYNTH = {"name": "SYNTHETIC TEST DATA (fictional drugs, not real medicine)", "version": "test-1",
         "license": "test only", "last_updated": "2026-01-01", "is_synthetic_test_data": True}
PW = "Str0ngPassw0rd!"


@pytest.fixture()
def engine():
    eng = make_engine("sqlite://")
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture()
def Session(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def client(Session, monkeypatch):
    app = create_app()

    def _db():
        db = Session()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[get_db] = _db
    monkeypatch.setattr(counter_api, "SessionLocal", Session)
    with Session() as db:
        seed_templates(db)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db(Session):
    with Session() as s:
        yield s


def register(client, email="pat@example.com", **kw):
    body = {"full_name": "Test Patient", "email": email, "password": PW, "date_of_birth": "1990-05-01",
            "preferred_language": "en", "health_data_consent": True, **kw}
    r = client.post("/api/v1/auth/register", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def login(client, email="pat@example.com", pw=PW):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return r.json()


def H(tok):
    return {"Authorization": f"Bearer {tok['access_token']}"}


@pytest.fixture()
def patient(client):
    register(client)
    return H(login(client))


@pytest.fixture()
def patient2(client):
    register(client, "other@example.com", phone="+201000000002")
    return H(login(client, "other@example.com"))


def make_admin(Session, email="admin@example.com"):
    with Session() as db:
        u = User(email=email, password_hash=security.hash_password(PW), full_name="Admin", email_verified=True)
        u.roles.append(UserRole(role="admin"))
        db.add(u)
        db.commit()


@pytest.fixture()
def admin(client, Session):
    make_admin(Session)
    return H(login(client, "admin@example.com"))


CATALOG = [
    {"name": "Alphaprofen", "strength": "200 mg", "dosage_form": "tablet", "manufacturer": "Testco", "barcode": "6221000000011",
     "brands": ["Alphafen"], "active_ingredients": ["alphaprofen"], "inactive_ingredients": ["lactose", "starch"]},
    {"name": "Alphaprofen", "strength": "400 mg", "dosage_form": "tablet", "manufacturer": "Testco", "barcode": "6221000000028",
     "brands": ["Alphafen"], "active_ingredients": ["alphaprofen"], "inactive_ingredients": ["lactose", "starch"]},
    {"name": "Betazole", "strength": "10 mg", "dosage_form": "capsule", "manufacturer": "Testco", "barcode": "6221000000035",
     "active_ingredients": ["betazole"]},  # inactive ingredients unavailable
    {"name": "Gammacillin", "strength": "500 mg", "dosage_form": "capsule", "manufacturer": "Testco",
     "barcode": "6221000000042", "active_ingredients": [{"name": "gammacillin", "class_name": "testcillins"}],
     "inactive_ingredients": []},
    {"name": "Deltacillin", "strength": "250 mg", "dosage_form": "capsule", "manufacturer": "Testco",
     "active_ingredients": [{"name": "deltacillin", "class_name": "testcillins"}], "inactive_ingredients": ["gelatin"]},
    {"name": "Alphafen Plus", "strength": "200 mg", "dosage_form": "tablet", "manufacturer": "Testco",
     "active_ingredients": ["alphaprofen"], "inactive_ingredients": ["sucrose"]},
]
INTER = [{"ingredients": ["alphaprofen", "betazole"], "description": "Synthetic test interaction between alphaprofen and betazole.",
          "severity": "major (test)", "consequences": "Fictional consequence for tests.",
          "recommended_action": "Ask a pharmacist.", "source_reference": "test-fixture-1", "last_updated": "2026-01-01"}]


@pytest.fixture()
def catalog(client, admin):
    r = client.post("/api/v1/admin/medications/import", json={"source": SYNTH, "medications": CATALOG}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def interactions(client, admin, catalog):
    r = client.post("/api/v1/admin/interactions/import", json={"source": SYNTH, "interactions": INTER}, headers=admin)
    assert r.status_code == 200, r.text


def med_id(client, headers, name, strength=None):
    r = client.get("/api/v1/medications/search", params={"q": name}, headers=headers)
    items = [i for i in r.json()["items"] if i["name"].lower() == name.lower() and (strength is None or i["strength"] == strength)]
    assert items, r.json()
    return items[0]["id"]
