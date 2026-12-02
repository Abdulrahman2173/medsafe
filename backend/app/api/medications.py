from starlette.concurrency import run_in_threadpool
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Request, Form
from sqlalchemy import select, or_, func
from sqlalchemy.orm import Session
from app.ai import ocr as ocr_mod
from app.ai import vision as vision_mod
from app.ai.matching import match
from app.core.config import get_settings
from app.core.deps import current_user, current_patient, client_ip
from app.database.session import get_db
from app.models import Medication, MedicationBrand, MedicationScan, PatientProfile, User, MedicationIngredient, ActiveIngredient
from app.safety.common import normalize
from app.schemas.clinical import ManualMedicationIn, ScanConfirmIn
from app.services import clinical as svc
from app.services.audit import audit
from app.security_uploads import sniff_image

router = APIRouter(prefix="/medications", tags=["medications"])


@router.get("/search")
def search(q: str = Query(min_length=2, max_length=100), page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=50),
           _: User = Depends(current_user), db: Session = Depends(get_db)):
    qn = f"%{normalize(q)}%"
    base = (select(Medication).outerjoin(MedicationBrand).outerjoin(MedicationIngredient,
            MedicationIngredient.medication_id == Medication.id).outerjoin(ActiveIngredient,
            ActiveIngredient.id == MedicationIngredient.active_ingredient_id)
            .where(Medication.is_active.is_(True))
            .where(or_(func.lower(Medication.name).like(qn), func.lower(Medication.name_ar).like(f"%{q.lower()}%"),
                       func.lower(MedicationBrand.brand_name).like(qn), ActiveIngredient.name.like(qn),
                       Medication.barcode == q.strip())).distinct())
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.scalars(base.order_by(Medication.name).limit(page_size).offset((page - 1) * page_size)).all()
    return {"items": [svc.med_to_dict(m) for m in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{mid}")
def details(mid: uuid.UUID, _: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(Medication, mid)
    if not m or not m.is_active:
        raise HTTPException(404, "Medication not found")
    return svc.med_to_dict(m)


@router.post("/manual-entry")
def manual_entry(body: ManualMedicationIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Looks for catalog candidates for a typed name. Does not create catalog records."""
    text = " ".join([body.name, body.strength or "", " ".join(body.active_ingredients)])
    res = match(text, None, svc.catalog(db), get_settings().match_min_confidence)
    if not res["candidates"] or res["outcome"] == "low_confidence":
        res["message"] = ("No confident match in the verified catalog. You may add it to your list as an unverified "
                          "entry, but safety checks will report missing ingredient information.")
    return res


@router.post("/scan")
async def scan(request: Request, image: UploadFile = File(...), user: User = Depends(current_user),
               p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    s = get_settings()
    data = await image.read(s.upload_max_bytes + 1)
    if len(data) > s.upload_max_bytes:
        raise HTTPException(413, "Image too large")
    sniff_image(data)  # validates real file type from magic bytes, not the filename/content-type
    cat_ = svc.catalog(db)
    ocr_err = None
    o = None
    ai = {"used": False}
    vtext = ""
    # AI reader first (when enabled): its output is only text; the matcher decides identity, the patient confirms.
    if vision_mod.enabled():
        try:
            v = await run_in_threadpool(vision_mod.read_text, data)
            ai = {"used": True, "provider": v["provider"], "readable": v["readable"]}
            if v["readable"]:
                vtext = v["text"]
        except vision_mod.VisionUnavailable:
            ai = {"used": False, "failed": True}
    ai_ok = bool(vtext) and any(c["confidence"] >= 0.6 for c in match(vtext, None, cat_, s.match_min_confidence)["candidates"])
    if not ai_ok:  # Tesseract is the fallback (and the only reader when AI is off, down, or unsure)
        try:
            def _stop(text):
                r_ = match((vtext + " " + text).strip(), None, cat_, s.match_min_confidence)
                return r_["outcome"] == "candidates" and r_["candidates"][0]["confidence"] >= 0.6
            o = await run_in_threadpool(ocr_mod.run_ocr, data, _stop)
        except (ocr_mod.OcrUnavailable, ocr_mod.UnreadableImage) as e:
            ocr_err = e
    if vtext:
        base = o.text if o else ""
        o = ocr_mod.OcrResult(text=(base + "\n" + vtext).strip(), confidence=max(o.confidence if o else 0.0, 0.6),
                              word_count=len(vtext.split()), languages=(o.languages if o else []) + ["ai"],
                              barcode=o.barcode if o else None,
                              warnings=(o.warnings if o else []) + ["text read by AI reader: may be wrong"])
        ocr_err = None
    if o is None:
        if isinstance(ocr_err, ocr_mod.UnreadableImage):
            raise HTTPException(422, "The image could not be read in time. Try a closer, clearer photo or search by name.")
        db.add(MedicationScan(patient_id=p.id, outcome="ocr_unavailable"))
        db.commit()
        raise HTTPException(503, "OCR is not available on this server. Use manual search.")
    res = match(o.text, o.barcode, svc.catalog(db), s.match_min_confidence) if o.text or o.barcode else \
        {"outcome": "low_confidence", "candidates": [], "detected": {}, "requires_confirmation": True}
    res["candidates"] = [c for c in res["candidates"] if c["confidence"] >= 0.3]  # drop near-zero guesses: never show noise as a suggestion
    if not res["candidates"]:
        res["outcome"] = "low_confidence"
    outcome = res["outcome"]
    if o.confidence < s.ocr_min_confidence and not o.barcode:
        outcome = "low_confidence"  # never identify from an unclear photograph
    res["outcome"] = outcome
    rec = MedicationScan(patient_id=p.id, ocr_text=o.text[:5000], ocr_confidence=o.confidence, detected=res["detected"],
                         candidates=res["candidates"], outcome=outcome)
    db.add(rec)
    audit(db, "medication.scan", user.id, "medication_scan", None, client_ip(request))
    db.commit()
    res.update({"scan_id": str(rec.id), "ocr": {"text": o.text, "confidence": o.confidence, "languages": o.languages,
                                                   "warnings": o.warnings, "barcode": o.barcode},
                "ai": ai, "identification_confidence": res["candidates"][0]["confidence"] if res["candidates"] else 0.0})
    if outcome == "low_confidence":
        res["message"] = "We could not identify this medication reliably. Please take another clear photo or search manually."
    else:
        res["message"] = "Please confirm which medication this is before any safety check."
    return res


@router.post("/scan/confirm")
def confirm_scan(body: ScanConfirmIn, user: User = Depends(current_user), p: PatientProfile = Depends(current_patient),
                 db: Session = Depends(get_db)):
    rec = db.get(MedicationScan, body.scan_id)
    if not rec or rec.patient_id != p.id:
        raise HTTPException(404, "Scan not found")
    m = db.get(Medication, body.medication_id)
    if not m:
        raise HTTPException(404, "Medication not found")
    from app.core.security import now
    rec.confirmed_medication_id, rec.confirmed_at = m.id, now()
    audit(db, "medication.scan_confirmed", user.id, "medication_scan", rec.id, None)
    db.commit()
    return {"success": True, "medication": svc.med_to_dict(m)}
