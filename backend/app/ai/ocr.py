"""Medication-package OCR. Preprocessing with OpenCV, text via Tesseract.
Never produces an identity; it only returns text + per-word confidence. Identity is decided by matching + patient confirmation.
"""
from dataclasses import dataclass, field
import re
from app.core.config import get_settings


class OcrUnavailable(Exception):
    pass


class UnreadableImage(Exception):
    pass


@dataclass
class OcrResult:
    text: str
    confidence: float  # 0..1 mean over words with conf >= 0
    word_count: int
    languages: list[str]
    barcode: str | None = None
    quality: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _decode(data: bytes):
    import cv2, numpy as np
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise UnreadableImage("Could not decode the image")
    return img


def assess_quality(img) -> dict:
    import cv2
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return {"width": int(img.shape[1]), "height": int(img.shape[0]),
            "sharpness": float(cv2.Laplacian(g, cv2.CV_64F).var()), "brightness": float(g.mean())}


def _limit(img, m=1600):
    import cv2
    h, w = img.shape[:2]
    if max(h, w) > m:
        k = m / max(h, w)
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return img


def preprocess(img):
    import cv2
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    if max(h, w) < 1400:
        s = 1400 / max(h, w)
        g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    g = cv2.fastNlMeansDenoising(g, None, 10, 7, 21)
    return cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)


def detect_barcode(img) -> str | None:
    try:
        import cv2
        det = cv2.barcode.BarcodeDetector()
        res = det.detectAndDecodeWithType(img)
        ok, decoded = res[0], res[1]
        if ok and decoded:
            for d in (decoded if isinstance(decoded, (list, tuple)) else [decoded]):
                if d and re.fullmatch(r"\d{8,14}", str(d)):
                    return str(d)
    except Exception:
        return None
    return None


def _flat(g):
    """Remove uneven lighting (screen glare, shadows) by dividing by a blurred background."""
    import cv2
    bg = cv2.medianBlur(cv2.resize(g, None, fx=.25, fy=.25), 31)
    bg = cv2.resize(bg, (g.shape[1], g.shape[0]))
    return cv2.normalize(cv2.divide(g, bg, scale=255), None, 0, 255, cv2.NORM_MINMAX)


def _rot(g, a):
    import cv2
    h, w = g.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1)
    c, s_ = abs(M[0, 0]), abs(M[0, 1])
    nw, nh = int(h * s_ + w * c), int(h * c + w * s_)
    M[0, 2] += nw / 2 - w / 2
    M[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(g, M, (nw, nh), flags=cv2.INTER_CUBIC, borderValue=255)


_ANGLES = (0, -15, 15, -30, 30, -60, 60, -45, 45, -75, 75)
_KEEP_CONF = 45  # per-word Tesseract confidence (0-100) needed to keep a word


def _words(pytesseract, Image, arr, lang, psm, timeout):
    d = pytesseract.image_to_data(Image.fromarray(arr), lang=lang, output_type=pytesseract.Output.DICT,
                                  config=f"--psm {psm}", timeout=timeout)
    out = []
    for t, c in zip(d["text"], d["conf"]):
        t = (t or "").strip()
        try:
            c = float(c)
        except (TypeError, ValueError):
            continue
        if t and c >= _KEEP_CONF and (sum(ch.isalpha() for ch in t) >= 2 or t.isdigit()):
            out.append((t, c / 100.0))
    return out


def run_ocr(data: bytes, stop=None, budget_s: float = 20.0) -> OcrResult:
    """Multi-pass reading of a photographed package.

    Passes: lighting-flattened grayscale, normal and inverted polarity, several rotations (box text is often tilted),
    sparse-text mode, plus one Arabic+English pass. Stops early when `stop(text)` says the text already identifies a
    candidate, and always stops at `budget_s`. Never decides identity: it returns text and word confidences only.
    """
    import time
    s = get_settings()
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
    except Exception as e:  # missing binary / package
        raise OcrUnavailable("OCR engine (Tesseract) is not available") from e
    import cv2
    from PIL import Image
    img = _limit(_decode(data))
    quality = assess_quality(img)
    warnings = []
    if quality["sharpness"] < 60:
        warnings.append("image_blurry")
    if quality["brightness"] < 50 or quality["brightness"] > 220:
        warnings.append("poor_lighting")
    if min(quality["width"], quality["height"]) < 400:
        warnings.append("low_resolution")
    available = set(pytesseract.get_languages(config=""))
    want = [l for l in s.ocr_languages.split("+") if l] or ["eng"]
    has_ara = "ara" in available and "ara" in want
    if set(want) - available:
        warnings.append("ocr_language_missing:" + ",".join(sorted(set(want) - available)))
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if max(g.shape) < 1400:
        k = 1400 / max(g.shape)
        g = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    flat = _flat(g)
    t0 = time.time()
    seen, words, confs, passes = set(), [], [], 0

    def add(ws):
        for t, c in ws:
            key = t.lower().strip(".,;:()[]®™’'\"")
            if key and key not in seen:
                seen.add(key)
                words.append(t)
                confs.append(c)

    def done():
        return stop is not None and words and stop(" ".join(words))

    try:
        # 1. natural reading of the photo as taken
        add(_words(pytesseract, Image, flat, "eng", 6, 12)); passes += 1
        if has_ara and time.time() - t0 < budget_s:
            add(_words(pytesseract, Image, flat, "ara+eng", 6, 12)); passes += 1
        # 2. sparse text, both polarities, several rotations (logos, white-on-colour text, tilted boxes)
        if not done():
            for a in _ANGLES:
                for pol in (0, 1):
                    if time.time() - t0 > budget_s:
                        raise TimeoutError
                    arr = 255 - flat if pol else flat
                    add(_words(pytesseract, Image, _rot(arr, a) if a else arr, "eng", 11, 8)); passes += 1
                    if done():
                        raise StopIteration
    except (TimeoutError, StopIteration):
        pass
    except RuntimeError as e:  # tesseract timeout on one pass: keep what we have
        if not words:
            raise UnreadableImage("Reading the image took too long") from e
    if time.time() - t0 > budget_s:
        warnings.append("time_budget_reached")
    conf = sum(confs) / len(confs) if confs else 0.0
    if "image_blurry" in warnings:
        conf *= 0.7
    if "poor_lighting" in warnings or "low_resolution" in warnings:
        conf *= 0.85
    quality["passes"] = passes
    return OcrResult(" ".join(words), round(conf, 3), len(words), ["eng"] + (["ara"] if has_ara else []),
                     detect_barcode(img), quality, warnings)
