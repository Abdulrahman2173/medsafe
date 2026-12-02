# MedSafe Access: Flutter patient app (analyze clean of errors, unit test passes, Android DEBUG APK builds; never run on a device or emulator)
Written without a Flutter SDK. Expect compile errors and fix them on first build.
```
flutter create . --platforms=android,ios   # generates android/ and ios/ folders
flutter pub get
flutter run --dart-define=API_URL=http://10.0.2.2:8000   # Android emulator -> host API
```
Android: add `<uses-permission android:name="android.permission.CAMERA"/>` and `INTERNET`. iOS: add NSCameraUsageDescription (needs a Mac + Xcode + signing).
Screens: sign in/register with health-data consent, home, medicine search or camera scan (patient must confirm identity), result (allergy and interaction levels with messages and sources, never "safe"), allergies/past reactions, doctor PDF report. Arabic default with RTL, English toggle.
Known gaps: PDF download opens a URL that needs the bearer token (fetch bytes instead); reminders, reaction questionnaire and report sharing screens are not built; no offline mode; no tests run.
