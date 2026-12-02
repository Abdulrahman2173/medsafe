"""AI second look at a medication against the patient's recorded data (Gemini). SUGGESTIONS ONLY.

Guardrails (enforced in code, not just in the prompt):
 - the model sees only structured data we pass in; it may not use outside facts about the patient;
 - every concern must point to an item that really exists in the medicine's ingredients or the patient's record
   (hallucinated references are dropped);
 - it can only RAISE the displayed level (to review_required, or high when flagged serious), never lower it,
   and never produces "safe" or "no problem";
 - results are labelled as AI-suggested and not verified against a cited source.
"""
import json
import httpx
from app.core.config import get_settings
from app.ai import vision
from app.safety.common import normalize

PROMPT = (
    "You assist a pharmacist-style safety review. You get JSON: a medicine's active ingredients, and a patient's recorded "
    "allergies, conditions and current medicines. Use ONLY this data and well-established general pharmacology. "
    "List possible concerns between the medicine's ingredients and the patient's recorded data: a possible allergy or "
    "cross-reaction, a condition for which an ingredient is commonly cautioned, or an interaction with a current medicine. "
    "Do not invent patient facts. Do not give doses, treatment or diagnosis. Never say the medicine is safe and never say there is no risk. "
    "If you are not sure, leave it out. Do not list a medicine merely because it is used to treat one of the patient's conditions. If the patient already takes the same ingredient, report it as an interaction (duplicate) with serious=false. Set serious=true only for a possible severe or life-threatening reaction. "
    "'ingredient' must be one of the given active ingredients; 'patient_item' must be copied exactly from the patient's data. "
    'Reply with JSON only: {"concerns": [{"type": "allergy|condition|interaction", "ingredient": "...", "patient_item": "...", '
    '"serious": true|false, "reason_en": "one short sentence", "reason_ar": "جملة قصيرة بالعربية"}]}'
)


def enabled() -> bool:
    s = get_settings()
    return bool(s.safety_ai_enabled and s.gemini_api_key)


def review(ingredients: list[str], allergies: list[str], conditions: list[str], meds: list[str]) -> dict:
    """Returns {"status": "ok"|"unavailable"|"off", "concerns": [...]}. Never raises."""
    if not enabled():
        return {"status": "off", "concerns": []}
    if not ingredients or not (allergies or conditions or meds):
        return {"status": "ok", "concerns": [], "note": "nothing to compare"}
    s = get_settings()
    if not vision._quota_ok(s.vision_daily_limit):
        return {"status": "unavailable", "concerns": []}
    data = {"active_ingredients": ingredients, "patient_allergies": allergies, "patient_conditions": conditions,
            "patient_current_medicines": meds}
    body = {"contents": [{"parts": [{"text": PROMPT + "\nDATA: " + json.dumps(data, ensure_ascii=False)}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 1500, "responseMimeType": "application/json"}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{s.vision_model}:generateContent"
    try:
        r = httpx.post(url, json=body, headers={"x-goog-api-key": s.gemini_api_key}, timeout=max(s.vision_timeout_s, 30.0))
        r.raise_for_status()
        j = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
    except Exception:
        return {"status": "unavailable", "concerns": []}
    ing_n = {normalize(x): x for x in ingredients}
    pat_n = {normalize(x): x for x in allergies + conditions + meds}
    out = []
    for c in (j.get("concerns") or [])[:10]:
        if not isinstance(c, dict):
            continue
        ing, pit = normalize(str(c.get("ingredient", ""))), normalize(str(c.get("patient_item", "")))
        t = c.get("type") if c.get("type") in ("allergy", "condition", "interaction") else None
        if not t or ing not in ing_n or pit not in pat_n:
            continue  # reference not in the data we sent: drop (possible hallucination)
        en = " ".join(str(c.get("reason_en", "")).split())[:240]
        ar = " ".join(str(c.get("reason_ar", "")).split())[:240]
        if not en and not ar:
            continue
        serious = bool(c.get("serious")) and not (t == "interaction" and (ing in pit or pit in ing))  # a plain duplicate is not life-threatening
        out.append({"type": t, "ingredient": ing_n[ing], "patient_item": pat_n[pit], "serious": serious,
                    "reason_en": en, "reason_ar": ar or en})
    return {"status": "ok", "concerns": out}
