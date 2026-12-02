import subprocess, tempfile, os
from datetime import date, datetime, timedelta, timezone
import pytest
from conftest import med_id, register, login, H, PW


def pdftext(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(b)
    try:
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
    finally:
        os.unlink(f.name)


def setup_patient(client, h):
    client.post("/api/v1/patients/me/allergies", headers=h, json={"active_ingredient": "gammacillin", "verification_status": "patient_reported", "severity_reported": "mild"})
    client.post("/api/v1/patients/me/reactions", headers=h, json={"medication_name": "Testx", "what_happened": "rash"})
    client.post("/api/v1/patients/me/medications", headers=h, json={"medication_id": med_id(client, h, "Betazole")})
    client.post("/api/v1/patients/me/medications", headers=h, json={"medication_id": med_id(client, h, "Alphaprofen", "200 mg")})


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_pdf_report_generates(client, patient, interactions, lang):
    setup_patient(client, patient)
    r = client.post("/api/v1/reports/generate", headers=patient, json={"language": lang, "medication_id": med_id(client, patient, "Alphaprofen", "200 mg"),
                    "sections": ["patient", "medications", "allergies", "reactions", "scanned", "interactions"]})
    assert r.status_code == 201, r.text
    d = client.get(f"/api/v1/reports/{r.json()['id']}/download", headers=patient)
    assert d.content[:5] == b"%PDF-" and d.headers["content-type"] == "application/pdf"
    if lang == "en":
        t = pdftext(d.content)
        assert "Medication Safety Report" in t and "SYNTHETIC" in t and "Medical disclaimer" in t and "patient reported" in t.lower()
    assert len(d.content) > 2000


def test_share_requires_authorization_and_is_minimal(client, patient, patient2, interactions):
    setup_patient(client, patient)
    rid = client.post("/api/v1/reports/generate", headers=patient, json={"language": "en"}).json()["id"]
    assert client.post(f"/api/v1/reports/{rid}/share", headers=patient, json={"recipient": "Dr A", "patient_authorization": False}).status_code == 422
    assert client.post(f"/api/v1/reports/{rid}/share", headers=patient2, json={"recipient": "Dr A", "patient_authorization": True}).status_code == 404
    s = client.post(f"/api/v1/reports/{rid}/share", headers=patient, json={"recipient": "Dr A", "patient_authorization": True, "sections": ["allergies"]})
    assert s.status_code == 200
    tok = s.json()["share_url"].split("/api/v1")[1]
    pub = client.get("/api/v1" + tok)
    assert pub.status_code == 200
    t = pdftext(pub.content)
    assert "gammacillin" in t.lower() and "Betazole" not in t and "Testx" not in t
    assert client.get("/api/v1/reports/shared/not-a-token").status_code == 404


def test_expired_share_link(client, patient, Session):
    rid = client.post("/api/v1/reports/generate", headers=patient, json={"language": "en", "sections": ["patient"]}).json()["id"]
    url = client.post(f"/api/v1/reports/{rid}/share", headers=patient, json={"recipient": "Dr A", "patient_authorization": True}).json()["share_url"]
    from app.models import MedicalReport
    with Session() as db:
        r = db.query(MedicalReport).one(); r.share_expires_at = datetime.now(timezone.utc) - timedelta(hours=1); db.commit()
    assert client.get("/api/v1" + url.split("/api/v1")[1]).status_code == 404


def test_reports_not_visible_to_other_patients(client, patient, patient2):
    rid = client.post("/api/v1/reports/generate", headers=patient, json={"language": "en", "sections": ["patient"]}).json()["id"]
    assert client.get(f"/api/v1/reports/{rid}/download", headers=patient2).status_code == 404
    assert client.get("/api/v1/reports", headers=patient2).json() == []


def _med(client, h):
    return client.post("/api/v1/patients/me/medications", headers=h, json={"custom_name": "My pills"}).json()["id"]


def test_reminder_requires_professional_schedule_confirmation(client, patient):
    pm = _med(client, patient)
    body = {"patient_medication_id": pm, "times_of_day": ["08:00"], "start_date": date.today().isoformat(), "schedule_source": "prescription",
            "confirm_schedule_from_professional": False}
    assert client.post("/api/v1/reminders", headers=patient, json=body).status_code == 422
    assert client.post("/api/v1/reminders", headers=patient, json={**body, "confirm_schedule_from_professional": True, "times_of_day": ["25:00"]}).status_code == 422
    assert client.post("/api/v1/reminders", headers=patient, json={**body, "confirm_schedule_from_professional": True}).status_code == 201


def test_reminder_missed_and_confirm(client, patient):
    pm = _med(client, patient)
    t1 = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%H:%M")
    client.post("/api/v1/reminders", headers=patient, json={"patient_medication_id": pm, "times_of_day": [t1],
                "start_date": (date.today() - timedelta(days=2)).isoformat(), "schedule_source": "healthcare_professional",
                "confirm_schedule_from_professional": True, "grace_minutes": 30, "timezone": "UTC"})
    n = client.get("/api/v1/notifications", headers=patient).json()
    assert any(x["kind"] == "missed_reminder" for x in n)
    t2 = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime("%H:%M")
    client.post("/api/v1/reminders", headers=patient, json={"patient_medication_id": pm, "times_of_day": [t2],
                "start_date": date.today().isoformat(), "schedule_source": "prescription", "confirm_schedule_from_professional": True, "timezone": "UTC"})
    due = client.get("/api/v1/reminders/due", headers=patient).json()
    assert due
    assert client.post(f"/api/v1/reminders/events/{due[0]['event_id']}/confirm", headers=patient).status_code == 200
    assert all(d["event_id"] != due[0]["event_id"] for d in client.get("/api/v1/reminders/due", headers=patient).json())


def test_reminder_object_level_authz(client, patient, patient2):
    pm = _med(client, patient)
    assert client.post("/api/v1/reminders", headers=patient2, json={"patient_medication_id": pm, "times_of_day": ["08:00"],
           "start_date": date.today().isoformat(), "schedule_source": "prescription", "confirm_schedule_from_professional": True}).status_code == 404


@pytest.fixture()
def counter_env(client, Session, admin):
    register(client, "owner@example.com", phone="+201000000003")
    ph = client.post("/api/v1/pharmacies", headers=admin, json={"name": "Test Pharmacy", "owner_email": "owner@example.com",
                     "emergency_guidance": "Dial 123 (facility configured)"}).json()
    owner = H(login(client, "owner@example.com"))
    dev = client.post(f"/api/v1/pharmacies/{ph['id']}/devices", headers=owner, json={"label": "Counter 1"}).json()
    staff = {}
    client.post(f"/api/v1/pharmacies/{ph['id']}/staff", headers=owner, json={"full_name": "Pharmacist X", "email": "pharmacist@example.com", "password": PW, "role": "pharmacist"})
    staff["pharmacist"] = H(login(client, "pharmacist@example.com"))
    # The API only creates pharmacists now; receptionist is a legacy role, so insert one directly.
    from app.core import security
    from app.models.auth import User, UserRole
    from app.models.facility import PharmacyStaff
    import uuid as _uuid
    with Session() as s:
        u = User(email="receptionist@example.com", password_hash=security.hash_password(PW), full_name="Receptionist X", email_verified=False)
        s.add(u); s.flush()
        s.add(UserRole(user_id=u.id, role="receptionist", pharmacy_id=_uuid.UUID(ph["id"])))
        s.add(PharmacyStaff(pharmacy_id=_uuid.UUID(ph["id"]), user_id=u.id, role="receptionist"))
        s.commit()
    staff["receptionist"] = H(login(client, "receptionist@example.com"))
    return {"ph": ph["id"], "owner": owner, "dev": {"X-Device-Token": dev["device_token"]}, "dev_id": dev["id"], **staff}


def test_fifteen_buttons_and_emergency_guidance(client, counter_env):
    r = client.get("/api/v1/counter/buttons", headers=counter_env["dev"]).json()
    assert len(r["buttons"]) == 15 and all(b["ar"] and b["en"] and b["icon"] for b in r["buttons"])
    assert r["emergency_guidance"] == "Dial 123 (facility configured)" and "never recommends" in r["notice"]


def test_session_flow_multi_select_and_staff_reply(client, counter_env):
    e = counter_env
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={"language": "ar"}).json()["id"]
    r = client.post(f"/api/v1/counter/sessions/{sid}/requests", headers=e["dev"], json={"button_keys": ["headache", "fever", "headache"]}).json()
    assert r["button_keys"] == ["headache", "fever"] and not r["emergency"]
    assert client.post(f"/api/v1/counter/sessions/{sid}/requests", headers=e["dev"], json={"button_keys": ["bogus"]}).status_code == 422
    em = client.post(f"/api/v1/counter/sessions/{sid}/requests", headers=e["dev"], json={"button_keys": ["emergency"]}).json()
    assert em["emergency"] and em["emergency_guidance"] == "Dial 123 (facility configured)"
    assert client.get("/api/v1/counter/sessions", headers=e["pharmacist"]).json()[0]["staff_assistance_requested"] is True
    assert client.post(f"/api/v1/counter/sessions/{sid}/messages", headers=e["pharmacist"], json={"text": "Please wait"}).status_code == 201
    assert client.post(f"/api/v1/counter/sessions/{sid}/messages", headers=e["dev"], json={"text": "hi", "sender": "staff"}).status_code == 403
    assert client.post(f"/api/v1/counter/sessions/{sid}/messages", headers=e["pharmacist"], json={"text": "hi", "sender": "patient"}).status_code == 403
    assert len(client.get(f"/api/v1/counter/sessions/{sid}", headers=e["dev"]).json()["messages"]) == 1


