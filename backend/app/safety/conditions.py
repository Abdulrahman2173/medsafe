"""Condition vs ingredient caution check.

Uses only rows from condition_ingredient_rules (each cited to a source page). A match means
'the cited source says this ingredient may not be suitable with this condition: ask a pharmacist'.
It never says a medicine is safe, and no match never means safe.
"""
from sqlalchemy import select
from app.models import ConditionIngredientRule, PatientProfile
from .common import normalize

COND_AR_NOTE = "المصدر يذكر أن هذه المادة قد لا تناسب من لديه هذه الحالة. اسأل الصيدلي أو الطبيب."


def patient_condition_keys(p: PatientProfile) -> tuple[set[str], list[str]]:
    keys, unmapped = set(), []
    for pc in p.conditions:
        c = pc.condition
        if c and c.code_system == "medsafe" and c.code == "none":
            continue  # patient declared "no chronic condition"
        if c and c.code_system == "medsafe" and c.code:
            keys.add(c.code)
        elif c:
            unmapped.append(c.name)
    return keys, unmapped


def _tokens(name: str) -> set[str]:
    n = normalize(name)
    return {t for t in n.replace("+", " ").replace("/", " ").replace(",", " ").split() if t}


def check_conditions(db, p: PatientProfile, active_names: list[str] | None) -> dict:
    keys, unmapped = patient_condition_keys(p)
    out = {"alerts": [], "overall_level": "no_known_match", "conditions_checked": sorted(keys), "unmapped_conditions": unmapped,
           "gaps": []}
    declared_none = any(pc.condition and pc.condition.code_system == "medsafe" and pc.condition.code == "none" for pc in p.conditions)
    out["declared_no_chronic_condition"] = declared_none
    if not keys and not unmapped:
        if declared_none:
            out["gaps"].append({"en": "You told us you have no chronic condition, so only your allergies and the data in the database were checked. This is never a statement that the medicine is safe.",
                                "ar": "إنت سجلت إنك ما عندكش مرض مزمن، فالفحص غطى الحساسية والبيانات الموجودة في قاعدة البيانات بس. ده مش معناه إن الدواء آمن."})
        else:
            out["gaps"].append({"en": "No health conditions are recorded, so condition cautions could not be checked.",
                                "ar": "لا توجد حالات صحية مسجلة، فلم يتم فحص تنبيهات الحالات."})
    if unmapped:
        out["gaps"].append({"en": "Some recorded conditions are free text and could not be compared: " + ", ".join(unmapped),
                            "ar": "بعض الحالات المسجلة نص حر ولم تتم مقارنتها: " + "، ".join(unmapped)})
    if not active_names:
        out["gaps"].append({"en": "Active ingredient information unavailable for this medicine, so condition cautions could not be checked.",
                            "ar": "معلومات المادة الفعالة غير متاحة لهذا الدواء، فلم يتم فحص تنبيهات الحالات."})
        if keys:
            out["overall_level"] = "review_required"
        return out
    toks = set()
    for a in active_names:
        toks |= _tokens(a)
    if keys:
        for r in db.scalars(select(ConditionIngredientRule).where(ConditionIngredientRule.condition_key.in_(keys))):
            if r.ingredient in toks:
                out["alerts"].append({"kind": "condition_ingredient", "level": "review_required", "condition_key": r.condition_key,
                                      "condition_en": r.condition_en, "condition_ar": r.condition_ar, "ingredient": r.ingredient,
                                      "message": r.statement_en, "message_ar": f"{r.condition_ar} + {r.ingredient}: {COND_AR_NOTE}",
                                      "source": r.source_name, "source_url": r.source_url, "retrieved_on": r.retrieved_on.isoformat(),
                                      "verification_status": r.verification_status})
    if out["alerts"]:
        out["overall_level"] = "review_required"
    return out
