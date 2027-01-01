import 'package:flutter/material.dart';

// =============================================================================
// PTC1 Design System — Table 3.67 WCAG AA Palette
// Primary: #C2410C | Secondary: #237032 | Bg: #FFF8F3 | Text: #212529
// Warning: #F08C00 | Error: #C92A2A
// =============================================================================

// Primary Accent — Warm Culinary Orange (#C2410C, WCAG AA >= 4.5:1 with white text)
const Color kPrimary = Color(0xFFC2410C);
const Color kPrimaryDark = Color(0xFF9A3412);
const Color kPrimaryLight = Color(0xFFEA580C);
const Color kPrimarySoft = Color(0xFFFFEDD5);
const Color kSecondary = Color(0xFF237032);
const Color kWarning = Color(0xFFF08C00);
const Color kError = Color(0xFFC92A2A);

// Button Semantic Tokens (WCAG AA compliant)
const Color kBtnPrimaryBg = Color(0xFFC2410C);
const Color kBtnPrimaryFg = Color(0xFFFFFFFF);
const Color kBtnSecondaryBg = Color(0xFFFFEDD5);
const Color kBtnSecondaryBorder = Color(0xFFFDBA74);
const Color kBtnSecondaryFg = Color(0xFF212529);
const Color kBtnDisabledBg = Color(0xFFF3E7DF);
const Color kBtnDisabledFg = Color(0xFF8E8B84);

// Tương thích ngược với các biến cũ trên toàn bộ app
const Color kPrimaryTeal = kPrimary;
const Color kPrimaryTealDark = kPrimaryDark;
const Color kPrimaryTealLight = kPrimaryLight;
const Color kTealMintBg = kPrimarySoft;
const Color kTealSoftBg = Color(0xFFEAF6EC);
const Color kTealAccentBorder = Color(0xFFBBDFC2);

// Backgrounds & Surfaces — Warm Cream (#FFF8F3) & Pure White
const Color kScaffoldBg = Color(0xFFFFF8F3);
const Color kSurfaceWhite = Color(0xFFFFFFFF);
const Color kSurfaceMuted = Color(0xFFF7ECE4);
const Color kBorderColor = Color(0xFFEBD8CC);
const Color kBorderSubtle = Color(0xFFF3E5DC);
const Color kBorderStrong = Color(0xFFD9BFB0);

// Typography colors — WCAG AA/AAA on #FFF8F3
const Color kTextDark = Color(0xFF212529);
const Color kTextTitle = Color(0xFF212529);
const Color kTextBody = Color(0xFF212529);
const Color kTextSecondary = Color(0xFF495057);
const Color kTextMuted = Color(0xFF6C757D);
const Color kTextSub = kTextSecondary;

// Semantic Badges & Accents
const Color kStarYellow = Color(0xFFF08C00);
const Color kAmberGold = Color(0xFFF08C00);
const Color kAmberSoftBg = Color(0xFFFFF4E0);
const Color kPriceTagText = Color(0xFF9A3412);
const Color kPriceTagBorder = Color(0xFFFDBA74);
const Color kBestSellerBorder = Color(0xFFF08C00);
const Color kBestSellerGlow = Color(0x40F08C00);
const Color kBadgeRed = Color(0xFFC92A2A);
const Color kTerracotta = Color(0xFFC2410C);
const Color kBadgeGreen = Color(0xFF237032);
const Color kBadgeGreenSoftBg = Color(0xFFEAF6EC);
const Color kBadgeGreenBorder = Color(0xFFBBDFC2);
const Color kBadgeBlue = Color(0xFF0369A1);
const Color kSunYellow = Color(0xFFF08C00);

// Aliases tương thích ngược với code cũ
const Color kPrimaryGreen = kSecondary;
const Color kLightGreen = Color(0xFFEAF6EC);
const Color kSuperLightGreen = kTealSoftBg;
const Color kForestGreen = Color(0xFF1B5727);
const Color kLimeGreen = Color(0xFF237032);
const Color kWarmCreamBg = Color(0xFFFFF8F3);
const Color kLightMint = kPrimarySoft;
const Color kFlameBg = Color(0xFFFFF4E0);

