// UNTESTED. Client for the MedSafe FastAPI backend (/api/v1). Contract: docs/api/openapi.json.
import 'dart:convert';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:image_picker/image_picker.dart' show XFile;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class ApiException implements Exception {
  ApiException(this.status, this.message);
  final int status;
  final String message;
  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({String? baseUrl}) : baseUrl = baseUrl ?? _defaultBase();
  final String baseUrl;
  // Web: same origin as the page (backend serves the app). Mobile: --dart-define=API_URL.
  static String _defaultBase() => const String.fromEnvironment('API_URL').isNotEmpty ? const String.fromEnvironment('API_URL') : (kIsWeb ? Uri.base.origin : 'http://10.0.2.2:8000');
  final _store = const FlutterSecureStorage();
  String? _access, _refresh;

  String get _v1 => '$baseUrl/api/v1';
  bool get signedIn => _access != null;

  Future<void> loadTokens() async {
    _access = await _store.read(key: 'access');
    _refresh = await _store.read(key: 'refresh');
  }

  Future<void> _save(Map<String, dynamic> t) async {
    _access = t['access_token'] as String?;
    _refresh = t['refresh_token'] as String?;
    await _store.write(key: 'access', value: _access);
    await _store.write(key: 'refresh', value: _refresh);
  }

  Future<void> signOut() async {
    try { await _send('POST', '/auth/logout', body: {'refresh_token': _refresh}); } catch (_) {}
    _access = _refresh = null;
    await _store.deleteAll();
  }

  Map<String, String> get _headers => {'Content-Type': 'application/json', if (_access != null) 'Authorization': 'Bearer $_access'};

  Future<dynamic> _send(String method, String path, {Object? body, Map<String, String>? query, bool retry = true}) async {
    final uri = Uri.parse('$_v1$path').replace(queryParameters: query);
    final req = http.Request(method, uri)..headers.addAll(_headers);
    if (body != null) req.body = jsonEncode(body);
    final res = await http.Response.fromStream(await req.send());
    if (res.statusCode == 401 && retry && _refresh != null && !path.startsWith('/auth/')) {
      final r = await http.post(Uri.parse('$_v1/auth/refresh'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'refresh_token': _refresh}));
      if (r.statusCode == 200) { await _save(jsonDecode(r.body)); return _send(method, path, body: body, query: query, retry: false); }
    }
    return _decode(res);
  }

  dynamic _decode(http.Response res) {
    final text = utf8.decode(res.bodyBytes);
    final data = text.isEmpty ? null : jsonDecode(text);
    if (res.statusCode >= 400) {
      // Backend error envelope: {"success": false, "error": {"code", "message"}} (FastAPI HTTPException may use "detail").
      String? msg;
      if (data is Map) {
        final e = data['error'];
        if (e is Map && e['message'] is String) msg = e['message'] as String;
        if (msg == null && data['detail'] is String) msg = data['detail'] as String;
      }
      throw ApiException(res.statusCode, msg ?? 'Request failed (${res.statusCode})');
    }
    return data;
  }

  Future<void> login(String email, String password) async =>
      _save(await _send('POST', '/auth/login', body: {'email': email, 'password': password}));
  Future<void> register(Map<String, dynamic> body) async => _send('POST', '/auth/register', body: body);

  Future<Map<String, dynamic>> profile() async => await _send('GET', '/patients/me');
  Future<void> saveProfile(Map<String, dynamic> b) async => _send('PUT', '/patients/me', body: b);
  Future<List<dynamic>> allergies() async => await _send('GET', '/patients/me/allergies');
  Future<void> addAllergy(Map<String, dynamic> b) async => _send('POST', '/patients/me/allergies', body: b);
  Future<void> deleteAllergy(String id) async => _send('DELETE', '/patients/me/allergies/$id');
  Future<List<dynamic>> myMedications() async => await _send('GET', '/patients/me/medications');
  Future<void> addMyMedication(Map<String, dynamic> b) async => _send('POST', '/patients/me/medications', body: b);
  Future<void> addReaction(Map<String, dynamic> b) async => _send('POST', '/patients/me/reactions', body: b);

  Future<Map<String, dynamic>> searchMedications(String q) async =>
      await _send('GET', '/medications/search', query: {'q': q, 'page_size': '20'});

  Future<Map<String, dynamic>> scan(XFile image) async {
    final req = http.MultipartRequest('POST', Uri.parse('$_v1/medications/scan'))
      ..headers['Authorization'] = 'Bearer $_access'
      ..files.add(http.MultipartFile.fromBytes('image', await image.readAsBytes(), filename: image.name.isEmpty ? 'scan.jpg' : image.name));
    return _decode(await http.Response.fromStream(await req.send()));
  }

  Future<void> confirmScan(String scanId, String medId) async =>
      _send('POST', '/medications/scan/confirm', body: {'scan_id': scanId, 'medication_id': medId});

  Future<Map<String, dynamic>> checkMedication(String medId) async =>
      await _send('POST', '/safety/check-medication', body: {'medication_id': medId, 'confirmed_by_patient': true});

  Future<Map<String, dynamic>> generateReport(String lang) async =>
      await _send('POST', '/reports/generate', body: {'language': lang});
  Future<List<dynamic>> reports() async => await _send('GET', '/reports');
  /// Authenticated PDF download (endpoint requires the bearer token, so a plain URL launch would 401).
  Future<List<int>> downloadReport(String id) async {
    final res = await http.get(Uri.parse('$_v1/reports/$id/download'), headers: {'Authorization': 'Bearer $_access'});
    if (res.statusCode >= 400) throw ApiException(res.statusCode, 'Download failed (${res.statusCode})');
    return res.bodyBytes;
  }
  Future<Map<String, dynamic>> medication(String id) async => await _send('GET', '/medications/$id');
  Future<List<dynamic>> reminders() async => await _send('GET', '/reminders');
}
