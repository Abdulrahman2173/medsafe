from conftest import register, login, H, PW


def test_profile_age_and_update(client, patient):
    r = client.get("/api/v1/patients/me", headers=patient).json()
    assert r["age"] >= 35 and r["preferred_language"] == "en"
    r = client.put("/api/v1/patients/me", headers=patient, json={"conditions": [
        {"name": "Asthma", "verification_status": "confirmed_by_professional"}], "notes": "x",
        "emergency_contact": {"name": "Mum", "phone": "+201000000009"}}).json()
    assert r["conditions"][0]["name"] == "Asthma" and r["emergency_contact"]["name"] == "Mum"


def test_allergy_crud_and_validation(client, patient):
    assert client.post("/api/v1/patients/me/allergies", headers=patient, json={"reaction_type": "rash"}).status_code == 422
    assert client.post("/api/v1/patients/me/allergies", headers=patient, json={"active_ingredient": "x", "severity_reported": "bogus"}).status_code == 422
    a = client.post("/api/v1/patients/me/allergies", headers=patient, json={"active_ingredient": "alphaprofen",
                    "severity_reported": "severe", "verification_status": "suspected"})
    assert a.status_code == 201
    aid = a.json()["id"]
    u = client.put(f"/api/v1/patients/me/allergies/{aid}", headers=patient, json={"active_ingredient": "alphaprofen",
                   "verification_status": "ruled_out"})
    assert u.json()["verification_status"] == "ruled_out"
    assert client.delete(f"/api/v1/patients/me/allergies/{aid}", headers=patient).status_code == 204
    assert client.get("/api/v1/patients/me/allergies", headers=patient).json() == []


def test_object_level_authorization(client, patient, patient2):
    aid = client.post("/api/v1/patients/me/allergies", headers=patient, json={"active_ingredient": "x"}).json()["id"]
    assert client.put(f"/api/v1/patients/me/allergies/{aid}", headers=patient2, json={"active_ingredient": "hack"}).status_code == 404
    assert client.delete(f"/api/v1/patients/me/allergies/{aid}", headers=patient2).status_code == 404
    assert client.get("/api/v1/patients/me/allergies", headers=patient2).json() == []
    rid = client.post("/api/v1/patients/me/reactions", headers=patient, json={"medication_name": "m", "what_happened": "rash"}).json()["id"]
    assert client.get(f"/api/v1/patients/me/reactions/{rid}", headers=patient2).status_code == 404


def test_patient_cannot_use_admin_or_pharmacy_apis(client, patient):
    for path in ("/admin/overview", "/admin/users", "/admin/audit-logs", "/admin/devices"):
        assert client.get("/api/v1" + path, headers=patient).status_code == 403
    assert client.post("/api/v1/admin/medications/import", headers=patient,
                       json={"source": {"name": "x" * 3}, "medications": []}).status_code == 403


def test_reaction_investigator_is_non_diagnostic(client, patient):
    r = client.post("/api/v1/patients/me/reactions", headers=patient, json={
        "medication_name": "Alphaprofen", "what_happened": "itchy rash", "symptoms": ["rash", "itching"],
        "onset_after": "30 minutes", "confirmed_by_professional": False}).json()
    rep = r["report"]
    assert "hospitalized" in rep["missing_information"] and "not classified as an allergy" in rep["classification_note"]
    assert rep["verification_status"].startswith("Not confirmed")
    # a reaction is NOT automatically an allergy
    assert client.get("/api/v1/patients/me/allergies", headers=patient).json() == []


def test_export_and_delete_account(client, patient, db):
    client.post("/api/v1/patients/me/allergies", headers=patient, json={"active_ingredient": "x"})
    ex = client.get("/api/v1/patients/me/export", headers=patient).json()
    assert len(ex["allergies"]) == 1
    assert client.delete("/api/v1/patients/me", headers=patient).status_code == 200
    assert client.get("/api/v1/patients/me", headers=patient).status_code == 401
    from app.models import User, PatientAllergy, PatientProfile, AuditLog
    assert db.query(User).count() == 0 and db.query(PatientAllergy).count() == 0 and db.query(PatientProfile).count() == 0
    logs = db.query(AuditLog).all()
    assert any(l.action == "patient.account_deleted" for l in logs)
    assert not any("pat@example.com" in str(l.detail) + str(l.actor_label) for l in logs)  # no PII in audit


def test_audit_logs_visible_to_admin_only_and_no_health_payload(client, patient, admin):
    client.post("/api/v1/patients/me/allergies", headers=patient, json={"active_ingredient": "secretdrug"})
    r = client.get("/api/v1/admin/audit-logs", headers=admin).json()
    assert r["total"] > 0 and "secretdrug" not in str(r)


def test_admin_patient_list_is_pseudonymous(client, patient, admin):
    r = client.get("/api/v1/admin/patients", headers=admin).json()
    assert "pat@example.com" not in str(r) and "Test Patient" not in str(r)