def test_speech_to_text_must_be_confirmed(client, counter_env):
    e = counter_env
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).json()["id"]
    p = f"/api/v1/counter/sessions/{sid}/messages"
    assert client.post(p, headers=e["pharmacist"], json={"text": "x", "source": "speech_to_text", "confirmed": False}).status_code == 422
    ok = client.post(p, headers=e["pharmacist"], json={"text": "x", "source": "speech_to_text", "confirmed": True}).json()
    assert "Not a verified medical instruction" in ok["notice"]


def test_no_storage_without_consent_content_redacted_on_close(client, counter_env):
    e = counter_env
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).json()["id"]
    client.post(f"/api/v1/counter/sessions/{sid}/requests", headers=e["dev"], json={"button_keys": ["allergy"], "free_text": "private text"})
    client.post(f"/api/v1/counter/sessions/{sid}/messages", headers=e["pharmacist"], json={"text": "private reply"})
    c = client.post(f"/api/v1/counter/sessions/{sid}/close", headers=e["pharmacist"]).json()
    assert c["status"] == "closed" and c["ended_at"] and "private" not in str(c)
    assert c["requests"][0]["redacted"] and c["messages"][0]["redacted"]
    assert client.get("/api/v1/counter/sessions?status=closed", headers=e["pharmacist"]).json() == []