// Nutrition Macro colors (Dinh dưỡng Đạm - Đường - Béo)
const Color kMacroProtein = Color(0xFF0F766E);
const Color kMacroCarbs = Color(0xFFC88A2E);
const Color kMacroFat = Color(0xFFD97706);
const Color kMacroCalo = Color(0xFFBE123C);

// BMI Category colors (WHO / Tiêu chuẩn thể chất Châu Á)
const Color kBmiUnderweight = Color(0xFF0284C7); // Sky (< 18.5)
const Color kBmiNormal = Color(0xFF0F5C56);      // Deep Teal (18.5 - 22.9)
const Color kBmiOverweight = Color(0xFFC88A2E);  // Warm Amber (23.0 - 24.9)
const Color kBmiObese = Color(0xFFB91C1C);       // Crimson (>= 25.0)

// Design System Standard Radii
const double kRadiusSmall = 10.0;
const double kRadiusMedium = 16.0;
const double kRadiusLarge = 20.0;

// Ultra-soft Editorial Ambient Shadows
final List<BoxShadow> kCardShadow = [
  BoxShadow(
    color: const Color(0xFF18181B).withValues(alpha: 0.045),
    blurRadius: 16,
    offset: const Offset(0, 4),
  ),
  BoxShadow(
    color: const Color(0xFF18181B).withValues(alpha: 0.02),
    blurRadius: 4,
    offset: const Offset(0, 1),
  ),
];

final List<BoxShadow> kElevatedShadow = [
  BoxShadow(
    color: const Color(0xFF18181B).withValues(alpha: 0.08),
    blurRadius: 24,
    offset: const Offset(0, 8),
  ),
  BoxShadow(
    color: const Color(0xFF18181B).withValues(alpha: 0.03),
    blurRadius: 6,
    offset: const Offset(0, 2),
  ),
];

// Atmospheric Weather Card Gradients & Scrim (WCAG-compliant contrast for white text)
const List<Color> kWeatherSunnyColors = [
  Color(0xFF539FE0),
  Color(0xFF7BB7DF),
  Color(0xFFD8A86E),
];
const List<Color> kWeatherRainColors = [
  Color(0xFF5682AB),
  Color(0xFF3A6087),
  Color(0xFF274363),
];
const List<Color> kWeatherCloudyColors = [
  Color(0xFF7AA2C4),
  Color(0xFF5E81A1),
  Color(0xFF425F7B),
];
const List<Color> kWeatherStormColors = [
  Color(0xFF565F8C),
  Color(0xFF3B416B),
  Color(0xFF252A4C),
];
const List<Color> kWeatherClearNightColors = [
  Color(0xFF0B1630),
  Color(0xFF1B2A52),
  Color(0xFF2E4374),
];
const List<Color> kWeatherCloudyNightColors = [
  Color(0xFF151C2C),
  Color(0xFF283247),
  Color(0xFF3F4B63),
];
const List<Color> kWeatherRainNightColors = [
  Color(0xFF0D1824),
  Color(0xFF1B2D40),
  Color(0xFF2D4358),
];
const List<Color> kWeatherStormNightColors = [
  Color(0xFF0E0B1E),
  Color(0xFF201A3A),
  Color(0xFF342C54),
];
const Color kWeatherScrimLeft = Color(0x520B1726);
const Color kWeatherScrimMid = Color(0x220B1726);
const Color kWeatherScrimBottom = Color(0x240B1726);
const Color kWeatherScrimClear = Color(0x000B1726);

// Auth CTA (Login / Register) — Warm Culinary Orange (Table 3.67)
const Color kAuthCtaLight = Color(0xFFEA580C);
const Color kAuthCtaDark = Color(0xFFC2410C);
const Color kAuthCtaTealLight = kAuthCtaLight;
const Color kAuthCtaTeal = kAuthCtaDark;
const LinearGradient kAuthCtaGradient = LinearGradient(
  colors: [kAuthCtaLight, kAuthCtaDark],
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
);
final List<BoxShadow> kAuthCtaShadow = [
  BoxShadow(
    color: const Color(0xFFC2410C).withValues(alpha: 0.22),
    blurRadius: 14,
    offset: const Offset(0, 4),
  ),
];
