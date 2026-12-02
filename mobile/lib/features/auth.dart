import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/strings.dart';
import '../widgets/common.dart';

class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key, required this.api, required this.s, required this.onSignedIn, required this.onToggleLang});
  final ApiClient api; final S s; final VoidCallback onSignedIn, onToggleLang;
  @override
  State<AuthScreen> createState() => _AuthState();
}

class _AuthState extends State<AuthScreen> {
  final email = TextEditingController(), pass = TextEditingController(), name = TextEditingController(), dob = TextEditingController();
  bool register = false, consent = false, busy = false;
  Future<void> submit() async {
    final s = widget.s;
    setState(() => busy = true);
    try {
      if (register) {
        if (!consent) throw ApiException(0, s.t('Health data consent is required', 'الموافقة على معالجة البيانات الصحية مطلوبة'));
        await widget.api.register({'full_name': name.text, 'email': email.text, 'password': pass.text, 'date_of_birth': dob.text,
          'preferred_language': s.ar ? 'ar' : 'en', 'health_data_consent': true});
      }
      await widget.api.login(email.text, pass.text);
      widget.onSignedIn();
    } catch (e) { if (mounted) showError(context, e); }
    if (mounted) setState(() => busy = false);
  }
  @override
  Widget build(BuildContext c) {
    final s = widget.s;
    return Scaffold(
      appBar: AppBar(title: const Text('MedSafe Access'), actions: [TextButton(onPressed: widget.onToggleLang, child: Text(s.ar ? 'EN' : 'عربي'))]),
      body: ListView(padding: const EdgeInsets.all(20), children: [
        Text(register ? s.t('Create account', 'إنشاء حساب') : s.t('Sign in', 'تسجيل الدخول'), style: Theme.of(c).textTheme.titleLarge),
        if (register) TextField(controller: name, decoration: InputDecoration(labelText: s.t('Full name', 'الاسم'))),
        TextField(controller: email, keyboardType: TextInputType.emailAddress, decoration: InputDecoration(labelText: s.t('Email', 'البريد الإلكتروني'))),
        TextField(controller: pass, obscureText: true, decoration: InputDecoration(labelText: s.t('Password', 'كلمة المرور'))),
        if (register) TextField(controller: dob, decoration: InputDecoration(labelText: s.t('Date of birth (YYYY-MM-DD)', 'تاريخ الميلاد (YYYY-MM-DD)'))),
        if (register) CheckboxListTile(value: consent, onChanged: (v) => setState(() => consent = v ?? false),
            title: Text(s.t('I agree to storing my health data in this app to check medicines for me. I can delete it any time.',
                'أوافق على حفظ بياناتي الصحية في التطبيق لفحص الأدوية. يمكنني حذفها في أي وقت.'))),
        const SizedBox(height: 12),
        BigButton(label: register ? s.t('Register', 'تسجيل') : s.t('Sign in', 'دخول'), icon: Icons.login, onTap: busy ? null : submit),
        TextButton(onPressed: () => setState(() => register = !register), child: Text(register ? s.t('I have an account', 'عندي حساب') : s.t('New here? Register', 'مستخدم جديد؟ سجل'))),
        Disclaimer(s.disclaimer),
      ]),
    );
  }
}
