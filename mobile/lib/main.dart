// UNTESTED SOURCE. Never compiled or run: no Flutter SDK was available when this was written.
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'core/api_client.dart';
import 'core/strings.dart';
import 'core/theme.dart';
import 'features/auth.dart';
import 'features/home.dart';

void main() => runApp(const MedSafeApp());

class MedSafeApp extends StatefulWidget {
  const MedSafeApp({super.key});
  @override
  State<MedSafeApp> createState() => _State();
}

class _State extends State<MedSafeApp> {
  final api = ApiClient();
  bool ar = true, ready = false;
  @override
  void initState() {
    super.initState();
    api.loadTokens().then((_) => setState(() => ready = true));
  }
  @override
  Widget build(BuildContext c) {
    final s = S(ar);
    return MaterialApp(
      title: 'MedSafe Access',
      theme: appTheme(),
      locale: Locale(ar ? 'ar' : 'en'),
      localizationsDelegates: const [GlobalMaterialLocalizations.delegate, GlobalWidgetsLocalizations.delegate, GlobalCupertinoLocalizations.delegate],
      supportedLocales: const [Locale('ar'), Locale('en')],
      builder: (ctx, child) => Directionality(textDirection: ar ? TextDirection.rtl : TextDirection.ltr, child: child!),
      home: !ready
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : api.signedIn
              ? HomeScreen(api: api, s: s, onToggleLang: () => setState(() => ar = !ar), onSignedOut: () => setState(() {}))
              : AuthScreen(api: api, s: s, onToggleLang: () => setState(() => ar = !ar), onSignedIn: () => setState(() {})),
    );
  }
}
