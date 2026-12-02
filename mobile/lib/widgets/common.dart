import 'package:flutter/material.dart';
class BigButton extends StatelessWidget {
  const BigButton({super.key, required this.label, required this.icon, required this.onTap});
  final String label; final IconData icon; final VoidCallback? onTap;
  @override
  Widget build(BuildContext c) => FilledButton.icon(onPressed: onTap, icon: Icon(icon, size: 28), label: Text(label));
}
class Disclaimer extends StatelessWidget {
  const Disclaimer(this.text, {super.key});
  final String text;
  @override
  Widget build(BuildContext c) => Container(
      padding: const EdgeInsets.all(12), margin: const EdgeInsets.symmetric(vertical: 8),
      decoration: BoxDecoration(color: Colors.amber.shade50, borderRadius: BorderRadius.circular(12), border: Border.all(color: Colors.amber.shade700)),
      child: Text(text));
}
void showError(BuildContext c, Object e) =>
    ScaffoldMessenger.of(c).showSnackBar(SnackBar(content: Text(e.toString())));