def test_consented_session_is_kept_and_history_role_limited(client, counter_env):
    e = counter_env
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).json()["id"]
    assert client.post(f"/api/v1/counter/sessions/{sid}/consent", headers=e["pharmacist"], json={"consent_to_store": True}).status_code == 403
    client.post(f"/api/v1/counter/sessions/{sid}/consent", headers=e["dev"], json={"consent_to_store": True})
    client.post(f"/api/v1/counter/sessions/{sid}/requests", headers=e["dev"], json={"button_keys": ["cough"]})
    client.post(f"/api/v1/counter/sessions/{sid}/close", headers=e["dev"])
    hist = client.get("/api/v1/counter/sessions?status=closed", headers=e["pharmacist"]).json()
    assert hist[0]["requests"][0]["button_keys"] == ["cough"]
    assert client.get("/api/v1/counter/sessions?status=closed", headers=e["receptionist"]).status_code == 403


def test_receptionist_has_no_patient_medical_access(client, counter_env, patient):
    e = counter_env
    for p in ("/patients/me", "/patients/me/medications", "/safety/history", "/admin/overview"):
        assert client.get("/api/v1" + p, headers=e["receptionist"]).status_code == 403
    assert client.get(f"/api/v1/pharmacies/{e['ph']}/staff", headers=e["receptionist"]).status_code == 404


