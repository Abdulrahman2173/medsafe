"""Bilingual (Arabic/English) PDF medication safety report built with ReportLab."""
import io
import os
from datetime import date
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
import arabic_reshaper
from bidi.algorithm import get_display

ASSETS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(ASSETS, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(ASSETS, "DejaVuSans-Bold.ttf")))
NAVY, TEAL = colors.HexColor("#123047"), colors.HexColor("#16A6A1")

T = {
    "title": {"en": "Medication Safety Report", "ar": "تقرير السلامة الدوائية"},
    "generated": {"en": "Report generated", "ar": "تاريخ إنشاء التقرير"},
    "patient": {"en": "Patient information", "ar": "بيانات المريض"},
    "meds": {"en": "Current medications", "ar": "الأدوية الحالية"},
    "allergies": {"en": "Recorded allergies", "ar": "الحساسية المسجلة"},
    "reactions": {"en": "Previous adverse reactions (patient reported)", "ar": "ردود الفعل الدوائية السابقة (كما أبلغ المريض)"},
    "scanned": {"en": "Scanned medication information", "ar": "معلومات الدواء الممسوح"},
    "interactions": {"en": "Detected known interactions", "ar": "التداخلات الدوائية المعروفة"},
    "missing": {"en": "Missing or unverified information", "ar": "معلومات ناقصة أو غير موثقة"},
    "sources": {"en": "Source references", "ar": "المصادر"},
    "disclaimer": {"en": "Medical disclaimer", "ar": "إخلاء المسؤولية الطبية"},
    "disc_text": {"en": "MedSafe Access is a medication safety and accessibility support tool. It is not a diagnostic or "
                        "prescribing system and does not replace a physician or pharmacist. Items marked patient-reported "
                        "have not been verified. A lack of recorded matches does not mean a medication is safe.",
                  "ar": "ميدسيف أكسس أداة دعم للسلامة الدوائية وإمكانية الوصول. وهي ليست نظام تشخيص أو وصف دواء ولا تغني عن الطبيب أو الصيدلي. "
                        "البنود المكتوبة كمبلغ عنها من المريض لم يتم التحقق منها. عدم وجود مطابقة مسجلة لا يعني أن الدواء آمن."},
    "none": {"en": "None recorded", "ar": "لا يوجد"},
    "unavail": {"en": "Information unavailable", "ar": "المعلومات غير متوفرة"},
    "level": {"en": "Alert level", "ar": "مستوى التنبيه"},
    "verif": {"en": "Verification", "ar": "التوثيق"},
}
VER = {
    "confirmed_by_professional": {"en": "Confirmed by professional", "ar": "مؤكد من مختص"},
    "patient_reported": {"en": "Patient reported", "ar": "مبلغ عنه من المريض"},
    "suspected": {"en": "Suspected", "ar": "مشتبه به"},
    "ruled_out": {"en": "Ruled out", "ar": "تم استبعاده"},
}


def _shape(text, lang):
    text = "" if text is None else str(text)
    if lang == "ar":
        return get_display(arabic_reshaper.reshape(text))
    return text


