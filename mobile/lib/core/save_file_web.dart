import 'dart:js_interop';
import 'dart:typed_data';
import 'package:web/web.dart' as web;
Future<void> savePdf(List<int> bytes, String name) async {
  final blob = web.Blob([Uint8List.fromList(bytes).toJS].toJS, web.BlobPropertyBag(type: 'application/pdf'));
  final url = web.URL.createObjectURL(blob);
  final a = web.HTMLAnchorElement()..href = url..download = name;
  a.click();
  web.URL.revokeObjectURL(url);
}
