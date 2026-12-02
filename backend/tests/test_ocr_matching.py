"""Matching + OCR uncertainty (scenario 9). OCR runs the real Tesseract on generated images."""
import io
import cv2
import numpy as np
import pytest
from conftest import med_id
from app.ai.matching import match, Catalog
from app.safety.common import parse_strengths, normalize
from app.ai import ocr as ocr_mod

CAT = [Catalog("1", "Alphaprofen", ["Alphafen"], ["alphaprofen"], "200 mg", "tablet", "Testco", "6221000000011"),
       Catalog("2", "Alphaprofen", ["Alphafen"], ["alphaprofen"], "400 mg", "tablet", "Testco", "6221000000028"),
       Catalog("3", "Betazole", [], ["betazole"], "10 mg", "capsule", "Testco", None)]


def test_strength_parsing_arabic_and_units():
    assert parse_strengths("Paracetamol 500mg") == [(500.0, "mg")]
    assert parse_strengths("٥٠٠ مجم") == [(500.0, "mg")]
    assert parse_strengths("1 g") == [(1000.0, "mg")]
    assert normalize("أَلْفَا") == normalize("الفا")


def test_exact_match_with_strength():
    r = match("ALPHAPROFEN 400 mg tablets Testco", None, CAT)
    assert r["candidates"][0]["medication_id"] == "2" and r["outcome"] == "candidates" and r["requires_confirmation"]


def test_same_name_different_strength_is_ambiguous_without_strength():
    r = match("Alphaprofen tablets", None, CAT)
    assert r["outcome"] == "ambiguous"
    assert all("strength_not_read" in c["flags"] or "ambiguous_similar_candidates" in c["flags"] for c in r["candidates"])


def test_wrong_strength_is_not_accepted():
    r = match("Alphaprofen 300 mg", None, CAT)
    assert r["outcome"] != "candidates" and "strength_mismatch" in r["candidates"][0]["flags"]


def test_garbled_text_does_not_match():
    r = match("Alphaprofem Bxtazo1e", None, CAT)
    assert r["outcome"] == "low_confidence"
    assert match("random cereal box", None, CAT)["candidates"] == []


def test_barcode_match():
    r = match("", "6221000000011", CAT)
    assert r["candidates"][0]["medication_id"] == "1" and r["candidates"][0]["reasons"] == ["barcode"]


def _img(text, blur=False, size=(1400, 500)):
    img = np.full((size[1], size[0], 3), 255, np.uint8)
    cv2.putText(img, text, (40, 260), cv2.FONT_HERSHEY_SIMPLEX, 3.2, (0, 0, 0), 6, cv2.LINE_AA)
    if blur:
        img = cv2.GaussianBlur(img, (0, 0), 22)
    ok, buf = cv2.imencode(".png", img)
    return buf.tobytes()


def test_ocr_engine_reads_clear_text():
    r = ocr_mod.run_ocr(_img("ALPHAPROFEN 200 mg"))
    assert "alphaprofen" in r.text.lower() and r.confidence > 0.5


def test_ocr_confidence_drops_for_blurry_photo():
    clear = ocr_mod.run_ocr(_img("ALPHAPROFEN 200 mg"))
    blurry = ocr_mod.run_ocr(_img("ALPHAPROFEN 200 mg", blur=True))
    assert "image_blurry" in blurry.warnings and blurry.confidence < clear.confidence


def test_scan_endpoint_clear_image_requires_confirmation(client, patient, catalog):
    r = client.post("/api/v1/medications/scan", headers=patient, files={"image": ("a.png", _img("ALPHAPROFEN 200 mg"), "image/png")})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["requires_confirmation"] is True and j["candidates"] and j["candidates"][0]["strength"] == "200 mg"
    # confirmation is a separate, explicit patient step
    c = client.post("/api/v1/medications/scan/confirm", headers=patient, json={"scan_id": j["scan_id"], "medication_id": j["candidates"][0]["medication_id"]})
    assert c.status_code == 200 and c.json()["medication"]["name"] == "Alphaprofen"


def test_9_scan_blurry_image_never_identifies(client, patient, catalog):
    r = client.post("/api/v1/medications/scan", headers=patient, files={"image": ("a.png", _img("ALPHAPROFEN 200 mg", blur=True), "image/png")})
    j = r.json()
    assert j["outcome"] == "low_confidence" and "another clear photo" in j["message"]


def test_scan_rejects_non_images_and_oversize(client, patient, monkeypatch):
    r = client.post("/api/v1/medications/scan", headers=patient, files={"image": ("a.png", b"<html><script>alert(1)</script>", "image/png")})
    assert r.status_code == 415
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "upload_max_bytes", 100)
    r = client.post("/api/v1/medications/scan", headers=patient, files={"image": ("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 500, "image/png")})
    assert r.status_code == 413


def test_scan_corrupt_image_is_clean_error(client, patient):
    r = client.post("/api/v1/medications/scan", headers=patient, files={"image": ("a.png", b"\x89PNG\r\n\x1a\n" + b"junk", "image/png")})
    assert r.status_code == 422 and "internal" not in r.text.lower()


def test_scan_requires_auth(client):
    assert client.post("/api/v1/medications/scan", files={"image": ("a.png", b"x", "image/png")}).status_code == 401


def test_search_is_injection_safe(client, patient, catalog):
    for q in ["'; DROP TABLE medications;--", "%' OR '1'='1", "Alphaprofen\x00"]:
        r = client.get("/api/v1/medications/search", params={"q": q}, headers=patient)
        assert r.status_code in (200, 422)
    assert client.get("/api/v1/medications/search", params={"q": "Alphaprofen"}, headers=patient).json()["total"] >= 2


def test_search_pagination(client, patient, catalog):
    r = client.get("/api/v1/medications/search", params={"q": "alpha", "page_size": 1, "page": 2}, headers=patient).json()
    assert len(r["items"]) == 1 and r["page"] == 2 and r["total"] >= 3
