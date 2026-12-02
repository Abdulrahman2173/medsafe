"""Shared constants and text normalisation for the deterministic safety engines.

No clinical facts live in this file. Ingredient identity comes from the database, which must
be populated from a cited source (see docs/medical-safety/DATA_SOURCES.md).
"""
import re
import unicodedata

LEVELS = ["no_known_match", "review_required", "high", "critical"]  # ascending
LEVEL_LABELS = {
    "critical": {"en": "Critical", "ar": "حرج"},
    "high": {"en": "High", "ar": "مرتفع"},
    "review_required": {"en": "Review Required", "ar": "يتطلب مراجعة"},
    "no_known_match": {"en": "No Known Match", "ar": "لا توجد مطابقة معروفة"},
}
LEVEL_SYMBOL = {"critical": "!!!", "high": "!!", "review_required": "?", "no_known_match": "i"}  # not colour-only

NO_GUARANTEE = ("No Known Match does not mean this medication is safe. "
                "Please consult a pharmacist or physician before taking it.")
NO_GUARANTEE_AR = "عدم وجود مطابقة معروفة لا يعني أن الدواء آمن. يرجى استشارة الصيدلي أو الطبيب قبل استخدامه."
UNVERIFIED_INTERACTION = "Interaction information could not be verified. Please consult a pharmacist or physician."
UNVERIFIED_INTERACTION_AR = "تعذر التحقق من معلومات التداخل الدوائي. يرجى استشارة الصيدلي أو الطبيب."
EMERGENCY = ("If you have trouble breathing, swelling of the face or throat, fainting, or any severe reaction, "
             "seek emergency medical help immediately.")
INFO_UNAVAILABLE = "Information unavailable"

_AR_DIAC = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize(text: str | None) -> str:
    """Case/diacritic/whitespace normalisation for Arabic + Latin. Does NOT translate or map synonyms."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", text).lower().translate(_AR_DIGITS)
    t = _AR_DIAC.sub("", t).translate(_AR_MAP)
    t = re.sub(r"[^\w\s./%+-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_STRENGTH = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mcg|µg|ug|mg|g|ml|iu|%|مجم|ملجم|جم|مل)\b", re.I)
_UNIT_MAP = {"µg": "mcg", "ug": "mcg", "مجم": "mg", "ملجم": "mg", "جم": "g", "مل": "ml"}


def parse_strengths(text: str | None) -> list[tuple[float, str]]:
    out = []
    for num, unit in _STRENGTH.findall(normalize(text) if text else ""):
        u = _UNIT_MAP.get(unit.lower(), unit.lower())
        v = float(num.replace(",", "."))
        if u == "g":
            v, u = v * 1000, "mg"
        out.append((round(v, 4), u))
    return out
