import 'package:flutter/material.dart';

// Bảng màu giao diện chuẩn thiết kế Teal Foodie (Primary: #0E6A69)
const Color kPrimary = Color(0xFF0E6A69);
const Color kPrimaryDark = Color(0xFF09504F);
const Color kPrimaryLight = Color(0xFF138A88);
const Color kPrimarySoft = Color(0xFFE8F6F4);

// Tương thích với các biến cũ
const Color kPrimaryTeal = kPrimary;
const Color kPrimaryTealDark = kPrimaryDark;
const Color kPrimaryTealLight = kPrimaryLight;
const Color kTealMintBg = kPrimarySoft;
const Color kTealSoftBg = Color(0xFFF2F9F9);
const Color kTealAccentBorder = Color(0xFFD6ECE8);

// Backgrounds & Surface
const Color kScaffoldBg = Color(0xFFF7FAFA);
const Color kSurfaceWhite = Color(0xFFFFFFFF);
const Color kBorderColor = Color(0xFFE2EBE9);
const Color kBorderSubtle = Color(0xFFEDF3F2);

// Typography colors - Chuẩn contrast >= 4.5:1
const Color kTextDark = Color(0xFF0F2423);
const Color kTextTitle = Color(0xFF0F2423);
const Color kTextBody = Color(0xFF2D3E3D);
const Color kTextSecondary = Color(0xFF475569); // Slate-600 contrast 5.6:1 trên nền trắng
const Color kTextMuted = kTextSecondary;
const Color kTextSub = kTextSecondary;

// Badges & Accents - Giữ nguyên màu semantic
const Color kStarYellow = Color(0xFFF59E0B);
const Color kBadgeRed = Color(0xFFEF4444);
const Color kBadgeGreen = Color(0xFF10B981);
const Color kBadgeBlue = Color(0xFF0EA5E9);
const Color kSunYellow = Color(0xFFFFB800);

// Aliases tương thích ngược với code cũ
const Color kPrimaryGreen = kPrimary;
const Color kLightGreen = kPrimarySoft;
const Color kSuperLightGreen = kTealSoftBg;
const Color kForestGreen = kPrimaryDark;
const Color kLimeGreen = Color(0xFF8CE32C);
const Color kWarmCreamBg = Color(0xFFFBF9F4);
const Color kLightMint = kPrimarySoft;
const Color kFlameBg = Color(0xFFFFF1E8);

// Nutrition Macro colors (Dinh dưỡng Đạm - Đường - Béo)
const Color kMacroProtein = Color(0xFF10B981); // Emerald Green
const Color kMacroCarbs = Color(0xFFF59E0B);   // Warm Amber
const Color kMacroFat = Color(0xFFF97316);     // Vivid Orange
const Color kMacroCalo = Color(0xFFE11D48);    // Rose Red

// BMI Category colors (WHO / Tiêu chuẩn thể chất Châu Á)
const Color kBmiUnderweight = Color(0xFF38BDF8); // Sky Blue (< 18.5)
const Color kBmiNormal = Color(0xFF10B981);      // Emerald Green (18.5 - 22.9)
const Color kBmiOverweight = Color(0xFFF59E0B);  // Amber (23.0 - 24.9)
const Color kBmiObese = Color(0xFFEF4444);       // Red (>= 25.0)

// Design System Standard Radii
const double kRadiusSmall = 10.0;
const double kRadiusMedium = 16.0;
const double kRadiusLarge = 24.0;

// Modern Soft Shadows (thay thế bóng đen thô)
final List<BoxShadow> kCardShadow = [
  BoxShadow(
    color: const Color(0xFF0F2423).withValues(alpha: 0.04),
    blurRadius: 12,
    offset: const Offset(0, 3),
  ),
];

final List<BoxShadow> kElevatedShadow = [
  BoxShadow(
    color: const Color(0xFF0F2423).withValues(alpha: 0.07),
    blurRadius: 16,
    offset: const Offset(0, 6),
  ),
];