def build_pdf(data: dict, lang: str, sections: list[str]) -> bytes:
    """data: dict with keys patient, medications, allergies, reactions, scanned, interactions, sources."""
    rtl = lang == "ar"
    t = lambda k: _shape(T[k][lang], lang)
    base = ParagraphStyle("b", fontName="DejaVu", fontSize=10, leading=15, alignment=2 if rtl else 0)
    h1 = ParagraphStyle("h1", parent=base, fontName="DejaVu-Bold", fontSize=18, textColor=NAVY, leading=24)
    h2 = ParagraphStyle("h2", parent=base, fontName="DejaVu-Bold", fontSize=12, textColor=TEAL, spaceBefore=10, spaceAfter=4)
    small = ParagraphStyle("s", parent=base, fontSize=8.5, leading=12, textColor=colors.HexColor("#444444"))
    P = lambda s, st=base: Paragraph(_shape(s, lang).replace("&", "&amp;").replace("<", "&lt;"), st)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="MedSafe Access - " + T["title"][lang], author="MedSafe Access")
    story = [Paragraph(t("title"), h1), Paragraph(f"{t('generated')}: {date.today().isoformat()}", small), Spacer(1, 6)]

    def table(rows, widths=None):
        tb = Table([[Paragraph(_shape(c, lang).replace("&", "&amp;").replace("<", "&lt;"),
                               ParagraphStyle("c", parent=base, fontSize=9, leading=12)) for c in r] for r in rows],
                   colWidths=widths, repeatRows=1)
        tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6F4F4")),
                                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA9B3")),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return tb

    def order(row):
        return list(reversed(row)) if rtl else row

    missing = []
    if "patient" in sections:
        p = data["patient"]
        story.append(Paragraph(t("patient"), h2))
        rows = [[("Name", "الاسم"), p["full_name"]], [("Date of birth", "تاريخ الميلاد"), p["date_of_birth"]],
                [("Age", "العمر"), p["age"]]]
        if p.get("conditions"):
            rows.append([("Conditions", "الحالات"), "; ".join(f"{c['name']} ({VER.get(c['verification_status'], {}).get(lang, '')})"
                                                              for c in p["conditions"])])
        story.append(table([order([r[0][1] if rtl else r[0][0], str(r[1])]) for r in rows], [45 * mm, 120 * mm] if not rtl else [120 * mm, 45 * mm]))
    if "medications" in sections:
        story.append(Paragraph(t("meds"), h2))
        meds = data["medications"]
        if not meds:
            story.append(P(T["none"][lang]))
        else:
            hdr = ("Medication", "Strength", "Active ingredients", "Verified in catalog") if not rtl else ("الدواء", "التركيز", "المواد الفعالة", "موثق في القاعدة")
            rows = [list(hdr)]
            for m in meds:
                ai = m["active_ingredients"]
                rows.append([m["name"], m.get("strength") or T["unavail"][lang],
                             ", ".join(ai) if isinstance(ai, list) else T["unavail"][lang],
                             ("Yes" if m["verified"] else "No (patient entered)") if not rtl else ("نعم" if m["verified"] else "لا (أدخله المريض)")])
                if not m["verified"]:
                    missing.append(f"{m['name']}: " + ("not matched to verified catalog" if not rtl else "غير مطابق للقاعدة الموثقة"))
            story.append(table([order(r) for r in rows]))
    if "allergies" in sections:
        story.append(Paragraph(t("allergies"), h2))
        al = data["allergies"]
        if not al:
            story.append(P(T["none"][lang]))
        else:
            hdr = ("Allergen", "Reaction / severity (reported)", "Verification") if not rtl else ("المسبب", "رد الفعل / الشدة (كما ذكر المريض)", "التوثيق")
            rows = [list(hdr)]
            for a in al:
                allergen = a["active_ingredient"] or a["inactive_ingredient"] or a["medication_name"]
                rows.append([allergen, f"{a.get('reaction_type') or '-'} / {a['severity_reported']}",
                             VER[a["verification_status"]][lang]])
                if a["verification_status"] in ("patient_reported", "suspected"):
                    missing.append(f"{allergen}: " + ("not verified by a professional" if not rtl else "لم يتم توثيقه من مختص"))
            story.append(table([order(r) for r in rows]))
    if "reactions" in sections:
        story.append(Paragraph(t("reactions"), h2))
        rs = data["reactions"]
        if not rs:
            story.append(P(T["none"][lang]))
        for r in rs:
            rep = r["report"]
            lines = [f"{rep['patient_reported_medication']}: {rep['reported_reaction']}"]
            if rep["reported_symptoms"]:
                lines.append(("Symptoms: " if not rtl else "الأعراض: ") + ", ".join(rep["reported_symptoms"]))
            lines.append((("Severity (patient reported): " if not rtl else "الشدة (حسب المريض): ")) + rep["severity_reported_by_patient"])
            lines.append(rep["verification_status"] if not rtl else
                         ("مؤكد من مختص" if r["confirmed_by_professional"] else "غير مؤكد من مختص" if r["confirmed_by_professional"] is False else "حالة التوثيق غير مذكورة"))
            if rep["missing_information"]:
                missing.append(f"{rep['patient_reported_medication']}: " + ", ".join(rep["missing_information"]))
            story.append(KeepTogether([P("\u2022 " + " | ".join(lines))]))
    if "scanned" in sections and data.get("scanned"):
        story.append(Paragraph(t("scanned"), h2))
        sc = data["scanned"]
        rows = [[("Name", "الاسم"), sc["name"]], [("Strength", "التركيز"), sc.get("strength") or T["unavail"][lang]],
                [("Dosage form", "الشكل الدوائي"), sc.get("dosage_form") or T["unavail"][lang]],
                [("Active ingredients", "المواد الفعالة"), ", ".join(sc["active_ingredients"]) if isinstance(sc["active_ingredients"], list) else T["unavail"][lang]],
                [("Inactive ingredients", "المواد غير الفعالة"), ", ".join(sc["inactive_ingredients"]) if isinstance(sc["inactive_ingredients"], list) else T["unavail"][lang]],
                [("Source", "المصدر"), sc.get("source") or T["unavail"][lang]],
                [("Last verified", "آخر توثيق"), sc.get("last_verified") or T["unavail"][lang]]]
        story.append(table([order([r[0][1] if rtl else r[0][0], str(r[1])]) for r in rows], [45 * mm, 120 * mm] if not rtl else [120 * mm, 45 * mm]))
        if sc.get("source_is_synthetic_test_data"):
            story.append(P("TEST DATA: not real medical information." if not rtl else "بيانات اختبار: ليست معلومات طبية حقيقية.", small))
    if "interactions" in sections:
        story.append(Paragraph(t("interactions"), h2))
        it = data.get("interactions")
        if it is None:
            story.append(P("Not evaluated." if not rtl else "لم يتم التقييم."))
        else:
            story.append(P(it["message_ar"] if rtl else it["message_en"]))
            for i in it["interactions"]:
                story.append(P(f"\u2022 {i['medication_a']} + {i['medication_b']}: {i['description']} "
                               f"[{i['clinical_severity_from_source']}] ({i['source']}, {i.get('last_updated') or '-'})"))
            for d in it["duplicates"]:
                story.append(P(f"\u2022 {d['medication_a']} + {d['medication_b']}: " +
                               ("duplicate active ingredient: " if not rtl else "مادة فعالة مكررة: ") + ", ".join(d["ingredients"])))
            if it["status"] == "unverified":
                missing.append(T["interactions"][lang] + ": " + (it["message_ar"] if rtl else it["message_en"]))
    story.append(Paragraph(t("missing"), h2))
    if missing:
        for m in missing:
            story.append(P("\u2022 " + m))
    else:
        story.append(P(T["none"][lang]))
    story.append(Paragraph(t("sources"), h2))
    srcs = data.get("sources") or []
    story.append(P("; ".join(srcs) if srcs else ("No clinical data sources were used." if not rtl else "لم تستخدم مصادر بيانات سريرية.")))
    story.append(Paragraph(t("disclaimer"), h2))
    story.append(P(T["disc_text"][lang]))
    doc.build(story)
    return buf.getvalue()
