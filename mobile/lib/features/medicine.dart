import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../core/api_client.dart';
import '../core/strings.dart';
import '../widgets/common.dart';

/// Search by name or photograph the box. A scan only SUGGESTS candidates; the patient must confirm identity
/// before any safety check runs. Blurry photos return no suggestion (backend rule).
class MedicineScreen extends StatefulWidget {
  const MedicineScreen({super.key, required this.api, required this.s});
  final ApiClient api; final S s;
  @override
  State<MedicineScreen> createState() => _MedState();
}

class _MedState extends State<MedicineScreen> {
  final q = TextEditingController();
  List<dynamic> items = [];
  String? scanId, note;
  bool busy = false;
  Future<void> search() async {
    if (q.text.trim().length < 2) return;
    setState(() => busy = true);
    try { items = (await widget.api.searchMedications(q.text.trim()))['items'] as List<dynamic>; }
    catch (e) { if (mounted) showError(context, e); }
    if (mounted) setState(() => busy = false);
  }
  Future<void> scan() async {
    final x = await ImagePicker().pickImage(source: kIsWeb ? ImageSource.gallery : ImageSource.camera, imageQuality: 90);
    if (x == null) return;
    setState(() => busy = true);
    try {
      final r = await widget.api.scan(x);
      scanId = r['scan_id']?.toString();
      // Real contract: candidates are flat {medication_id, name, strength, dosage_form, confidence, reasons, flags}.
      items = (r['candidates'] as List<dynamic>? ?? []).whereType<Map>().map((e) => {...e, 'id': e['medication_id']}).toList();
      note = items.isEmpty ? widget.s.t('Could not read the box clearly. Try a clearer photo or search by name.', 'لم أستطع قراءة العلبة بوضوح. جرب صورة أوضح أو ابحث بالاسم.') : null;
    } catch (e) { if (mounted) showError(context, e); }
    if (mounted) setState(() => busy = false);
  }
  Future<void> pick(Map cand) async {
    final s = widget.s;
    Map m = cand;
    try { m = await widget.api.medication(cand['id'].toString()); } catch (e) { if (mounted) showError(context, e); return; }
    final ok = await showDialog<bool>(context: context, builder: (c) => AlertDialog(
      title: Text(s.t('Is this your medicine?', 'هل هذا هو دواؤك؟')),
      content: Text('${m['name']}\n${m['name_ar'] ?? ''}\n${s.t('Active ingredients', 'المادة الفعالة')}: ${(m['active_ingredients'] as List? ?? []).join(', ')}'),
      actions: [TextButton(onPressed: () => Navigator.pop(c, false), child: Text(s.t('No', 'لا'))), FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(s.t('Yes, check', 'نعم، افحص')))]));
    if (ok != true) return;
    try {
      if (scanId != null) await widget.api.confirmScan(scanId!, m['id'].toString());
      final res = await widget.api.checkMedication(m['id'].toString());
      if (!mounted) return;
      Navigator.push(context, MaterialPageRoute(builder: (_) => Directionality(textDirection: s.ar ? TextDirection.rtl : TextDirection.ltr, child: ResultScreen(result: res, s: s))));
    } catch (e) { if (mounted) showError(context, e); }
  }
  @override
  Widget build(BuildContext c) {
    final s = widget.s;
    return Scaffold(
      appBar: AppBar(title: Text(s.t('Check a medicine', 'افحص دواء'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        BigButton(label: kIsWeb ? s.t('Upload a photo of the box', 'ارفع صورة العلبة') : s.t('Photograph the box', 'صوّر العلبة'), icon: Icons.camera_alt, onTap: busy ? null : scan),
        const SizedBox(height: 12),
        TextField(controller: q, onSubmitted: (_) => search(), decoration: InputDecoration(labelText: s.t('Medicine name or barcode', 'اسم الدواء أو الباركود'), suffixIcon: IconButton(icon: const Icon(Icons.search), onPressed: search))),
        if (busy) const LinearProgressIndicator(),
        if (note != null) Disclaimer(note!),
        for (final m in items.whereType<Map>())
          Card(child: ListTile(title: Text('${m['name']}'), subtitle: Text('${m['name_ar'] ?? ''}\n${(m['active_ingredients'] as List? ?? []).join(', ')}'), isThreeLine: true, onTap: () => pick(m))),
        Disclaimer(s.disclaimer),
      ]),
    );
  }
}

class ResultScreen extends StatelessWidget {
  const ResultScreen({super.key, required this.result, required this.s});
  final Map<String, dynamic> result; final S s;
  @override
  Widget build(BuildContext c) {
    final allergy = (result['allergy'] ?? {}) as Map, inter = (result['interactions'] ?? {}) as Map;
    final med = (result['medication'] ?? {}) as Map;
    String msg(Map m) => (s.ar ? m['message_ar'] : m['message_en'])?.toString() ?? '';
    return Scaffold(
      appBar: AppBar(title: Text(s.t('Result', 'النتيجة'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text('${med['name'] ?? ''}', style: Theme.of(c).textTheme.titleLarge),
        const SizedBox(height: 8),
        Card(child: ListTile(leading: const Icon(Icons.shield_outlined), title: Text(s.t('Allergies', 'الحساسية')), subtitle: Text('${s.level(allergy['overall_level']?.toString())}\n${((allergy['alerts'] as List?) ?? []).map((a) => '• ${(a as Map)['message']}').join('\n')}'))),
        Card(child: ListTile(leading: const Icon(Icons.compare_arrows), title: Text(s.t('Interactions', 'التداخلات الدوائية')), subtitle: Text('${s.level(inter['overall_level']?.toString())}\n${msg(inter)}'))),
        if ((inter['dataset']) != null) Text('${s.t('Source', 'المصدر')}: ${inter['dataset']}'),
        if (result['emergency_guidance'] != null) Disclaimer('${result['emergency_guidance']}'),
        Disclaimer(s.ar ? '${result['disclaimer_ar']}' : '${result['disclaimer_en']}'),
        Text(s.t('Always confirm with a pharmacist or doctor.', 'أكد دائما مع الصيدلي أو الطبيب.')),
      ]),
    );
  }
}
