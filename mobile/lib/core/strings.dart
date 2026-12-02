// Minimal AR/EN strings. Arabic is the default; layout flips to RTL automatically via Directionality.
class S {
  S(this.ar);
  final bool ar;
  String t(String en, String arText) => ar ? arText : en;
  static const disclaimerEn = 'Medication safety support tool. Not a diagnosis or prescription. Ask a pharmacist or doctor.';
  static const disclaimerAr = 'أداة مساعدة للسلامة الدوائية وليست تشخيصا أو وصفة طبية. اسأل الصيدلي أو الطبيب.';
  String get disclaimer => ar ? disclaimerAr : disclaimerEn;
  // Safety levels come from the backend. Never show "safe". Missing data is "could not be verified".
  // Backend levels: critical > high > review_required > no_known_match. Never "safe". Missing data is "could not be verified".
  String level(String? l) {
    switch (l) {
      case 'critical': return t('Critical: matches a recorded allergy', 'حرج: يتطابق مع حساسية مسجلة');
      case 'high': return t('High: matches a recorded allergy', 'مرتفع: يتطابق مع حساسية مسجلة');
      case 'review_required': return t('Needs review: ask a pharmacist', 'يتطلب مراجعة: اسأل الصيدلي');
      case 'no_known_match': return t('No known match in the recorded data (this does not mean safe)', 'لا توجد مطابقة معروفة في البيانات المسجلة (لا يعني أنه آمن)');
      default: return t('Could not be verified', 'لم يتم التحقق');
    }
  }
}
