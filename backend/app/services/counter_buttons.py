"""The 15 initial communication buttons. Communication only: selecting one never recommends a medication."""
BUTTONS = [
    {"key": "headache", "icon": "headache", "ar": "صداع", "en": "Headache"},
    {"key": "stomach_pain", "icon": "stomach", "ar": "ألم في المعدة", "en": "Stomach Pain"},
    {"key": "fever", "icon": "thermometer", "ar": "حمى", "en": "Fever"},
    {"key": "cough", "icon": "cough", "ar": "سعال", "en": "Cough"},
    {"key": "allergy", "icon": "allergy", "ar": "حساسية", "en": "Allergy"},
    {"key": "sore_throat", "icon": "throat", "ar": "التهاب الحلق", "en": "Sore Throat"},
    {"key": "toothache", "icon": "tooth", "ar": "ألم في الأسنان", "en": "Toothache"},
    {"key": "skin_problem", "icon": "skin", "ar": "مشكلة جلدية", "en": "Skin Problem"},
    {"key": "eye_problem", "icon": "eye", "ar": "مشكلة في العين", "en": "Eye Problem"},
    {"key": "ear_problem", "icon": "ear", "ar": "مشكلة في الأذن", "en": "Ear Problem"},
    {"key": "medication_inquiry", "icon": "pill", "ar": "استفسار عن دواء", "en": "Medication Inquiry"},
    {"key": "prescription", "icon": "prescription", "ar": "وصفة طبية", "en": "Prescription"},
    {"key": "refill", "icon": "refill", "ar": "إعادة صرف الدواء", "en": "Refill Medication"},
    {"key": "emergency", "icon": "emergency", "ar": "مساعدة طارئة", "en": "Emergency Assistance"},
    {"key": "other", "icon": "other", "ar": "طلب آخر", "en": "Other Request"},
]
KEYS = {b["key"] for b in BUTTONS}

TEMPLATES = [
    ("please_wait", "من فضلك انتظر لحظة", "Please wait a moment", "response"),
    ("show_prescription", "من فضلك أرني الوصفة الطبية", "Please show me your prescription", "response"),
    ("write_symptoms", "هل يمكنك كتابة الأعراض أو الدواء الذي تحتاجه؟", "Can you write your symptoms or the medicine you need?", "response"),
    ("allergies_ask", "هل لديك حساسية من أي دواء؟", "Do you have any medication allergies?", "response"),
    ("see_doctor", "يرجى استشارة الطبيب بخصوص هذا", "Please consult a doctor about this", "response"),
    ("staff_coming", "أحد العاملين قادم إليك الآن", "A staff member is coming to you now", "response"),
]
