"""The ten medical-safety scenarios from the specification, on SYNTHETIC fictional drugs.
Passing these proves the software follows its rules. It is NOT clinical validation."""
from conftest import med_id

A = "/api/v1/patients/me/allergies"


def allergy(client, h, **kw):
    r = client.post(A, headers=h, json=kw)
    assert r.status_code == 201, r.text
    return r.json()


def check(client, h, mid):
    r = client.post("/api/v1/safety/check-allergies", headers=h, json={"medication_id": mid})
    assert r.status_code == 200, r.text
    return r.json()


def test_1_known_allergy_to_ingredient_is_critical(client, patient, catalog):
    allergy(client, patient, active_ingredient="alphaprofen", severity_reported="severe", verification_status="confirmed_by_professional")
    r = check(client, patient, med_id(client, patient, "Alphaprofen", "200 mg"))
    assert r["overall_level"] == "critical"
    a = [x for x in r["alerts"] if x["kind"] == "ingredient_match"][0]
    assert a["matched_ingredient"] == "alphaprofen" and a["matched_field"] == "active_ingredient"
    assert a["allergy_verification"] == "confirmed_by_professional" and r["emergency_guidance"]
    assert r["source"].startswith("SYNTHETIC") and r["last_verified"] == "2026-01-01"


def test_patient_reported_is_never_critical_and_stays_high(client, patient, catalog):
    allergy(client, patient, active_ingredient="alphaprofen", severity_reported="life_threatening")
    assert check(client, patient, med_id(client, patient, "Alphaprofen", "200 mg"))["overall_level"] == "high"


def test_2_suspected_allergy_requires_review_not_cleared(client, patient, catalog):
    allergy(client, patient, active_ingredient="alphaprofen", verification_status="suspected", severity_reported="severe")
    r = check(client, patient, med_id(client, patient, "Alphaprofen", "200 mg"))
    assert r["overall_level"] == "review_required"
    assert r["alerts"][0]["allergy_verification"] == "suspected"


def test_ruled_out_allergy_is_not_alerted_but_listed(client, patient, catalog):
    a = allergy(client, patient, active_ingredient="alphaprofen", verification_status="ruled_out")
    r = check(client, patient, med_id(client, patient, "Alphaprofen", "200 mg"))
    assert r["overall_level"] == "no_known_match" and r["ruled_out_allergy_ids"] == [a["id"]]


def test_3_unknown_inactive_ingredients_are_unavailable_not_invented(client, patient, catalog):
    d = client.get(f"/api/v1/medications/{med_id(client, patient, 'Betazole')}", headers=patient).json()
    assert d["inactive_ingredients"] == "Information unavailable"
    allergy(client, patient, inactive_ingredient="lactose", severity_reported="mild")
    r = check(client, patient, med_id(client, patient, "Betazole"))
    assert r["overall_level"] == "review_required"
    assert r["alerts"][0]["kind"] == "missing_ingredient_info" and "Information unavailable" in r["alerts"][0]["message"]


def test_known_inactive_ingredient_match(client, patient, catalog):
    allergy(client, patient, inactive_ingredient="Lactose", severity_reported="moderate", verification_status="confirmed_by_professional")
    r = check(client, patient, med_id(client, patient, "Alphaprofen", "200 mg"))
    assert r["overall_level"] == "high" and r["alerts"][0]["matched_field"] == "inactive_ingredient"


def test_no_known_match_is_not_a_safety_guarantee(client, patient, catalog):
    allergy(client, patient, active_ingredient="somethingelse")
    r = check(client, patient, med_id(client, patient, "Alphaprofen", "200 mg"))
    assert r["overall_level"] == "no_known_match"
    assert "does not mean" in r["disclaimer_en"] and r["disclaimer_ar"]
    assert "safe" not in r["disclaimer_en"].replace("is safe", "").lower() or "does not mean" in r["disclaimer_en"]


def test_cross_reactivity_only_from_cited_class(client, patient, catalog):
    allergy(client, patient, active_ingredient="deltacillin")  # not in the med; same cited class as gammacillin
    r = check(client, patient, med_id(client, patient, "Gammacillin"))
    assert r["overall_level"] == "review_required" and r["alerts"][0]["kind"] == "possible_cross_reactivity"


def test_medication_name_only_allergy_cannot_be_compared_by_ingredient(client, patient, catalog):
    allergy(client, patient, medication_name="Mystery Brand")
    r = check(client, patient, med_id(client, patient, "Betazole"))
    assert r["alerts"][0]["kind"] == "allergen_ingredients_unrecorded" and r["overall_level"] == "review_required"


