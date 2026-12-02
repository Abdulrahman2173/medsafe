"""Medication entity matching. Never auto-selects an uncertain candidate; the caller must obtain patient confirmation."""
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache
import re
from app.safety.common import normalize, parse_strengths

AMBIGUITY_MARGIN = 0.08


@dataclass
class Catalog:
    id: str
    name: str
    brands: list[str]
    active: list[str]
    strength: str | None
    dosage_form: str | None
    manufacturer: str | None
    barcode: str | None
    name_ar: str | None = None


@dataclass
class Candidate:
    medication_id: str
    name: str
    strength: str | None
    dosage_form: str | None
    confidence: float
    reasons: list[str]
    flags: list[str] = field(default_factory=list)


def _sim(a: str, b: str, floor: float = 0.0) -> float:
    if not a or not b:
        return 0.0
    sm = SequenceMatcher(None, a, b)
    # ratio() <= quick_ratio() <= real_quick_ratio(): skip the slow exact ratio when it cannot reach `floor` (same result, much faster)
    if floor and (sm.real_quick_ratio() < floor or sm.quick_ratio() < floor):
        return 0.0
    return sm.ratio()


@lru_cache(maxsize=None)
def _phrase_re(phrase: str):
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)")


def _contains_phrase(text: str, phrase: str) -> bool:
    return bool(phrase) and phrase in text and _phrase_re(phrase).search(text) is not None


# generic packaging words: too common to narrow the candidate pool (speed only; they still count in scoring)
_GENERIC = {"tablet", "tablets", "tabs", "tab", "capsule", "capsules", "caps", "cap", "extra", "film", "coated", "oral",
            "syrup", "susp", "suspension", "cream", "gel", "drops", "ampoule", "injection", "strip", "strips", "pack",
            "each", "contains", "contain", "store", "below", "dose", "dosage", "adults", "children", "forte", "plus"}


def _name_score(text_n: str, tokens: list[str], name: str) -> tuple[float, str | None]:
    n = normalize(name)
    if not n:
        return 0.0, None
    if _contains_phrase(text_n, n):
        return 1.0, "exact_name"
    nt = n.split()
    best = 0.0
    for i in range(len(tokens)):
        window = " ".join(tokens[i:i + len(nt)])
        best = max(best, _sim(window, n, 0.85))
    # single-token names must be near-exact to count
    if best >= 0.85:
        return best * 0.9, "fuzzy_name"
    return 0.0, None


def _head_score(tokens: list[str], name: str) -> float:
    """The distinctive first word of a product name (the brand word) read on its own, e.g. 'dopagon' from 'dopagon 2.5mg 20 tab'.
    Weaker than a full-name match; the strength and the patient's confirmation decide the rest."""
    n = normalize(name).split()
    if not n:
        return 0.0
    h = n[0]
    if len(h) < 5 or not h.isalpha() or h in _GENERIC:
        return 0.0
    best = 0.0
    for t in tokens:
        if abs(len(t) - len(h)) > 2 or not t.isalpha():
            continue
        best = max(best, 1.0 if t == h else _sim(t, h, 0.85))
    return best * 0.62 if best >= 0.85 else 0.0


_GENERIC_AR = {"مجم", "جم", "مل", "قرص", "اقراص", "قرصا", "كبسوله", "كبسولات", "شراب", "امبولات", "امبوله", "حقن", "حقنه", "كريم", "مرهم",
               "قطره", "نقط", "اقماع", "قمع", "لبوس", "للاطفال", "فوار", "اكياس", "كيس", "شريط", "علبه", "محلول", "معلق", "جل", "بخاخ", "اكسترا", "فورت", "بلس"}


def _cover_score(tokens: list[str], name: str, arabic: bool = False) -> float:
    """Several distinctive words of a product name read in the text (any order), e.g. 'panadol extra' from 'panadol extra optizorb 24 tabs'.
    Needs at least two distinctive words and 60% coverage; Arabic words may be slightly misread, so their match floor is lower."""
    nt = [t for t in normalize(name).split() if t.isalpha() and len(t) >= (4 if arabic else 3) and t not in (_GENERIC_AR if arabic else (_GENERIC - {"extra", "forte", "plus"}))]
    if len(nt) < 2:
        return 0.0
    floor = 0.85 if arabic else 0.88
    toks = {t for t in tokens if t.isalpha() and (len(t) >= 4 or not arabic)}
    hit = 0
    for w in nt:
        if w in toks or any(abs(len(t) - len(w)) <= 2 and _sim(t, w, floor) >= floor for t in toks):
            hit += 1
    cov = hit / len(nt)
    return 0.6 + 0.3 * cov if hit >= 2 and cov >= 0.6 else 0.0


