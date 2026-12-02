"""DB <-> pure-engine adapters."""
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models import Medication, ActiveIngredient, InactiveIngredient, PatientAllergy, DrugInteraction, DataSource
from app.safety.common import normalize
from app.safety.allergy import MedView, AllergyView
from app.safety.interactions import InteractionRecord, MedIngredients
from app.ai.matching import Catalog


def med_to_dict(m: Medication) -> dict:
    act = [i.active.name for i in m.ingredients if i.active]
    ina = [i.inactive.name for i in m.ingredients if i.inactive]
    return {
        "id": str(m.id), "name": m.name, "name_ar": m.name_ar, "strength": m.strength, "dosage_form": m.dosage_form,
        "manufacturer": m.manufacturer, "barcode": m.barcode, "brands": [b.brand_name for b in m.brands],
        "active_ingredients": act or None,
        "inactive_ingredients": ina if m.inactive_ingredients_known else "Information unavailable",
        "source": m.source.name if m.source else None,
        "source_is_synthetic_test_data": bool(m.source and m.source.is_synthetic_test_data),
        "last_verified": m.last_verified.isoformat() if m.last_verified else None,
    }


def med_view(m: Medication) -> MedView:
    classes = {normalize(i.active.name): i.active.class_name for i in m.ingredients if i.active and i.active.class_name}
    return MedView(name=m.name, active=[i.active.name for i in m.ingredients if i.active],
                   inactive=[i.inactive.name for i in m.ingredients if i.inactive],
                   inactive_known=m.inactive_ingredients_known, active_classes=classes,
                   source=m.source.name if m.source else None,
                   last_verified=m.last_verified.isoformat() if m.last_verified else None)


def allergy_views(db: Session, patient_id) -> list[AllergyView]:
    rows = db.scalars(select(PatientAllergy).where(PatientAllergy.patient_id == patient_id)).all()
    return [AllergyView(str(a.id), a.medication_name, a.active_ingredient, a.inactive_ingredient,
                        a.severity_reported, a.verification_status, a.reaction_type) for a in rows]


def attach_allergen_classes(db: Session, mv: MedView, allergies: list[AllergyView]):
    """Class info is only used when a cited source supplied it on the ingredient row."""
    names = {normalize(a.active_ingredient) for a in allergies if a.active_ingredient}
    if not names:
        return
    for ing in db.scalars(select(ActiveIngredient).where(ActiveIngredient.class_name.is_not(None))):
        if normalize(ing.name) in names:
            mv.active_classes[normalize(ing.name)] = ing.class_name


_CAT_CACHE: dict = {"key": None, "val": None}


def catalog(db: Session) -> list[Catalog]:
    """Catalog entries for matching. Cached until the medications table changes (row count / newest update)."""
    from sqlalchemy import func
    key = tuple(db.execute(select(func.count(Medication.id), func.max(Medication.updated_at))).one()) + (id(db.get_bind()),)
    if _CAT_CACHE["key"] == key and _CAT_CACHE["val"] is not None:
        return _CAT_CACHE["val"]
    out = _build_catalog(db)
    _CAT_CACHE.update(key=key, val=out)
    return out


def _build_catalog(db: Session) -> list[Catalog]:
    out = []
    for m in db.scalars(select(Medication).where(Medication.is_active.is_(True))):
        out.append(Catalog(str(m.id), m.name, [b.brand_name for b in m.brands],
                           [i.active.name for i in m.ingredients if i.active], m.strength, m.dosage_form,
                           m.manufacturer, m.barcode, m.name_ar))
    return out


def interaction_records(db: Session) -> tuple[list[InteractionRecord], bool, str | None]:
    """Returns (records, dataset_available, dataset_name). Available = at least one non-empty interaction source."""
    rows = db.scalars(select(DrugInteraction)).all()
    srcs = db.scalars(select(DataSource).where(DataSource.kind == "interaction")).all()
    recs = []
    for r in rows:
        terms = frozenset(normalize(i.ingredient.name) if i.ingredient else normalize(i.other_term) for i in r.ingredients)
        recs.append(InteractionRecord(str(r.id), r.category, terms, r.description, r.severity, r.consequences,
                                      r.recommended_action, r.source.name, r.source_reference,
                                      r.last_updated.isoformat() if r.last_updated else None,
                                      r.source.is_synthetic_test_data))
    available = bool(srcs) and bool(rows)
    name = ", ".join(sorted({s.name for s in srcs})) if srcs else None
    return recs, available, name


def meds_ingredients(meds: list[Medication]) -> list[MedIngredients]:
    return [MedIngredients(str(m.id), m.name, [i.active.name for i in m.ingredients if i.active]) for m in meds]


def get_or_create_active(db: Session, name: str) -> ActiveIngredient:
    n = normalize(name)
    a = db.scalar(select(ActiveIngredient).where(ActiveIngredient.name == n))
    if not a:
        from sqlalchemy.exc import IntegrityError
        try:
            with db.begin_nested():
                a = ActiveIngredient(name=n)
                db.add(a)
                db.flush()
        except IntegrityError:
            a = db.scalar(select(ActiveIngredient).where(ActiveIngredient.name == n))
    return a


def get_or_create_inactive(db: Session, name: str) -> InactiveIngredient:
    n = normalize(name)
    a = db.scalar(select(InactiveIngredient).where(InactiveIngredient.name == n))
    if not a:
        a = InactiveIngredient(name=n)
        db.add(a)
        db.flush()
    return a