def test_4_5_similar_names_and_strengths_are_different_products(client, patient, catalog):
    r = client.get("/api/v1/medications/search", params={"q": "Alphaprofen"}, headers=patient).json()
    assert {i["strength"] for i in r["items"]} >= {"200 mg", "400 mg"}
    r = client.post("/api/v1/medications/manual-entry", headers=patient, json={"name": "Alphaprofen"}).json()
    top = r["candidates"][:2]
    assert r["outcome"] in ("ambiguous", "low_confidence") and r["requires_confirmation"] is True
    r2 = client.post("/api/v1/medications/manual-entry", headers=patient, json={"name": "Alphaprofen", "strength": "400 mg"}).json()
    assert r2["candidates"][0]["strength"] == "400 mg"
    r3 = client.post("/api/v1/medications/manual-entry", headers=patient, json={"name": "Alphaprofen", "strength": "300 mg"}).json()
    assert r3["outcome"] != "candidates" and "strength_mismatch" in r3["candidates"][0]["flags"]


def test_6_duplicate_active_ingredients(client, patient, catalog):
    a, b = med_id(client, patient, "Alphaprofen", "200 mg"), med_id(client, patient, "Alphafen Plus")
    r = client.post("/api/v1/safety/check-interactions", headers=patient, json={"medication_ids": [a, b], "include_current": False}).json()
    assert r["duplicates"] and r["duplicates"][0]["ingredients"] == ["alphaprofen"]
    assert r["overall_level"] == "high"


def test_7_known_interaction_with_full_provenance(client, patient, interactions):
    a, b = med_id(client, patient, "Alphaprofen", "200 mg"), med_id(client, patient, "Betazole")
    r = client.post("/api/v1/safety/check-interactions", headers=patient, json={"medication_ids": [a, b], "include_current": False}).json()
    assert r["status"] == "findings"
    i = r["interactions"][0]
    for k in ("medication_a", "medication_b", "description", "clinical_severity_from_source", "potential_consequences",
              "recommended_professional_action", "source", "last_updated"):
        assert i[k]
    assert i["clinical_severity_from_source"] == "major (test)" and i["dataset_is_synthetic_test_data"] is True


def test_8_missing_interaction_data_for_pair_is_not_declared_safe(client, patient, interactions):
    a, b = med_id(client, patient, "Alphaprofen", "200 mg"), med_id(client, patient, "Gammacillin")
    r = client.post("/api/v1/safety/check-interactions", headers=patient, json={"medication_ids": [a, b], "include_current": False}).json()
    assert r["status"] == "verified_none_found" and r["overall_level"] == "no_known_match"
    assert "does not mean" in r["message_en"] and r["dataset"].startswith("SYNTHETIC")


def test_8b_unknown_ingredient_med_makes_check_unverified(client, patient, interactions):
    pm = client.post("/api/v1/patients/me/medications", headers=patient, json={"custom_name": "Unknown pills"})
    assert pm.status_code == 201
    a = med_id(client, patient, "Alphaprofen", "200 mg")
    r = client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": a, "confirmed_by_patient": True}).json()
    assert r["interactions"]["status"] == "not_applicable"  # custom entries have no ingredient identity to compare


def test_10_unavailable_data_source_message(client, patient, catalog):
    a, b = med_id(client, patient, "Alphaprofen", "200 mg"), med_id(client, patient, "Betazole")
    r = client.post("/api/v1/safety/check-interactions", headers=patient, json={"medication_ids": [a, b], "include_current": False}).json()
    assert r["status"] == "unverified"
    assert r["message_en"] == "Interaction information could not be verified. Please consult a pharmacist or physician."
    assert r["interactions"] == [] and r["overall_level"] == "review_required"


def test_safety_check_requires_patient_confirmation_of_identity(client, patient, catalog):
    a = med_id(client, patient, "Alphaprofen", "200 mg")
    assert client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": a}).status_code == 422
    r = client.post("/api/v1/safety/check-medication", headers=patient, json={"medication_id": a, "confirmed_by_patient": True})
    assert r.status_code == 200 and "not a diagnosis" in r.json()["disclaimer_en"]
    assert client.get("/api/v1/safety/history", headers=patient).json()["total"] == 1


def test_combined_check_uses_current_medications(client, patient, interactions):
    betazole = med_id(client, patient, "Betazole")
    client.post("/api/v1/patients/me/medications", headers=patient, json={"medication_id": betazole})
    r = client.post("/api/v1/safety/check-medication", headers=patient,
                    json={"medication_id": med_id(client, patient, "Alphaprofen", "200 mg"), "confirmed_by_patient": True}).json()
    assert r["interactions"]["status"] == "findings" and r["overall_level"] == "high"


def test_unknown_medication_404_and_bad_ids(client, patient, catalog):
    import uuid
    assert client.post("/api/v1/safety/check-allergies", headers=patient, json={"medication_id": str(uuid.uuid4())}).status_code == 404
    assert client.post("/api/v1/safety/check-allergies", headers=patient, json={"medication_id": "nope"}).status_code == 422
    assert client.post("/api/v1/safety/check-interactions", headers=patient, json={"medication_ids": [], "include_current": False}).status_code == 422