_IDX: dict = {"id": None, "n": 0, "map": {}}


def _keys(token: str):
    t = token.strip("./%+-")
    if len(t) >= 3:
        yield t[:3]
        if len(t) >= 4:
            yield t[1:4]


def _index(catalog) -> dict:
    """Token-prefix index so a scan only scores medicines that share a word start with the OCR text (speed on 25k+ rows)."""
    if _IDX["id"] == id(catalog) and _IDX["n"] == len(catalog):
        return _IDX["map"]
    mp: dict = {}
    for i, m in enumerate(catalog):
        words = set()
        for txt in [m.name, m.name_ar, m.manufacturer, *m.brands, *m.active]:
            if txt:
                words.update(normalize(txt).split())
        for w in words:
            for k in _keys(w):
                mp.setdefault(k, []).append(i)
    _IDX.update(id=id(catalog), n=len(catalog), map=mp)
    return mp


def match(ocr_text: str, barcode: str | None, catalog: list[Catalog], min_confidence: float = 0.7, limit: int = 5):
    text_n = normalize(ocr_text)
    tokens = text_n.split()
    strengths = parse_strengths(ocr_text)
    cands: list[Candidate] = []
    pool = catalog
    if len(catalog) > 2000:
        mp = _index(catalog)
        idx = set()
        for tk in tokens:
            if tk in _GENERIC or not tk.isalpha():
                continue
            for k in _keys(tk):
                idx.update(mp.get(k, ()))
        if barcode:
            idx.update(i for i, m in enumerate(catalog) if m.barcode == barcode)
        pool = [catalog[i] for i in sorted(idx)]
    for m in pool:
        reasons, flags, score = [], [], 0.0
        if barcode and m.barcode and barcode == m.barcode:
            score, reasons = 0.98, ["barcode"]
        else:
            ns, why = _name_score(text_n, tokens, m.name)
            for b in m.brands:
                bs, bw = _name_score(text_n, tokens, b)
                if bs > ns:
                    ns, why = bs, "brand_" + (bw or "")
            if m.name_ar:
                bs, bw = _name_score(text_n, tokens, m.name_ar)
                if bs > ns:
                    ns, why = bs, "arabic_" + (bw or "")
            hs = max([_head_score(tokens, m.name)] + [_head_score(tokens, b) for b in m.brands])
            cs = max([_cover_score(tokens, m.name)] + [_cover_score(tokens, b) for b in m.brands] + ([_cover_score(tokens, m.name_ar, True)] if m.name_ar else []))
            if cs > max(hs, ns * 0.75):
                score, why = cs, "name_words"
                reasons.append(why)
                hs = 0.0
                ns = 0.0
                why = None
            if hs > ns * 0.75:
                score, why = hs, "brand_word"
                reasons.append(why)
            elif why:
                score = ns * 0.75
                reasons.append(why)
            ing_hits = [i for i in m.active if _contains_phrase(text_n, normalize(i))]
            if ing_hits and m.active:
                score += 0.15 * (len(ing_hits) / len(m.active))
                reasons.append("ingredient:" + ",".join(ing_hits))
            if m.manufacturer and _contains_phrase(text_n, normalize(m.manufacturer)):
                score += 0.05
                reasons.append("manufacturer")
        if score <= 0:
            continue
        mine = parse_strengths(m.strength) or parse_strengths(m.name)  # many catalog rows carry the strength only inside the name
        if strengths and mine:
            if any(s in strengths for s in mine):
                score += 0.10
                reasons.append("strength")
            else:
                score *= 0.6  # a different strength is a different product
                flags.append("strength_mismatch")
        elif mine and not strengths:
            score *= 0.92
            flags.append("strength_not_read")
        cands.append(Candidate(m.id, m.name, m.strength, m.dosage_form, round(min(score, 1.0), 3), reasons, flags))
    cands.sort(key=lambda c: -c.confidence)
    top = cands[:limit]
    # similar names / strengths: flag ambiguity among near-equal leaders
    if len(top) >= 2 and top[0].confidence - top[1].confidence < AMBIGUITY_MARGIN:
        for c in top:
            if top[0].confidence - c.confidence < AMBIGUITY_MARGIN:
                c.flags.append("ambiguous_similar_candidates")
    best = top[0] if top else None
    if not best or best.confidence < min_confidence:
        outcome = "low_confidence"
    elif "ambiguous_similar_candidates" in best.flags or "strength_mismatch" in best.flags:
        outcome = "ambiguous"
    else:
        outcome = "candidates"
    return {"outcome": outcome, "candidates": [c.__dict__ for c in top],
            "detected": {"strengths": [f"{v:g} {u}" for v, u in strengths], "barcode": barcode},
            "requires_confirmation": True}
