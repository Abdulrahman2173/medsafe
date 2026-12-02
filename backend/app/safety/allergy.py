"""Deterministic allergy matching. Preserves provenance (which record, which ingredient, which field)."""
from dataclasses import dataclass, field
from .common import LEVELS, normalize, NO_GUARANTEE, NO_GUARANTEE_AR, EMERGENCY, INFO_UNAVAILABLE

SERIOUS = {"severe", "life_threatening"}


@dataclass
class MedView:
    name: str
    active: list[str]
    inactive: list[str]
    inactive_known: bool
    active_classes: dict[str, str] = field(default_factory=dict)  # normalized ingredient -> class from cited source
    source: str | None = None
    last_verified: str | None = None


@dataclass
class AllergyView:
    id: str
    medication_name: str | None
    active_ingredient: str | None
    inactive_ingredient: str | None
    severity: str
    verification: str  # confirmed_by_professional | patient_reported | suspected | ruled_out
    reaction_type: str | None = None


def _alert(level, kind, message, allergy: AllergyView | None = None, matched=None, field_=None, **extra):
    return {"level": level, "kind": kind, "message": message, "allergy_id": allergy.id if allergy else None,
            "matched_ingredient": matched, "matched_field": field_,
            "allergy_verification": allergy.verification if allergy else None,
            "allergy_severity_reported": allergy.severity if allergy else None, **extra}


def _level_for_match(a: AllergyView) -> str:
    if a.verification == "suspected":
        return "review_required"  # suspected is never escalated or cleared automatically
    if a.verification == "confirmed_by_professional":
        return "critical" if a.severity in SERIOUS else "high"
    # patient reported, not professionally verified
    return "high"


def check_allergies(med: MedView, allergies: list[AllergyView]) -> dict:
    alerts: list[dict] = []
    active = {normalize(x): x for x in med.active}
    inactive = {normalize(x): x for x in med.inactive}
    med_name_n = normalize(med.name)
    classes = {k: v for k, v in med.active_classes.items() if v}
    ruled_out = []

    for a in allergies:
        if a.verification == "ruled_out":
            ruled_out.append(a.id)
            continue
        matched = False
        ai = normalize(a.active_ingredient)
        ii = normalize(a.inactive_ingredient)
        mn = normalize(a.medication_name)
        if ai and ai in active:
            matched = True
            alerts.append(_alert(_level_for_match(a), "ingredient_match",
                                 f"Active ingredient '{active[ai]}' matches a recorded allergy.", a, active[ai], "active_ingredient"))
        if ii and ii in inactive:
            matched = True
            alerts.append(_alert(_level_for_match(a), "ingredient_match",
                                 f"Inactive ingredient '{inactive[ii]}' matches a recorded allergy.", a, inactive[ii], "inactive_ingredient"))
        # an allergy recorded only by medication name: exact normalized name match only
        if mn and mn == med_name_n:
            matched = True
            alerts.append(_alert(_level_for_match(a), "medication_name_match",
                                 "This medication has the same name as a medication recorded in your allergies.", a, med.name, "medication_name"))
        if not matched:
            # cross-reactivity: recorded allergen's class (if known from same source) equals a class in this drug
            for ing, cls in classes.items():
                if ai and ing != ai and med.active_classes.get(ai) == cls:
                    alerts.append(_alert("review_required", "possible_cross_reactivity",
                                         f"'{active[ing] if ing in active else ing}' belongs to the same recorded class as a "
                                         f"recorded allergen. Needs professional assessment.", a, ing, "class"))
                    break

    if not med.active:
        alerts.append(_alert("review_required", "missing_ingredient_info",
                             "Active ingredient information is unavailable for this medication."))
    if not med.inactive_known:
        for a in allergies:
            if a.verification != "ruled_out" and normalize(a.inactive_ingredient) and normalize(a.inactive_ingredient) not in inactive:
                alerts.append(_alert("review_required", "missing_ingredient_info",
                                     f"Inactive ingredients: {INFO_UNAVAILABLE}. Your recorded inactive-ingredient allergy "
                                     f"cannot be checked for this medication.", a))
    for a in allergies:
        if a.verification != "ruled_out" and not normalize(a.active_ingredient) and not normalize(a.inactive_ingredient) \
                and normalize(a.medication_name) and normalize(a.medication_name) != med_name_n:
            alerts.append(_alert("review_required", "allergen_ingredients_unrecorded",
                                 f"Your allergy to '{a.medication_name}' has no ingredient recorded, so it cannot be "
                                 f"compared with this medication's ingredients. Ask a pharmacist.", a))

    levels = [x["level"] for x in alerts]
    overall = max(levels, key=LEVELS.index) if levels else "no_known_match"
    result = {
        "medication": med.name, "overall_level": overall, "alerts": alerts, "ruled_out_allergy_ids": ruled_out,
        "source": med.source, "last_verified": med.last_verified,
        "disclaimer_en": NO_GUARANTEE, "disclaimer_ar": NO_GUARANTEE_AR,
        "emergency_guidance": EMERGENCY if overall in ("critical", "high") else None,
    }
    return result
