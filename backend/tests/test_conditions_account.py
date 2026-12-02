from datetime import date
from app.models import ConditionIngredientRule
from conftest import med_id, PW, H, login

CAT_PARA = {"name": "Paraxx", "strength": "500 mg", "dosage_form": "tablet", "manufacturer": "Testco",
            "active_ingredients": ["paracetamol"], "inactive_ingredients": []}


def _import_para(client, admin):
    from conftest import SYNTH
    r = client.post("/api/v1/admin/medications/import", json={"source": SYNTH, "medications": [CAT_PARA]}, headers=admin)
    assert r.status_code == 200, r.text


def _rule(db):
    db.add(ConditionIngredientRule(condition_key="kidney", condition_en="Kidney condition", condition_ar="مرض الكلى",
                                   ingredient="paracetamol", statement_en="Cited test statement.", source_name="test source",
                                   source_url="https://example.com/x", retrieved_on=date(2026, 11, 28)))
    db.commit()


def test_condition_rule_flags_review_not_safe(client, patient, admin, db):
    _import_para(client, admin)
    _rule(db)
    r = client.put("/api/v1/patients/me", headers=patient, json={"conditions": [{"name": "Kidney condition", "key": "kidney"}]})
    assert r.status_code == 200 and r.json()["conditions"][0]["key"] == "kidney"
    mid = med_id(client, patient, "Paraxx")
    res = client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": mid, "confirmed_by_patient": True}).json()
    c = res["conditions"]
    assert c["overall_level"] == "review_required" and c["alerts"][0]["source_url"] == "https://example.com/x"
    assert c["alerts"][0]["verification_status"] == "sourced_not_clinically_reviewed"
    assert res["overall_level"] in ("review_required", "high", "critical")


def test_no_conditions_recorded_is_a_gap_not_safe(client, patient, admin):
    _import_para(client, admin)
    mid = med_id(client, patient, "Paraxx")
    res = client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": mid, "confirmed_by_patient": True}).json()
    assert res["conditions"]["alerts"] == [] and res["conditions"]["gaps"]


def test_free_text_condition_is_reported_as_unmapped(client, patient, admin, db):
    _import_para(client, admin)
    _rule(db)
    client.put("/api/v1/patients/me", headers=patient, json={"conditions": [{"name": "something else"}]})
    mid = med_id(client, patient, "Paraxx")
    res = client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": mid, "confirmed_by_patient": True}).json()
    assert res["conditions"]["unmapped_conditions"] == ["something else"] and res["conditions"]["alerts"] == []


def test_completeness_requires_condition_or_medicine(client, patient):
    assert client.get("/api/v1/patients/me/completeness", headers=patient).json()["complete"] is False
    client.post("/api/v1/patients/me/medications", headers=patient, json={"custom_name": "Something", "status": "current"})
    assert client.get("/api/v1/patients/me/completeness", headers=patient).json()["complete"] is True


def test_no_chronic_condition_option_registers_and_is_never_safe(client, patient, admin, db):
    _import_para(client, admin)
    _rule(db)
    r = client.put("/api/v1/patients/me", headers=patient, json={"conditions": [{"name": "No chronic condition", "key": "none", "verification_status": "patient_reported"}]})
    assert r.status_code == 200
    prof = client.get("/api/v1/patients/me", headers=patient).json()
    assert [c["key"] for c in prof["conditions"]] == ["none"]
    mid = med_id(client, patient, "Paraxx")
    res = client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": mid, "confirmed_by_patient": True}).json()
    cc = res["conditions"]
    assert cc["declared_no_chronic_condition"] is True and cc["alerts"] == [] and cc["conditions_checked"] == []
    assert any("never a statement" in g["en"] for g in cc["gaps"])
    assert res["overall_level"] != "safe"


def test_register_without_any_condition_or_medicine_is_allowed(client):
    r = client.post("/api/v1/auth/register", json={"full_name": "Plain User", "email": "plain@example.com", "password": "Sup3rSecret!x1",
                                                   "date_of_birth": "1990-01-01", "health_data_consent": True, "preferred_language": "ar"})
    assert r.status_code in (200, 201)


def test_account_me_update_and_password_change(client, patient):
    me = client.get("/api/v1/auth/me", headers=patient).json()
    assert me["roles"] == ["patient"]
    assert client.put("/api/v1/auth/me", headers=patient, json={"full_name": "New Name"}).json()["full_name"] == "New Name"
    assert client.post("/api/v1/auth/change-password", headers=patient, json={"current_password": "wrong", "new_password": "Another1Passw0rd!"}).status_code == 401
    assert client.post("/api/v1/auth/change-password", headers=patient, json={"current_password": PW, "new_password": "weak"}).status_code == 422
    assert client.post("/api/v1/auth/change-password", headers=patient, json={"current_password": PW, "new_password": "Another1Passw0rd!"}).status_code == 200
    login(client, pw="Another1Passw0rd!")
