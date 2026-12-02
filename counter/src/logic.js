// Pure, testable logic for the counter (no DOM).
export const MAX_SELECTION = 15;

export function toggle(selected, key) {
  const s = new Set(selected);
  s.has(key) ? s.delete(key) : s.add(key);
  return [...s];
}

export function summary(selected, buttons, lang) {
  return selected.map((k) => buttons.find((b) => b.key === k)).filter(Boolean).map((b) => b[lang]);
}

export function isEmergency(selected) {
  return selected.includes("emergency");
}

export function dir(lang) {
  return lang === "ar" ? "rtl" : "ltr";
}

// Speech-to-text output is never shown to the patient until the speaker confirms (and may edit) it.
export function canSendTranscript({ text, confirmed }) {
  return typeof text === "string" && text.trim().length > 0 && confirmed === true;
}

export const STRINGS = {
  ar: {
    welcome: "مرحبا بك في ميدسيف أكسس", help: "كيف يمكننا مساعدتك اليوم؟", confirm: "تأكيد", edit: "تعديل الاختيار",
    startOver: "ابدأ من جديد", staff: "طلب مساعدة من الموظف", selected: "اختياراتك", none: "لم تختر شيئا بعد",
    consent: "هل تسمح بحفظ هذه المحادثة؟ (الافتراضي: لا)", yes: "نعم، احفظ", no: "لا، لا تحفظ", sent: "تم إرسال طلبك. من فضلك انتظر الموظف.",
    reply: "رد الصيدلي", hear: "استمع", done: "إنهاء", notice: "للتواصل فقط. الاختيار لا يعني وصف دواء.",
    emergency: "تم إبلاغ الموظفين فورا.", language: "اختر اللغة", offline: "لا يوجد اتصال بالخادم",
  },
  en: {
    welcome: "Welcome to MedSafe Access", help: "How can we help you today?", confirm: "Confirm", edit: "Edit Selection",
    startOver: "Start Over", staff: "Request Staff Assistance", selected: "Your selection", none: "Nothing selected yet",
    consent: "May we save this conversation? (Default: no)", yes: "Yes, save it", no: "No, do not save", sent: "Your request was sent. Please wait for staff.",
    reply: "Pharmacist reply", hear: "Listen", done: "Finish", notice: "For communication only. Selecting an item does not recommend a medicine.",
    emergency: "Staff were alerted immediately.", language: "Choose language", offline: "Cannot reach the server",
  },
};
