import uuid
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File
from starlette.concurrency import run_in_threadpool
from app.ai import vision as vision_mod
from app.security_uploads import sniff_image
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core import security
from app.core.config import get_settings
from app.core.deps import current_user, current_patient, client_ip
from app.database.session import get_db
from app.models import User, PatientProfile, MedicalReport, ConsentRecord, Medication
from app.schemas.clinical import ReportIn, ShareIn
from app.services import clinical as svc
from app.services.audit import audit, access
from app.services.pdf_report import build_pdf
from app.api import patients as pat
from app.api import safety as saf

router = APIRouter(prefix="/reports", tags=["reports"])
public = APIRouter(prefix="/reports", tags=["reports"])


def collect(db: Session, user: User, p: PatientProfile, sections: list[str], medication_id=None) -> dict:
    prof = pat.profile_dict(user, p)
    pms = pat._pms(db, p)
    current = [x for x in pms if x.status == "current"]
    meds = []
    for x in current:
        if x.medication:
            d = svc.med_to_dict(x.medication)
            meds.append({"name": d["name"], "strength": d["strength"], "active_ingredients": d["active_ingredients"], "verified": True})
        else:
            meds.append({"name": x.custom_name, "strength": None, "active_ingredients": None, "verified": False})
    data = {"patient": prof, "medications": meds, "allergies": [pat._allergy(a) for a in pat._allergies(db, p)],
            "reactions": [dict(pat._reaction(r), report=pat.reaction_report(r)) for r in pat._reactions(db, p)],
            "scanned": None, "interactions": None, "sources": []}
    srcs = set()
    if medication_id and "scanned" in sections:
        m = db.get(Medication, medication_id)
        if not m:
            raise HTTPException(404, "Medication not found")
        data["scanned"] = svc.med_to_dict(m)
        if m.source:
            srcs.add(f"{m.source.name}" + (" (synthetic test data)" if m.source.is_synthetic_test_data else ""))
    if "interactions" in sections:
        ms = [x.medication for x in current if x.medication]
        if len(ms) >= 2:
            data["interactions"] = saf.run_interactions(db, p, ms)
            recs, avail, name = svc.interaction_records(db)
            if name:
                srcs.add(name)
    for x in current:
        if x.medication and x.medication.source:
            srcs.add(x.medication.source.name)
    data["sources"] = sorted(srcs)
    return data


@router.get("/extract/status")
def extract_status(_: User = Depends(current_user)):
    return {"enabled": vision_mod.report_enabled()}


@router.post("/extract")
async def extract(request: Request, file: UploadFile = File(...), user: User = Depends(current_user),
                  p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    """Reads a medical report with the AI reader and returns SUGGESTED items only. Nothing is saved and the file is not kept."""
    if not vision_mod.report_enabled():
        raise HTTPException(503, "Report reading is not enabled.")
    s = get_settings()
    data = await file.read(s.upload_max_bytes + 1)
    if len(data) > s.upload_max_bytes:
        raise HTTPException(413, "File too large")
    if data.startswith(b"%PDF"):
        mime = "application/pdf"
    else:
        sniff_image(data)
        mime = "image/jpeg"
    try:
        res = await run_in_threadpool(vision_mod.extract_report, data, mime)
    except vision_mod.VisionUnavailable:
        raise HTTPException(503, "The report reader is not available right now. Add your details by hand.")
    audit(db, "report.extract", user.id, "patient", p.id, client_ip(request))  # no content logged
    db.commit()
    res["message"] = "These are suggestions read from the file. Review and confirm each item before it is saved."
    return res


@router.post("/generate", status_code=201)
def generate(body: ReportIn, request: Request, user: User = Depends(current_user), p: PatientProfile = Depends(current_patient),
             db: Session = Depends(get_db)):
    data = collect(db, user, p, body.sections, body.medication_id)
    pdf = build_pdf(data, body.language, body.sections)
    rep = MedicalReport(patient_id=p.id, language=body.language, sections=body.sections, medication_id=body.medication_id,
                        pdf_bytes=pdf)
    db.add(rep)
    audit(db, "report.generate", user.id, "medical_report", None, client_ip(request))
    db.commit()
    return _meta(rep)


def _meta(r: MedicalReport) -> dict:
    return {"id": str(r.id), "language": r.language, "sections": r.sections, "created_at": r.created_at,
            "size_bytes": len(r.pdf_bytes), "shared": bool(r.share_token_hash and r.share_expires_at and r.share_expires_at > security.now()),
            "share_expires_at": r.share_expires_at, "share_recipient": r.share_recipient}


def _own(db, p, rid) -> MedicalReport:
    r = db.get(MedicalReport, rid)
    if not r or r.patient_id != p.id:
        raise HTTPException(404, "Not found")
    return r


@router.get("")
def list_reports(p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    rows = db.scalars(select(MedicalReport).where(MedicalReport.patient_id == p.id).order_by(MedicalReport.created_at.desc())).all()
    return [_meta(r) for r in rows]


@router.get("/shared/{token}")
def shared_download(token: str, request: Request, db: Session = Depends(get_db)):
    r = db.scalar(select(MedicalReport).where(MedicalReport.share_token_hash == security.sha256(token)))
    if not r or not r.share_expires_at or r.share_expires_at < security.now():
        raise HTTPException(404, "Link expired or invalid")
    access(db, None, r.patient_id, "medical_report.shared_download", "authorized share", r.shared_consent_id)
    audit(db, "report.shared_download", None, "medical_report", r.id, client_ip(request), actor_label="share-link")
    db.commit()
    return Response(r.pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="medsafe-report.pdf"', "Cache-Control": "no-store"})


@router.get("/{rid}")
def get_report(rid: uuid.UUID, p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    return _meta(_own(db, p, rid))


@router.get("/{rid}/download")
def download(rid: uuid.UUID, p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    r = _own(db, p, rid)
    return Response(r.pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="medsafe-report-{r.id}.pdf"', "Cache-Control": "no-store"})


@router.post("/{rid}/share")
def share(rid: uuid.UUID, body: ShareIn, request: Request, user: User = Depends(current_user),
          p: PatientProfile = Depends(current_patient), db: Session = Depends(get_db)):
    if not body.patient_authorization:
        raise HTTPException(422, "Explicit patient authorization is required to share a report")
    r = _own(db, p, rid)
    sections = body.sections if body.sections is not None else r.sections
    if not set(sections) <= set(r.sections) or not sections:
        raise HTTPException(422, "Shared sections must be a non-empty subset of the report's sections")
    # Rebuild a PDF containing only the authorised sections, so unrelated records are never exposed.
    data = collect(db, user, p, sections, r.medication_id)
    pdf = build_pdf(data, r.language, sections)
    consent = ConsentRecord(user_id=user.id, kind="report_sharing", granted=True,
                            scope={"report_id": str(r.id), "recipient": body.recipient, "sections": sections})
    db.add(consent)
    db.flush()
    raw = security.new_opaque_token()
    r.pdf_bytes, r.sections = pdf, sections  # shared copy is the minimal one
    r.share_token_hash = security.sha256(raw)
    r.share_expires_at = security.now() + timedelta(hours=body.hours or get_settings().report_share_hours)
    r.share_recipient = body.recipient
    r.shared_consent_id = consent.id
    audit(db, "report.share", user.id, "medical_report", r.id, client_ip(request))
    db.commit()
    return {"share_url": f"{get_settings().public_base_url}/api/v1/reports/shared/{raw}", "expires_at": r.share_expires_at,
            "sections": sections, "recipient": body.recipient,
            "note": "Anyone with this link can download the report until it expires. Share it only with the named recipient."}
