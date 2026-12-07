import 'package:flutter/material.dart';

/// Centralized compatibility & test keys for the Editorial Personal tab (`REQ-132`).
abstract final class AccountKeys {
  static const profileCard = ValueKey('account_editorial_profile_card');
  static const heroAvatar = ValueKey('account_hero_avatar_container');
  static const avatarEditHit = ValueKey('account_avatar_edit_hit_area');
  static const monogram = ValueKey('account_editorial_monogram_avatar');
  static const editProfile = ValueKey('account_edit_profile_link');
  static const healthCard = ValueKey('account_editorial_health_bento');
  static const dailyKcal = ValueKey('account_daily_kcal_value');
  static const tastePrefs = ValueKey('account_taste_preferences_link');
  static const favourites = ValueKey('account_favourites_link');
  static const history = ValueKey('account_history_link');
  static const nutritionSurvey = ValueKey('account_nutrition_profile_link');
  static const support = ValueKey('account_support_link');
  static const appVersion = ValueKey('account_app_version_row');
  static const profileRetry = ValueKey('account_profile_retry_btn');
  static const logoutButton = ValueKey('account_logout_btn');
  static const guestLoginCta = ValueKey('account_guest_login_cta');

  /// Shared display string for app version across Logged-in and Guest modes.
  static const appVersionNumber = 'v1.0.0';
}

/// Responsive layout metrics for `AccountScreen` (`REQ-132`).
@immutable
class AccountLayoutSpec {
  final double avatarSize;
  final double horizontalPadding;
  final double sectionGap;
  final double textScale;
  final bool isCompact;
  final bool isNarrow;

  const AccountLayoutSpec({
    required this.avatarSize,
    required this.horizontalPadding,
    required this.sectionGap,
    required this.textScale,
    required this.isCompact,
    required this.isNarrow,
  });

  bool get largeText => textScale > 1.3;

  factory AccountLayoutSpec.of(BuildContext context) {
    final mq = MediaQuery.of(context);
    final scale = mq.textScaler.scale(14) / 14;
    final compact = mq.size.height < 700 || scale > 1.2;
    final narrow = mq.size.width < 340;
    return AccountLayoutSpec(
      avatarSize: compact ? 80.0 : 96.0,
      horizontalPadding: narrow ? 16.0 : 20.0,
      sectionGap: compact ? 10.0 : 12.0,
      textScale: scale,
      isCompact: compact,
      isNarrow: narrow,
    );
  }
}
