import 'package:flutter/material.dart';

// =============================================================================
// PTC1 Design System — Modern Editorial Culinary
// Tham chiếu: Airbnb, Michelin Guide, Beli, Apple Maps, Apple Health
// =============================================================================

// Primary Accent — Obsidian Deep Pine (mực than ánh lục thẫm, tiết chế, sang trọng Michelin)
const Color kPrimary = Color(0xFF111816);
const Color kPrimaryDark = Color(0xFF090E0C);
const Color kPrimaryLight = Color(0xFF1C2723);
const Color kPrimarySoft = Color(0xFFF3F0EA);

// Button Semantic Tokens (Chuẩn WCAG AAA 17.4:1)
const Color kBtnPrimaryBg = Color(0xFF111816);
const Color kBtnPrimaryFg = Color(0xFFFFFFFF);
const Color kBtnSecondaryBg = Color(0xFFF3F0EA);
const Color kBtnSecondaryBorder = Color(0xFFDFDBD2);
const Color kBtnSecondaryFg = Color(0xFF18181B);
const Color kBtnDisabledBg = Color(0xFFEFECE6);
const Color kBtnDisabledFg = Color(0xFF8E8B84);

// Tương thích ngược với các biến cũ trên toàn bộ app
const Color kPrimaryTeal = kPrimary;
const Color kPrimaryTealDark = kPrimaryDark;
const Color kPrimaryTealLight = kPrimaryLight;
const Color kTealMintBg = kPrimarySoft;
const Color kTealSoftBg = Color(0xFFF0F6F5);
const Color kTealAccentBorder = Color(0xFFD5E6E3);

// Backgrounds & Surfaces — Warm Alabaster & Pure White
const Color kScaffoldBg = Color(0xFFFAFAF8);
const Color kSurfaceWhite = Color(0xFFFFFFFF);
const Color kSurfaceMuted = Color(0xFFF3F1EC);
const Color kBorderColor = Color(0xFFEFECE6);
const Color kBorderSubtle = Color(0xFFF2EFEA);
const Color kBorderStrong = Color(0xFFDDD8CE);

// Typography colors — Chuẩn WCAG AAA contrast >= 7:1 trên nền ngà #FAFAF8
const Color kTextDark = Color(0xFF18181B);
const Color kTextTitle = Color(0xFF18181B);
const Color kTextBody = Color(0xFF27272A);
const Color kTextSecondary = Color(0xFF374151); // Nâng độ đậm từ #6B7280 lên #374151 (Slate-700) sắc nét, chống mờ nhạt
const Color kTextMuted = Color(0xFF4B5563); // Nâng từ #6B7280 lên #4B5563 (Slate-600)
const Color kTextSub = kTextSecondary;

// Semantic Badges & Editorial Accents
const Color kStarYellow = Color(0xFFC88A2E); // Warm Amber Gold
const Color kAmberGold = Color(0xFFC88A2E);
const Color kAmberSoftBg = Color(0xFFFAF3E6);
/// Nhãn giá "price tag" trên thẻ món (`REQ-122`, `DEC-015` vàng đồng trầm, tương phản ≥ 4.5:1 trên `kAmberSoftBg`).
const Color kPriceTagText = Color(0xFF8A6420);
const Color kPriceTagBorder = Color(0xFFEADBC0);
/// Viền sáng nổi bật & ánh glow cho thẻ món Best Seller (`REQ-124`, `DEC-047`).
const Color kBestSellerBorder = Color(0xFFF59E0B);
const Color kBestSellerGlow = Color(0x40F59E0B);
const Color kBadgeRed = Color(0xFFB91C1C); // Refined Crimson / Terracotta
const Color kTerracotta = Color(0xFFB44C3E);
const Color kBadgeGreen = Color(0xFF15803D);
const Color kBadgeGreenSoftBg = Color(0xFFF0FDF4);
const Color kBadgeGreenBorder = Color(0xFFBBF7D0);
const Color kBadgeBlue = Color(0xFF0369A1);
const Color kSunYellow = Color(0xFFD99B26);

// Aliases tương thích ngược với code cũ
const Color kPrimaryGreen = kPrimary;
const Color kLightGreen = kPrimarySoft;
const Color kSuperLightGreen = kTealSoftBg;
const Color kForestGreen = kPrimaryDark;
const Color kLimeGreen = Color(0xFF65A30D);
const Color kWarmCreamBg = Color(0xFFFAFAF8);
const Color kLightMint = kPrimarySoft;
const Color kFlameBg = Color(0xFFFAF1E6);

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

// Auth CTA (Login / Register) — Obsidian Deep Pine
const Color kAuthCtaLight = Color(0xFF1C2723);
const Color kAuthCtaDark = Color(0xFF111816);
const Color kAuthCtaTealLight = kAuthCtaLight;
const Color kAuthCtaTeal = kAuthCtaDark;
const LinearGradient kAuthCtaGradient = LinearGradient(
  colors: [kAuthCtaLight, kAuthCtaDark],
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
);
final List<BoxShadow> kAuthCtaShadow = [
  BoxShadow(
    color: const Color(0xFF111816).withValues(alpha: 0.16),
    blurRadius: 14,
    offset: const Offset(0, 4),
  ),
];