def test_cross_tenant_isolation(client, counter_env, admin):
    e = counter_env
    register(client, "owner2@example.com", phone="+201000000004")
    ph2 = client.post("/api/v1/pharmacies", headers=admin, json={"name": "Other", "owner_email": "owner2@example.com"}).json()
    o2 = H(login(client, "owner2@example.com"))
    dev2 = client.post(f"/api/v1/pharmacies/{ph2['id']}/devices", headers=o2, json={"label": "d"}).json()
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).json()["id"]
    assert client.get(f"/api/v1/counter/sessions/{sid}", headers={"X-Device-Token": dev2["device_token"]}).status_code == 404
    assert client.get(f"/api/v1/counter/sessions/{sid}", headers=o2).status_code == 404
    assert client.get(f"/api/v1/pharmacies/{e['ph']}/devices", headers=o2).status_code == 404
    assert client.get("/api/v1/counter/sessions", headers=o2).json() == []


def test_invalid_and_deactivated_device(client, counter_env):
    e = counter_env
    assert client.post("/api/v1/counter/sessions", headers={"X-Device-Token": "bad"}, json={}).status_code == 401
    assert client.post("/api/v1/counter/sessions", json={}).status_code == 401
    client.post(f"/api/v1/pharmacies/{e['ph']}/devices/{e['dev_id']}/deactivate", headers=e["owner"])
    assert client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).status_code == 401


def test_websocket_real_time_delivery(client, counter_env):
    e = counter_env
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).json()["id"]
    tok = e["pharmacist"]["Authorization"].split()[1]
    with client.websocket_connect(f"/api/v1/counter/sessions/{sid}/ws") as ws:
        ws.send_json({"access_token": tok})
        assert ws.receive_json()["type"] == "ready"
        client.post(f"/api/v1/counter/sessions/{sid}/requests", headers=e["dev"], json={"button_keys": ["fever"]})
        ev = ws.receive_json()
        assert ev["type"] == "request" and ev["request"]["button_keys"] == ["fever"]
    with client.websocket_connect(f"/api/v1/counter/sessions/{sid}/ws") as ws:
        ws.send_json({"device_token": "wrong"})
        with pytest.raises(Exception):
            ws.receive_json()


def test_templates_and_analytics(client, counter_env):
    e = counter_env
    assert len(client.get("/api/v1/counter/templates", headers=e["pharmacist"]).json()) >= 5
    sid = client.post("/api/v1/counter/sessions", headers=e["dev"], json={}).json()["id"]
    client.post(f"/api/v1/counter/sessions/{sid}/close", headers=e["dev"])
    a = client.get(f"/api/v1/pharmacies/{e['ph']}/analytics", headers=e["owner"]).json()
    assert a["total_sessions"] == 1 and a["active_sessions"] == 0
    assert client.get(f"/api/v1/pharmacies/{e['ph']}/analytics", headers=e["receptionist"]).status_code == 404


def test_db_constraints(Session):
    from sqlalchemy.exc import IntegrityError
    from app.models import PatientAllergy, MedicationIngredient
    import uuid
    with Session() as db:
        db.add(PatientAllergy(patient_id=uuid.uuid4(), severity_reported="x"))
        with pytest.raises(IntegrityError):
            db.commit()
    with Session() as db:
        db.add(MedicationIngredient(medication_id=uuid.uuid4()))
        with pytest.raises(IntegrityError):
            db.commit()


def test_admin_import_and_overview(client, admin, interactions):
    o = client.get("/api/v1/admin/overview", headers=admin).json()
    assert o["medications_in_catalog"] == 6 and o["interaction_records"] == 1
    assert all(s["is_synthetic_test_data"] for s in client.get("/api/v1/admin/interaction-sources", headers=admin).json())
    bad = client.post("/api/v1/admin/interactions/import", headers=admin, json={"source": {"name": "Incomplete src"}, "interactions": [{"ingredients": ["a"]}]}).json()
    assert bad["imported"] == 0 and bad["rejected"] == 1
