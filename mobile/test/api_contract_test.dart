import 'package:flutter_test/flutter_test.dart';
import 'package:medsafe_access/core/strings.dart';
void main() {
  test('never says safe; unknown is could-not-be-verified (AR too)', () {
    expect(S(true).level(null), 'لم يتم التحقق');
    expect(S(false).level('review_required').toLowerCase().contains('safe'), false);
  });
}
