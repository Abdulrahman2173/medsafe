import 'package:flutter/material.dart';
import '../core/api_client.dart';
import '../core/strings.dart';
import '../widgets/common.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key, required this.api, required this.s});
  final ApiClient api; final S s;
  @override
  State<ProfileScreen> createState() => _ProfState();
}

class _ProfState extends State<ProfileScreen> {
  List<dynamic> allergies = [];
  final ing = TextEditingController(), drug = TextEditingController(), what = TextEditingController();
  Future<void> load() async {
    try { allergies = await widget.api.allergies(); } catch (e) { if (mounted) showError(context, e); }
    if (mounted) setState(() {});
  }
  @override
  void initState() { super.initState(); load(); }
  Future<void> add() async {
    if (drug.text.trim().isEmpty && ing.text.trim().isEmpty) return;
    try {
      await widget.api.addAllergy({'medication_name': drug.text.trim().isEmpty ? null : drug.text.trim(),
        'active_ingredient': ing.text.trim().isEmpty ? null : ing.text.trim(), 'symptoms': what.text.trim().isEmpty ? null : what.text.trim(),
        'verification_status': 'patient_reported'});
      drug.clear(); ing.clear(); what.clear();
      await load();
    } catch (e) { if (mounted) showError(context, e); }
  }
  @override
  Widget build(BuildContext c) {
    final s = widget.s;
    return Scaffold(
      appBar: AppBar(title: Text(s.t('Allergies and past reactions', 'الحساسية وردود الفعل السابقة'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(s.t('Add a medicine that caused a reaction. You can type just the name.', 'أضف دواء سبب لك رد فعل. يكفي كتابة الاسم.')),
        TextField(controller: drug, decoration: InputDecoration(labelText: s.t('Medicine name', 'اسم الدواء'))),
        TextField(controller: ing, decoration: InputDecoration(labelText: s.t('Active ingredient (if known)', 'المادة الفعالة (إن عرفتها)'))),
        TextField(controller: what, decoration: InputDecoration(labelText: s.t('What happened (optional)', 'ماذا حدث (اختياري)'))),
        const SizedBox(height: 8),
        BigButton(label: s.t('Add', 'إضافة'), icon: Icons.add, onTap: add),
        const Divider(),
        for (final a in allergies.whereType<Map>())
          Card(child: ListTile(title: Text('${a['medication_name'] ?? a['active_ingredient'] ?? ''}'), subtitle: Text('${a['symptoms'] ?? ''}'),
              trailing: IconButton(icon: const Icon(Icons.delete_outline), onPressed: () async { await widget.api.deleteAllergy(a['id'].toString()); load(); }))),
        Disclaimer(s.t('Records are patient-reported until a professional confirms them.', 'هذه السجلات من إفادتك حتى يؤكدها مختص.')),
      ]),
    );
  }
}
