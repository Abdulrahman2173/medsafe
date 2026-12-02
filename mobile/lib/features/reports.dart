import 'package:flutter/material.dart';
import '../core/save_file.dart';
import '../core/api_client.dart';
import '../core/strings.dart';
import '../widgets/common.dart';

class ReportsScreen extends StatefulWidget {
  const ReportsScreen({super.key, required this.api, required this.s});
  final ApiClient api; final S s;
  @override
  State<ReportsScreen> createState() => _RepState();
}

class _RepState extends State<ReportsScreen> {
  List<dynamic> reports = [];
  Future<void> load() async {
    try { reports = await widget.api.reports(); } catch (e) { if (mounted) showError(context, e); }
    if (mounted) setState(() {});
  }
  @override
  void initState() { super.initState(); load(); }
  Future<void> gen() async {
    try { await widget.api.generateReport(widget.s.ar ? 'ar' : 'en'); await load(); } catch (e) { if (mounted) showError(context, e); }
  }
  Future<void> open(String id) async {
    try {
      final bytes = await widget.api.downloadReport(id);
      await savePdf(bytes, 'medsafe-report-$id.pdf');
    } catch (e) { if (mounted) showError(context, e); }
  }
  @override
  Widget build(BuildContext c) {
    final s = widget.s;
    return Scaffold(
      appBar: AppBar(title: Text(s.t('Doctor report', 'تقرير للطبيب'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        BigButton(label: s.t('Create new report', 'إنشاء تقرير جديد'), icon: Icons.note_add, onTap: gen),
        for (final r in reports.whereType<Map>())
          Card(child: ListTile(title: Text('${r['created_at'] ?? r['id']}'), trailing: const Icon(Icons.open_in_new),
              onTap: () => open(r['id'].toString()))),
        Disclaimer(s.t('Reports list patient-reported information and the sources used. They are not a diagnosis.', 'التقارير تعرض معلومات من إفادتك والمصادر المستخدمة وليست تشخيصا.')),
      ]),
    );
  }
}
