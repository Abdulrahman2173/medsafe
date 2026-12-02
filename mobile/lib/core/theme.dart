import 'package:flutter/material.dart';
ThemeData appTheme() => ThemeData(
      useMaterial3: true,
      colorSchemeSeed: const Color(0xFF14A8A0),
      textTheme: const TextTheme(bodyMedium: TextStyle(fontSize: 18), titleLarge: TextStyle(fontSize: 24, fontWeight: FontWeight.w700)),
      filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(56), textStyle: const TextStyle(fontSize: 20))),
    );
