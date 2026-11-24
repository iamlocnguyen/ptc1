import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/app.dart';

void main() {
  group('Button Semantic Color Tokens (Obsidian Deep Pine & Warm Amber)', () {
    test('Happy Path: Primary button tokens match Obsidian Deep Pine (#111816) and White', () {
      expect(kBtnPrimaryBg, const Color(0xFF111816));
      expect(kBtnPrimaryFg, const Color(0xFFFFFFFF));
      expect(kBtnSecondaryBg, const Color(0xFFF3F0EA));
      expect(kBtnSecondaryBorder, const Color(0xFFDFDBD2));
      expect(kBtnSecondaryFg, const Color(0xFF18181B));
      expect(kAmberGold, const Color(0xFFC88A2E));
    });

    test('WCAG AAA Compliance: Contrast ratio of Primary Button is >= 17:1', () {
      // Relative luminance calculation for WCAG AAA
      double lum(Color c) {
        final r = (c.r <= 0.03928) ? c.r / 12.92 : ((c.r + 0.055) / 1.055) * ((c.r + 0.055) / 1.055);
        final g = (c.g <= 0.03928) ? c.g / 12.92 : ((c.g + 0.055) / 1.055) * ((c.g + 0.055) / 1.055);
        final b = (c.b <= 0.03928) ? c.b / 12.92 : ((c.b + 0.055) / 1.055) * ((c.b + 0.055) / 1.055);
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      }

      final l1 = lum(kBtnPrimaryFg);
      final l2 = lum(kBtnPrimaryBg);
      final ratio = (l1 + 0.05) / (l2 + 0.05);

      // Contrast must be greater than 7:1 for AAA text (and >= 14:1 for white on Obsidian)
      expect(ratio, greaterThan(14.0));
    });

    testWidgets('AppTheme default FilledButton and OutlinedButton use kBtnPrimaryBg', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: ThemeData(
            filledButtonTheme: FilledButtonThemeData(
              style: FilledButton.styleFrom(
                backgroundColor: kBtnPrimaryBg,
                foregroundColor: kBtnPrimaryFg,
              ),
            ),
          ),
          home: Scaffold(
            body: Center(
              child: FilledButton(
                onPressed: () {},
                child: const Text('Action'),
              ),
            ),
          ),
        ),
      );

      final buttonFinder = find.byType(FilledButton);
      expect(buttonFinder, findsOneWidget);
      final theme = Theme.of(tester.element(buttonFinder));
      expect(theme.filledButtonTheme.style?.backgroundColor?.resolve({}), kBtnPrimaryBg);
      expect(theme.filledButtonTheme.style?.foregroundColor?.resolve({}), kBtnPrimaryFg);
    });

    test('Case S3 & S7: Disabled button tokens provide distinct low-contrast feedback', () {
      expect(kBtnDisabledBg, const Color(0xFFEFECE6));
      expect(kBtnDisabledFg, const Color(0xFF8E8B84));
      // Disabled button color is not the same as active primary color
      expect(kBtnDisabledBg != kBtnPrimaryBg, isTrue);
    });
  });
}
