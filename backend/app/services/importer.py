"""Import verified drug data. Nothing is invented: the caller supplies the records and their provenance."""
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import (DataSource, Medication, MedicationBrand, MedicationIngredient, DrugInteraction,
                        InteractionIngredient)
from app.safety.common import normalize
from app.services.clinical import get_or_create_active, get_or_create_inactive


def get_source(db: Session, meta: dict, kind: str) -> DataSource:
    src = db.scalar(select(DataSource).where(DataSource.name == meta["name"], DataSource.kind == kind,
                                             DataSource.version == meta.get("version")))
    if not src:
        src = DataSource(name=meta["name"], kind=kind, url=meta.get("url"), license=meta.get("license"),
                         version=meta.get("version"),
                         last_updated=date.fromisoformat(meta["last_updated"]) if meta.get("last_updated") else None,
                         is_synthetic_test_data=bool(meta.get("is_synthetic_test_data", False)))
        db.add(src)
        db.flush()
    return src


def import_medications(db: Session, source_meta: dict, rows: list[dict]) -> dict:
    src = get_source(db, source_meta, "catalog")
    created = updated = 0
    for r in rows:
        name = (r.get("name") or "").strip()
        if not name:
            continue
        existing = db.scalar(select(Medication).where(Medication.name == name, Medication.strength == r.get("strength"),
                                                      Medication.dosage_form == r.get("dosage_form"),
                                                      Medication.manufacturer == r.get("manufacturer")))
        m = existing or Medication(name=name, strength=r.get("strength"), dosage_form=r.get("dosage_form"),
                                   manufacturer=r.get("manufacturer"))
        m.name_ar, m.barcode, m.source_id = r.get("name_ar"), r.get("barcode"), src.id
        m.registration_number = r.get("registration_number")
        m.last_verified = date.fromisoformat(r["last_verified"]) if r.get("last_verified") else src.last_updated
        inactive = r.get("inactive_ingredients")
        m.inactive_ingredients_known = inactive is not None  # None/missing = unavailable, never "none"
        if not existing:
            db.add(m)
            db.flush()
            created += 1
        else:
            m.ingredients.clear()
            m.brands.clear()
            db.flush()
            updated += 1
        for b in r.get("brands") or []:
            m.brands.append(MedicationBrand(brand_name=b))
        for a in r.get("active_ingredients") or []:
            ai = get_or_create_active(db, a if isinstance(a, str) else a["name"])
            if not isinstance(a, str) and a.get("class_name"):
                ai.class_name = a["class_name"]
            m.ingredients.append(MedicationIngredient(active_ingredient_id=ai.id))
        for i in inactive or []:
            m.ingredients.append(MedicationIngredient(inactive_ingredient_id=get_or_create_inactive(db, i).id))
    db.commit()
    return {"source_id": str(src.id), "created": created, "updated": updated}


def import_interactions(db: Session, source_meta: dict, rows: list[dict]) -> dict:
    src = get_source(db, source_meta, "interaction")
    n = 0
    for r in rows:
        terms = r.get("ingredients") or []
        if len(terms) < 2 or not r.get("description") or not r.get("severity"):
            continue  # incomplete records are rejected, not guessed
        di = DrugInteraction(category=r.get("category", "drug_drug"), description=r["description"], severity=r["severity"],
                             consequences=r.get("consequences"), recommended_action=r.get("recommended_action"),
                             source_id=src.id, source_reference=r.get("source_reference"),
                             last_updated=date.fromisoformat(r["last_updated"]) if r.get("last_updated") else src.last_updated)
        db.add(di)
        db.flush()
        for t in terms:
            if r.get("category", "drug_drug") in ("drug_drug", "contraindication"):
                di.ingredients.append(InteractionIngredient(active_ingredient_id=get_or_create_active(db, t).id))
            else:
                di.ingredients.append(InteractionIngredient(other_term=normalize(t)))
        n += 1
    db.commit()
    return {"source_id": str(src.id), "imported": n, "rejected": len(rows) - n}
