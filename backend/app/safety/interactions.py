"""Interaction engine. It only reports what the loaded, cited dataset contains.

States
- unverified : no interaction dataset available (or ingredient identity missing for a medication)
- verified_none_found : dataset available, every pair fully identified, nothing found (NOT a safety guarantee)
- findings : one or more interactions found
Duplicate active ingredients are detected deterministically (same ingredient in two medications).
"""
from dataclasses import dataclass
from itertools import combinations
from .common import normalize, UNVERIFIED_INTERACTION, UNVERIFIED_INTERACTION_AR, NO_GUARANTEE, NO_GUARANTEE_AR, EMERGENCY


@dataclass
class InteractionRecord:
    id: str
    category: str
    ingredient_terms: frozenset  # normalized active ingredient names (or food/supplement terms)
    description: str
    severity: str  # verbatim from source
    consequences: str | None
    recommended_action: str | None
    source_name: str
    source_reference: str | None
    last_updated: str | None
    synthetic: bool = False


@dataclass
class MedIngredients:
    id: str
    name: str
    active: list[str]


def check_interactions(meds: list[MedIngredients], records: list[InteractionRecord] | None,
                       dataset_available: bool, dataset_name: str | None = None) -> dict:
    findings, duplicates, gaps = [], [], []

    # duplicates: deterministic, independent of the dataset
    for a, b in combinations(meds, 2):
        shared = {normalize(x) for x in a.active} & {normalize(x) for x in b.active} - {""}
        if shared:
            duplicates.append({"category": "duplicate_active_ingredient", "medication_a": a.name, "medication_b": b.name,
                               "ingredients": sorted(shared),
                               "description": "Both medications contain the same active ingredient.",
                               "recommended_action": "Ask a pharmacist or physician whether using both is intended.",
                               "source": "Rule: identical active ingredient identifiers in the medication records"})

    for m in meds:
        if not m.active:
            gaps.append({"medication": m.name, "reason": "Active ingredient information is unavailable"})

    if not dataset_available:
        return {"status": "unverified", "message_en": UNVERIFIED_INTERACTION, "message_ar": UNVERIFIED_INTERACTION_AR,
                "interactions": [], "duplicates": duplicates, "gaps": gaps, "dataset": None,
                "overall_level": "high" if duplicates else "review_required", "emergency_guidance": None}

    for a, b in combinations(meds, 2):
        ta, tb = {normalize(x) for x in a.active}, {normalize(x) for x in b.active}
        for r in records or []:
            if r.category not in ("drug_drug", "contraindication"):
                continue
            terms = r.ingredient_terms
            if len(terms) >= 2 and any(t1 in ta and t2 in tb for t1 in terms for t2 in terms if t1 != t2):
                findings.append({
                    "category": r.category, "medication_a": a.name, "medication_b": b.name,
                    "description": r.description, "clinical_severity_from_source": r.severity,
                    "potential_consequences": r.consequences or "Not stated by source",
                    "recommended_professional_action": r.recommended_action or "Consult a pharmacist or physician.",
                    "source": r.source_name, "source_reference": r.source_reference,
                    "last_updated": r.last_updated, "record_id": r.id, "dataset_is_synthetic_test_data": r.synthetic})

    if gaps and not findings:
        status = "unverified"
    elif findings:
        status = "findings"
    else:
        status = "verified_none_found"
    overall = "review_required"
    if findings or duplicates:
        overall = "high"
    elif status == "verified_none_found":
        overall = "no_known_match"
    return {"status": status, "interactions": findings, "duplicates": duplicates, "gaps": gaps,
            "dataset": dataset_name, "overall_level": overall,
            "message_en": (UNVERIFIED_INTERACTION if status == "unverified" else
                           (NO_GUARANTEE if status == "verified_none_found" else
                            "Known interactions were found in the loaded dataset. Discuss them with a pharmacist or physician.")),
            "message_ar": (UNVERIFIED_INTERACTION_AR if status == "unverified" else
                           (NO_GUARANTEE_AR if status == "verified_none_found" else
                            "تم العثور على تداخلات معروفة في قاعدة البيانات. ناقشها مع الصيدلي أو الطبيب.")),
            "emergency_guidance": EMERGENCY if findings else None}
