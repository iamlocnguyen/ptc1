import 'package:flutter/material.dart';
import 'app_colors.dart';

/// Unified typography tokens and normalization boundary for PTC1 Mobile.
/// Keeps a single bundled font family ([kAppFontFamily]) with comfortable
/// Vietnamese diacritic readability, capped font weights, and safe scale steps.
const String kAppFontFamily = 'BeVietnamPro';

const double kFontCaption = 12.0;
const double kFontLabel = 13.0;
const double kFontBodySmall = 14.0;
const double kFontBody = 15.0;
const double kFontTitleSmall = 16.0;
const double kFontTitle = 18.0;
const double kFontHeadline = 22.0;
const double kFontDisplay = 26.0;
const double kFontHero = 32.0;

const List<double> kFontScaleSteps = [
  kFontCaption,
  kFontLabel,
  kFontBodySmall,
  kFontBody,
  kFontTitleSmall,
  kFontTitle,
  kFontHeadline,
  kFontDisplay,
  kFontHero,
];

/// Snaps arbitrary/fractional font sizes onto the readable scale with a 12px floor.
double normalizeFontSize(double? fontSize) {
  if (fontSize == null) return kFontBody;
  if (fontSize.isNaN || fontSize.isInfinite || fontSize <= 0) {
    return kFontCaption;
  }
  if (fontSize < kFontCaption) return kFontCaption;
  if (fontSize > kFontHero) return fontSize;

  var best = kFontScaleSteps.first;
  var bestDistance = (best - fontSize).abs();
  for (final step in kFontScaleSteps.skip(1)) {
    final distance = (step - fontSize).abs();
    // Tie-break upward (e.g. 12.5 -> 13.0) so mid-points stay crisp and legible.
    if (distance <= bestDistance) {
      best = step;
      bestDistance = distance;
    }
  }
  return best;
}

/// Caps heavy weights (w800/w900) to w700 to match bundled BeVietnamPro faces.
FontWeight normalizeFontWeight(FontWeight? fontWeight) {
  if (fontWeight == null) return FontWeight.w400;
  if (fontWeight.value >= 800) return FontWeight.w700;
  return fontWeight;
}

/// Removes negative tracking on body/caption sizes so Vietnamese marks do not crowd.
double? normalizeLetterSpacing(double? letterSpacing, double resolvedSize) {
  if (letterSpacing == null) return null;
  if (letterSpacing.isNaN || letterSpacing.isInfinite) return 0.0;
  if (letterSpacing < 0 && resolvedSize < kFontTitle) return 0.0;
  return letterSpacing;
}

/// Default line height that gives breathing room to stacked Vietnamese accents.
double defaultLineHeightForSize(double resolvedSize) {
  return resolvedSize <= kFontTitleSmall ? 1.45 : 1.3;
}

/// Central text style helper replacing runtime font fetches across Mobile UI.
TextStyle appFont({
  TextStyle? textStyle,
  Color? color,
  Color? backgroundColor,
  double? fontSize,
  FontWeight? fontWeight,
  FontStyle? fontStyle,
  double? letterSpacing,
  double? wordSpacing,
  TextBaseline? textBaseline,
  double? height,
  Locale? locale,
  Paint? foreground,
  Paint? background,
  List<Shadow>? shadows,
  List<FontFeature>? fontFeatures,
  TextDecoration? decoration,
  Color? decorationColor,
  TextDecorationStyle? decorationStyle,
  double? decorationThickness,
}) {
  final resolvedSize = normalizeFontSize(fontSize ?? textStyle?.fontSize);
  final resolvedWeight = normalizeFontWeight(fontWeight ?? textStyle?.fontWeight);
  final resolvedLetterSpacing = normalizeLetterSpacing(
    letterSpacing ?? textStyle?.letterSpacing,
    resolvedSize,
  );
  final resolvedHeight =
      height ?? textStyle?.height ?? defaultLineHeightForSize(resolvedSize);

  return (textStyle ?? const TextStyle()).copyWith(
    fontFamily: kAppFontFamily,
    color: color,
    backgroundColor: backgroundColor,
    fontSize: resolvedSize,
    fontWeight: resolvedWeight,
    fontStyle: fontStyle,
    letterSpacing: resolvedLetterSpacing,
    wordSpacing: wordSpacing,
    textBaseline: textBaseline,
    height: resolvedHeight,
    locale: locale,
    foreground: foreground,
    background: background,
    shadows: shadows,
    fontFeatures: fontFeatures,
    decoration: decoration,
    decorationColor: decorationColor,
    decorationStyle: decorationStyle,
    decorationThickness: decorationThickness,
  );
}

/// ThemeData [TextTheme] tuned for mobile Vietnamese readability.
TextTheme buildAppTextTheme() {
  return const TextTheme(
    displayLarge: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontHero,
      fontWeight: FontWeight.w700,
      height: 1.25,
      letterSpacing: -0.3,
      color: kTextDark,
    ),
    displayMedium: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontDisplay,
      fontWeight: FontWeight.w700,
      height: 1.25,
      letterSpacing: -0.2,
      color: kTextDark,
    ),
    displaySmall: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontHeadline,
      fontWeight: FontWeight.w700,
      height: 1.3,
      letterSpacing: -0.2,
      color: kTextDark,
    ),
    headlineLarge: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontHeadline,
      fontWeight: FontWeight.w700,
      height: 1.3,
      letterSpacing: -0.2,
      color: kTextDark,
    ),
    headlineMedium: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontTitle,
      fontWeight: FontWeight.w700,
      height: 1.3,
      color: kTextDark,
    ),
    headlineSmall: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontTitle,
      fontWeight: FontWeight.w600,
      height: 1.35,
      color: kTextDark,
    ),
    titleLarge: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontTitle,
      fontWeight: FontWeight.w600,
      height: 1.35,
      color: kTextDark,
    ),
    titleMedium: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontTitleSmall,
      fontWeight: FontWeight.w600,
      height: 1.4,
      color: kTextDark,
    ),
    titleSmall: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontBodySmall,
      fontWeight: FontWeight.w600,
      height: 1.4,
      color: kTextDark,
    ),
    bodyLarge: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontTitleSmall,
      fontWeight: FontWeight.w400,
      height: 1.45,
      color: kTextBody,
    ),
    bodyMedium: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontBody,
      fontWeight: FontWeight.w400,
      height: 1.45,
      color: kTextBody,
    ),
    bodySmall: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontLabel,
      fontWeight: FontWeight.w400,
      height: 1.45,
      color: kTextSecondary,
    ),
    labelLarge: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontBody,
      fontWeight: FontWeight.w600,
      height: 1.35,
      color: kTextDark,
    ),
    labelMedium: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontLabel,
      fontWeight: FontWeight.w500,
      height: 1.35,
      color: kTextSecondary,
    ),
    labelSmall: TextStyle(
      fontFamily: kAppFontFamily,
      fontSize: kFontCaption,
      fontWeight: FontWeight.w500,
      height: 1.35,
      color: kTextSecondary,
    ),
  );
}
