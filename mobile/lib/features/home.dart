import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/strings.dart';
import '../widgets/common.dart';
import 'profile.dart';
import 'medicine.dart';
import 'reports.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key, required this.api, required this.s, required this.onToggleLang, required this.onSignedOut});
  final ApiClient api; final S s; final VoidCallback onToggleLang, onSignedOut;
  void _go(BuildContext c, Widget w) => Navigator.push(c, MaterialPageRoute(builder: (_) => Directionality(textDirection: s.ar ? TextDirection.rtl : TextDirection.ltr, child: w)));
  @override
  Widget build(BuildContext c) => Scaffold(
        appBar: AppBar(title: const Text('MedSafe Access'), actions: [
          TextButton(onPressed: onToggleLang, child: Text(s.ar ? 'EN' : 'عربي')),
          IconButton(icon: const Icon(Icons.logout), onPressed: () async { await api.signOut(); onSignedOut(); }),
        ]),
        body: ListView(padding: const EdgeInsets.all(20), children: [
          BigButton(label: s.t('Check a medicine', 'افحص دواء'), icon: Icons.search, onTap: () => _go(c, MedicineScreen(api: api, s: s))),
          const SizedBox(height: 12),
          BigButton(label: s.t('My health profile and allergies', 'ملفي الصحي والحساسية'), icon: Icons.person, onTap: () => _go(c, ProfileScreen(api: api, s: s))),
          const SizedBox(height: 12),
          BigButton(label: s.t('Doctor report (PDF)', 'تقرير للطبيب (PDF)'), icon: Icons.description, onTap: () => _go(c, ReportsScreen(api: api, s: s))),
          Disclaimer(s.disclaimer),
        ]),
      );
}
