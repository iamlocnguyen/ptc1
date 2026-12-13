import 'package:flutter/material.dart';
import '../../models/models.dart';
import '../../theme/app_colors.dart';
import '../../theme/app_typography.dart';
import '../account_insights_sections.dart';
import '../app_animations.dart';
import 'account_keys.dart';

/// Editorial eyebrow label (small uppercase tracking, `DEC-037` compliant).
class AccountEditorialEyebrow extends StatelessWidget {
  final String text;
  final TextAlign textAlign;

  const AccountEditorialEyebrow({
    super.key,
    required this.text,
    this.textAlign = TextAlign.start,
  });

  @override
  Widget build(BuildContext context) {
    return Text(
      text.toUpperCase(),
      textAlign: textAlign,
      maxLines: 1,
      overflow: TextOverflow.ellipsis,
      style: appFont(
        fontSize: 12,
        fontWeight: FontWeight.w700,
        color: kTextMuted,
        letterSpacing: 1.1,
        height: 1.25,
      ),
    );
  }
}

/// Large circular passport avatar (`96dp` / `80dp`) with double ring and a
/// SINGLE unified tap target covering both the avatar and the decorative camera
/// badge safely inside `Stack` bounds (`REQ-132`, `DEC-043`).
class AccountPassportAvatar extends StatelessWidget {
  final double size;
  final Widget child;
  final VoidCallback? onEditTap;
  final String? editTooltip;
  final bool showEditBadge;

  const AccountPassportAvatar({
    super.key,
    required this.size,
    required this.child,
    this.onEditTap,
    this.editTooltip,
    this.showEditBadge = true,
  });

  static const double _badgeSize = 28.0;
  static const double _reserve = 12.0;

  @override
  Widget build(BuildContext context) {
    final box = showEditBadge ? size + _reserve : size;
    final radius = size / 2;
    final offset45 = radius * 0.7071;
    final center = box / 2;

    final stack = Stack(
      children: [
        Center(
          child: Container(
            key: AccountKeys.heroAvatar,
            width: size,
            height: size,
            padding: const EdgeInsets.all(3),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: kSurfaceWhite,
              border: Border.all(color: kBorderStrong, width: 1.5),
            ),
            child: ClipOval(child: child),
          ),
        ),
        if (showEditBadge && onEditTap != null)
          Positioned(
            left: center + offset45 - _badgeSize / 2,
            top: center + offset45 - _badgeSize / 2,
            child: IgnorePointer(
              child: Container(
                width: _badgeSize,
                height: _badgeSize,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: kPrimary,
                  border: Border.all(color: kScaffoldBg, width: 2),
                ),
                child: const Icon(
                  Icons.photo_camera_outlined,
                  size: 14,
                  color: kBtnPrimaryFg,
                ),
              ),
            ),
          ),
      ],
    );

    if (onEditTap == null) {
      return SizedBox(width: box, height: box, child: stack);
    }

    return Semantics(
      button: true,
      label: editTooltip ?? 'Đổi ảnh đại diện',
      child: SizedBox(
        width: box,
        height: box,
        child: Material(
          type: MaterialType.transparency,
          child: InkResponse(
            key: AccountKeys.avatarEditHit,
            onTap: onEditTap,
            customBorder: const CircleBorder(),
            radius: box / 2,
            child: stack,
          ),
        ),
      ),
    );
  }
}

/// Compact centered Editorial Hero for logged-in members (`REQ-132`).
/// - Avatar + decorative camera badge = 1 single tap target (`_showAvatarEditor`).
/// - Name + email are strictly read-only (Edit Profile lives as 1 dedicated row in `AccountUtilityList`).
class AccountEditorialHero extends StatelessWidget {
  final AccountLayoutSpec spec;
  final bool isVi;
  final String displayName;
  final String? email;
  final bool hasProfileError;
  final Widget avatarChild;
  final VoidCallback onAvatarTap;
  final VoidCallback onRetryProfileTap;

  const AccountEditorialHero({
    super.key,
    required this.spec,
    required this.isVi,
    required this.displayName,
    this.email,
    required this.hasProfileError,
    required this.avatarChild,
    required this.onAvatarTap,
    required this.onRetryProfileTap,
  });

  @override
  Widget build(BuildContext context) {
    final trimmedEmail = email?.trim() ?? '';

    return Container(
      key: AccountKeys.profileCard,
      padding: EdgeInsets.fromLTRB(
        8,
        spec.isCompact ? 2 : 6,
        8,
        0,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          AccountPassportAvatar(
            size: spec.avatarSize,
            onEditTap: onAvatarTap,
            editTooltip: isVi ? 'Đổi ảnh đại diện' : 'Change avatar',
            child: avatarChild,
          ),
          SizedBox(height: spec.isCompact ? 6 : 8),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: Text(
              displayName,
              textAlign: TextAlign.center,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: appFont(
                fontSize: spec.isCompact ? 18 : 20,
                fontWeight: FontWeight.w700,
                color: kTextDark,
                height: 1.25,
              ),
            ),
          ),
          if (hasProfileError) ...[
            const SizedBox(height: 2),
            TextButton(
              key: AccountKeys.profileRetry,
              onPressed: onRetryProfileTap,
              style: TextButton.styleFrom(
                foregroundColor: kTerracotta,
                minimumSize: const Size(44, 44),
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.refresh_rounded, size: 15),
                  const SizedBox(width: 6),
                  Flexible(
                    child: Text(
                      isVi ? 'Không tải được hồ sơ · Thử lại' : 'Could not load profile · Retry',
                      textAlign: TextAlign.center,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: appFont(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: kTerracotta,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ] else if (trimmedEmail.isNotEmpty) ...[
            const SizedBox(height: 2),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Text(
                trimmedEmail,
                textAlign: TextAlign.center,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 13,
                  fontWeight: FontWeight.w400,
                  color: kTextSecondary,
                  height: 1.3,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Framed, strictly read-only monochrome card displaying BMI and daily kcal
/// on two stacked horizontal rows matching the rest of `AccountScreen` (`DEC-015`).
/// Zero `InkWell`, zero `onTap`.
class AccountHealthSummaryPill extends StatelessWidget {
  final bool isVi;
  final String bmiValue;
  final bool bmiIsPlaceholder;
  final String bmiCategory;
  final bool isNormalBmi;
  final String kcalValue;
  final bool kcalIsPlaceholder;
  final bool hasDailyKcal;

  const AccountHealthSummaryPill({
    super.key,
    required this.isVi,
    required this.bmiValue,
    required this.bmiIsPlaceholder,
    required this.bmiCategory,
    required this.isNormalBmi,
    required this.kcalValue,
    required this.kcalIsPlaceholder,
    required this.hasDailyKcal,
  });

  @override
  Widget build(BuildContext context) {
    final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
    final kcalLabel = isVi ? 'kcal/ngày' : 'kcal/day';

    return Material(
      key: AccountKeys.healthCard,
      color: kSurfaceWhite,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: kBorderColor),
      ),
      clipBehavior: Clip.antiAlias,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final stackTrailing = constraints.maxWidth < 300 || textScale >= 1.5;

          final bmiValueWidget = Wrap(
            alignment: stackTrailing ? WrapAlignment.start : WrapAlignment.end,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 6,
            runSpacing: 2,
            children: [
              Text(
                bmiValue,
                style: appFont(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: bmiIsPlaceholder ? kTextMuted : kTextDark,
                ),
              ),
              if (bmiCategory.trim().isNotEmpty)
                Text(
                  bmiCategory,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: appFont(
                    fontSize: 13,
                    fontWeight: FontWeight.w500,
                    color: kTextSecondary,
                  ),
                ),
            ],
          );

          final kcalValueWidget = Text(
            kcalValue,
            key: hasDailyKcal ? AccountKeys.dailyKcal : null,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: stackTrailing ? TextAlign.start : TextAlign.end,
            style: appFont(
              fontSize: 14,
              fontWeight: FontWeight.w700,
              color: kcalIsPlaceholder ? kTextMuted : kTextDark,
            ),
          );

          Widget buildMetricRow({
            required IconData icon,
            required String label,
            required Widget trailing,
          }) {
            return Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
              child: stackTrailing
                  ? Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Row(
                          children: [
                            SizedBox(
                              width: 20,
                              child: Center(child: Icon(icon, size: 19, color: kTextDark)),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                label,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: appFont(
                                  fontSize: 14,
                                  fontWeight: FontWeight.w600,
                                  color: kTextDark,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Padding(
                          padding: const EdgeInsets.only(left: 32),
                          child: trailing,
                        ),
                      ],
                    )
                  : Row(
                      children: [
                        SizedBox(
                          width: 20,
                          child: Center(child: Icon(icon, size: 19, color: kTextDark)),
                        ),
                        const SizedBox(width: 12),
                        Text(
                          label,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                            color: kTextDark,
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Align(
                            alignment: Alignment.centerRight,
                            child: trailing,
                          ),
                        ),
                      ],
                    ),
            );
          }

          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              buildMetricRow(
                icon: Icons.monitor_weight_outlined,
                label: 'BMI',
                trailing: bmiValueWidget,
              ),
              const Divider(
                height: 1,
                thickness: 1,
                indent: 48,
                endIndent: 16,
                color: kBorderSubtle,
              ),
              buildMetricRow(
                icon: Icons.local_fire_department_outlined,
                label: kcalLabel,
                trailing: kcalValueWidget,
              ),
            ],
          );
        },
      ),
    );
  }
}

/// Centered Editorial Hero for Guest mode (`REQ-128`, non-SaaS).
class AccountGuestHero extends StatelessWidget {
  final AccountLayoutSpec spec;
  final bool isVi;
  final String title;
  final String subtitle;
  final String ctaLabel;
  final VoidCallback onLoginTap;

  const AccountGuestHero({
    super.key,
    required this.spec,
    required this.isVi,
    required this.title,
    required this.subtitle,
    required this.ctaLabel,
    required this.onLoginTap,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      key: AccountKeys.profileCard,
      padding: EdgeInsets.fromLTRB(
        16,
        spec.isCompact ? 12 : 18,
        16,
        16,
      ),
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: kBorderColor),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          AccountPassportAvatar(
            size: spec.avatarSize,
            showEditBadge: false,
            child: Container(
              color: kAmberSoftBg,
              alignment: Alignment.center,
              child: Icon(
                Icons.person_outline_rounded,
                size: spec.avatarSize * 0.44,
                color: kPrimary,
              ),
            ),
          ),
          const SizedBox(height: 12),
          Text(
            title,
            textAlign: TextAlign.center,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: kTextDark,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            subtitle,
            textAlign: TextAlign.center,
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 13,
              fontWeight: FontWeight.w400,
              color: kTextSecondary,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 16),
          ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 48),
            child: SizedBox(
              width: double.infinity,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: kAuthCtaGradient,
                  borderRadius: BorderRadius.circular(14),
                  boxShadow: kAuthCtaShadow,
                ),
                child: FilledButton(
                  key: AccountKeys.guestLoginCta,
                  style: FilledButton.styleFrom(
                    backgroundColor: Colors.transparent,
                    shadowColor: Colors.transparent,
                    foregroundColor: kBtnPrimaryFg,
                    minimumSize: const Size(double.infinity, 48),
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                  onPressed: onLoginTap,
                  child: Text(
                    ctaLabel,
                    textAlign: TextAlign.center,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: kBtnPrimaryFg,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Warm Editorial card combining BMI, Daily kcal, and Taste & Budget (`REQ-128`).
class AccountHealthTasteCard extends StatelessWidget {
  final AccountLayoutSpec spec;
  final bool isVi;
  final String bmiValue;
  final bool bmiIsPlaceholder;
  final String bmiCategory;
  final bool isNormalBmi;
  final String kcalValue;
  final bool kcalIsPlaceholder;
  final String kcalCaption;
  final bool hasDailyKcal;
  final UserProfile? profile;
  final AccountPreferencesSnapshot prefs;
  final bool isLoading;
  final VoidCallback onTasteTap;

  const AccountHealthTasteCard({
    super.key,
    required this.spec,
    required this.isVi,
    required this.bmiValue,
    required this.bmiIsPlaceholder,
    required this.bmiCategory,
    required this.isNormalBmi,
    required this.kcalValue,
    required this.kcalIsPlaceholder,
    required this.kcalCaption,
    required this.hasDailyKcal,
    required this.profile,
    required this.prefs,
    this.isLoading = false,
    required this.onTasteTap,
  });

  @override
  Widget build(BuildContext context) {
    final budgetText = AccountInsightsHelper.formatBudget(profile, prefs, isVi: isVi);
    final spicyText = AccountInsightsHelper.formatSpicy(profile?.spicyTolerance, isVi: isVi);
    final radiusText = AccountInsightsHelper.formatRadius(prefs.radiusKm, isVi: isVi);
    final tags = AccountInsightsHelper.sanitizeTags(profile, prefs);
    final notSet = isVi ? 'Chưa thiết lập' : 'Not set';

    final metricPills = <String>[
      if (budgetText != notSet) budgetText,
      if (spicyText != notSet) spicyText,
      if (radiusText != notSet) radiusText,
    ];
    final cleanTags = tags.where((t) => !t.trim().startsWith('#')).toList();
    final hasAnyTasteMeta = metricPills.isNotEmpty || cleanTags.isNotEmpty;

    final visibleTags = cleanTags.take(spec.largeText ? 2 : 3).toList();
    final extraTags = cleanTags.length - visibleTags.length;

    return Container(
      key: AccountKeys.healthCard,
      decoration: BoxDecoration(
        color: kAmberSoftBg,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: kPriceTagBorder),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 10),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                AccountEditorialEyebrow(
                  text: isVi ? 'Sức khỏe & Khẩu vị' : 'Health & Taste',
                ),
                const SizedBox(height: 8),
                LayoutBuilder(
                  builder: (context, constraints) {
                    final bmiSummary = Wrap(
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 6,
                      runSpacing: 2,
                      children: [
                        Text(
                          'BMI',
                          style: appFont(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: kTextSecondary,
                          ),
                        ),
                        Text(
                          bmiValue,
                          style: appFont(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                            color: bmiIsPlaceholder ? kTextMuted : kTextDark,
                          ),
                        ),
                        if (bmiCategory.trim().isNotEmpty)
                          Text(
                            bmiCategory,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: bmiIsPlaceholder
                                  ? kTextSecondary
                                  : (isNormalBmi ? kBadgeGreen : kPriceTagText),
                            ),
                          ),
                      ],
                    );

                    final kcalSummary = Wrap(
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 4,
                      runSpacing: 2,
                      children: [
                        Text(
                          kcalValue,
                          key: hasDailyKcal ? AccountKeys.dailyKcal : null,
                          style: appFont(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                            color: kcalIsPlaceholder ? kTextMuted : kTextDark,
                          ),
                        ),
                        Text(
                          isVi ? 'kcal/ngày' : 'kcal/day',
                          style: appFont(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: hasDailyKcal ? kPrimary : kTextSecondary,
                          ),
                        ),
                      ],
                    );

                    final stackMetrics = constraints.maxWidth < 300 || spec.textScale > 1.2;
                    if (stackMetrics) {
                      return Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          bmiSummary,
                          const SizedBox(height: 6),
                          kcalSummary,
                        ],
                      );
                    }

                    return Row(
                      children: [
                        Expanded(child: bmiSummary),
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 10),
                          child: SizedBox(
                            height: 16,
                            child: VerticalDivider(width: 1, thickness: 1, color: kPriceTagBorder),
                          ),
                        ),
                        Flexible(child: kcalSummary),
                      ],
                    );
                  },
                ),
              ],
            ),
          ),
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 18),
            child: _DashedHairline(color: kPriceTagBorder),
          ),
          Material(
            color: Colors.transparent,
            child: InkWell(
              key: AccountKeys.tastePrefs,
              onTap: onTasteTap,
              borderRadius: const BorderRadius.vertical(bottom: Radius.circular(20)),
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: 56),
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(18, 12, 14, 14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.tune_rounded, size: 18, color: kPriceTagText),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  isVi ? 'Khẩu vị & Ngân sách' : 'Taste & Budget',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: appFont(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w700,
                                    color: kTextDark,
                                  ),
                                ),
                                if (!hasAnyTasteMeta) ...[
                                  const SizedBox(height: 2),
                                  Text(
                                    isVi
                                        ? 'Chạm để thiết lập ngân sách, độ cay & bán kính'
                                        : 'Tap to set budget, spice & radius',
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                    style: appFont(
                                      fontSize: 13,
                                      fontWeight: FontWeight.w400,
                                      color: kTextSecondary,
                                      height: 1.35,
                                    ),
                                  ),
                                ],
                              ],
                            ),
                          ),
                          const SizedBox(width: 6),
                          const Icon(Icons.chevron_right_rounded, size: 20, color: kTextMuted),
                        ],
                      ),
                      if (metricPills.isNotEmpty || visibleTags.isNotEmpty) ...[
                        const SizedBox(height: 10),
                        Wrap(
                          spacing: 6,
                          runSpacing: 6,
                          children: [
                            for (final item in metricPills)
                              _EditorialTagPill(label: item, emphasized: true),
                            for (final tag in visibleTags) _EditorialTagPill(label: tag),
                            if (extraTags > 0) _EditorialTagPill(label: '+$extraTags'),
                          ],
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _EditorialTagPill extends StatelessWidget {
  final String label;
  final bool emphasized;

  const _EditorialTagPill({required this.label, this.emphasized = false});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: kPriceTagBorder),
      ),
      child: Text(
        label,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: appFont(
          fontSize: 12,
          fontWeight: emphasized ? FontWeight.w600 : FontWeight.w500,
          color: emphasized ? kTextDark : kTextBody,
        ),
      ),
    );
  }
}

/// Two stacked white editorial navigation tiles for Saved Favourites & Viewed History.
class AccountActivityQuickStrip extends StatelessWidget {
  final AccountLayoutSpec spec;
  final bool isVi;
  final String savedValue;
  final String savedCaption;
  final bool savedHasError;
  final VoidCallback onSavedTap;
  final String historyValue;
  final String historyCaption;
  final bool historyIsLoading;
  final bool historyHasError;
  final VoidCallback onHistoryTap;
  final bool showEyebrow;

  const AccountActivityQuickStrip({
    super.key,
    required this.spec,
    required this.isVi,
    required this.savedValue,
    required this.savedCaption,
    required this.savedHasError,
    required this.onSavedTap,
    required this.historyValue,
    required this.historyCaption,
    required this.historyIsLoading,
    required this.historyHasError,
    required this.onHistoryTap,
    this.showEyebrow = false,
  });

  @override
  Widget build(BuildContext context) {
    final savedTile = _ActivityTile(
      tileKey: AccountKeys.favourites,
      icon: Icons.favorite_border_rounded,
      title: isVi ? 'Đã lưu' : 'Saved',
      value: savedValue,
      caption: savedCaption,
      hasError: savedHasError,
      isLoading: false,
      onTap: onSavedTap,
    );
    final historyTile = _ActivityTile(
      tileKey: AccountKeys.history,
      icon: Icons.history_rounded,
      title: isVi ? 'Lịch sử' : 'History',
      value: historyValue,
      caption: historyCaption,
      hasError: historyHasError,
      isLoading: historyIsLoading,
      onTap: onHistoryTap,
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (showEyebrow)
          Padding(
            padding: const EdgeInsets.only(left: 2, bottom: 8),
            child: AccountEditorialEyebrow(
              text: isVi ? 'Hoạt động của bạn' : 'Your Activity',
            ),
          ),
        savedTile,
        const SizedBox(height: 8),
        historyTile,
      ],
    );
  }
}

class _ActivityTile extends StatelessWidget {
  final Key tileKey;
  final IconData icon;
  final String title;
  final String value;
  final String caption;
  final bool hasError;
  final bool isLoading;
  final VoidCallback onTap;

  const _ActivityTile({
    required this.tileKey,
    required this.icon,
    required this.title,
    required this.value,
    required this.caption,
    required this.hasError,
    required this.isLoading,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final disableAnim = MediaQuery.disableAnimationsOf(context);
    return Material(
      color: kSurfaceWhite,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: kBorderColor),
      ),
      child: InkWell(
        key: tileKey,
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 54),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: (isLoading || caption.trim().isNotEmpty)
                  ? MainAxisAlignment.spaceBetween
                  : MainAxisAlignment.center,
              children: [
                Row(
                  children: [
                    SizedBox(
                      width: 20,
                      child: Center(child: Icon(icon, size: 19, color: kTextDark)),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        title,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: appFont(
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                          color: kTextDark,
                        ),
                      ),
                    ),
                    if (!isLoading && value.trim().isNotEmpty) ...[
                      const SizedBox(width: 8),
                      Text(
                        value,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: appFont(
                          fontSize: 14,
                          fontWeight: FontWeight.w800,
                          color: hasError ? kTerracotta : kTextDark,
                        ),
                      ),
                    ],
                    const SizedBox(width: 4),
                    const Icon(Icons.chevron_right_rounded, size: 19, color: kTextMuted),
                  ],
                ),
                if (isLoading) ...[
                  const SizedBox(height: 4),
                  _StaticOrShimmerBar(width: 64, height: 14, disableAnim: disableAnim),
                ] else if (caption.trim().isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Text(
                    caption,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: hasError ? kTerracotta : kTextSecondary,
                      height: 1.3,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Data model for a single row in `AccountUtilityList`.
@immutable
class AccountUtilityRowData {
  final Key? rowKey;
  final IconData icon;
  final String title;
  final String? subtitle;
  final String? trailingText;
  final Color? trailingBgColor;
  final Color? trailingTextColor;
  final bool needsSetup;
  final bool showChevron;
  final VoidCallback? onTap;

  const AccountUtilityRowData({
    this.rowKey,
    required this.icon,
    required this.title,
    this.subtitle,
    this.trailingText,
    this.trailingBgColor,
    this.trailingTextColor,
    this.needsSetup = false,
    this.showChevron = true,
    this.onTap,
  });
}

/// Minimalist hairline-separated utility list (`REQ-128`).
class AccountUtilityList extends StatelessWidget {
  final String? eyebrow;
  final List<AccountUtilityRowData> rows;

  const AccountUtilityList({
    super.key,
    this.eyebrow,
    required this.rows,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (eyebrow != null && eyebrow!.trim().isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(left: 2, bottom: 10),
            child: Text(
              eyebrow!,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: appFont(
                fontSize: 13,
                fontWeight: FontWeight.w700,
                color: kTextSecondary,
              ),
            ),
          ),
        Material(
          color: kSurfaceWhite,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
            side: const BorderSide(color: kBorderColor),
          ),
          clipBehavior: Clip.antiAlias,
          child: Column(
            children: [
              for (var i = 0; i < rows.length; i++) ...[
                _UtilityRow(data: rows[i]),
                if (i < rows.length - 1)
                  const Divider(
                    height: 1,
                    thickness: 1,
                    indent: 48,
                    endIndent: 16,
                    color: kBorderSubtle,
                  ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

class _UtilityRow extends StatelessWidget {
  final AccountUtilityRowData data;

  const _UtilityRow({required this.data});

  @override
  Widget build(BuildContext context) {
    final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
    final stackTrailing = textScale > 1.2 || MediaQuery.sizeOf(context).width < 340;
    final hasTrailing = data.trailingText != null && data.trailingText!.isNotEmpty;

    Widget buildTrailingWidget() {
      if (data.trailingBgColor != null) {
        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
          decoration: BoxDecoration(
            color: data.trailingBgColor,
            borderRadius: BorderRadius.circular(999),
          ),
          child: Text(
            data.trailingText!,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: data.trailingTextColor ?? kTextDark,
            ),
          ),
        );
      }
      return Text(
        data.trailingText!,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: appFont(
          fontSize: 13,
          fontWeight: FontWeight.w500,
          color: data.trailingTextColor ?? kTextMuted,
        ),
      );
    }

    final content = ConstrainedBox(
      constraints: const BoxConstraints(minHeight: 48),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        child: Row(
          children: [
            SizedBox(
              width: 20,
              child: Center(child: Icon(data.icon, size: 19, color: kTextDark)),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    data.title,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                      color: kTextDark,
                      height: 1.3,
                    ),
                  ),
                  if (data.subtitle != null && data.subtitle!.trim().isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text(
                      data.subtitle!,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: appFont(
                        fontSize: 12,
                        fontWeight: data.needsSetup ? FontWeight.w600 : FontWeight.w400,
                        color: data.needsSetup ? kPriceTagText : kTextSecondary,
                      ),
                    ),
                  ],
                  if (hasTrailing && stackTrailing) ...[
                    const SizedBox(height: 6),
                    buildTrailingWidget(),
                  ],
                ],
              ),
            ),
            if (data.needsSetup && !hasTrailing)
              Container(
                width: 7,
                height: 7,
                margin: const EdgeInsets.only(right: 6),
                decoration: const BoxDecoration(
                  color: kPriceTagText,
                  shape: BoxShape.circle,
                ),
              ),
            if (hasTrailing && !stackTrailing) ...[
              const SizedBox(width: 8),
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 132),
                child: buildTrailingWidget(),
              ),
            ],
            if (data.showChevron) ...[
              const SizedBox(width: 4),
              const Icon(Icons.chevron_right_rounded, size: 19, color: kTextMuted),
            ],
          ],
        ),
      ),
    );

    if (data.onTap == null) {
      return MergeSemantics(
        child: KeyedSubtree(key: data.rowKey, child: content),
      );
    }
    return InkWell(
      key: data.rowKey,
      onTap: data.onTap,
      child: content,
    );
  }
}

/// Full-width terracotta Sign out button + subtle read-only version caption (`REQ-132`).
class AccountEditorialFooter extends StatelessWidget {
  final String logoutLabel;
  final String? versionText;
  final VoidCallback onLogoutTap;

  const AccountEditorialFooter({
    super.key,
    required this.logoutLabel,
    this.versionText,
    required this.onLogoutTap,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        PressableScale(
          scale: 0.98,
          child: OutlinedButton(
            key: AccountKeys.logoutButton,
            onPressed: onLogoutTap,
            style: OutlinedButton.styleFrom(
              foregroundColor: kTerracotta,
              backgroundColor: kSurfaceWhite,
              side: BorderSide(color: kTerracotta.withValues(alpha: 0.35)),
              minimumSize: const Size(double.infinity, 46),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
              ),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.logout_rounded, size: 17, color: kTerracotta),
                const SizedBox(width: 8),
                Flexible(
                  child: Text(
                    logoutLabel,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                      color: kTerracotta,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        if (versionText != null && versionText!.trim().isNotEmpty) ...[
          const SizedBox(height: 8),
          MergeSemantics(
            child: KeyedSubtree(
              key: AccountKeys.appVersion,
              child: Text(
                versionText!,
                textAlign: TextAlign.center,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 12,
                  fontWeight: FontWeight.w400,
                  color: kTextMuted,
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}

/// Custom dashed hairline divider for the warm Culinary Passport card.
class _DashedHairline extends StatelessWidget {
  final Color color;

  const _DashedHairline({required this.color});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 1,
      width: double.infinity,
      child: CustomPaint(
        painter: _DashedLinePainter(color: color),
      ),
    );
  }
}

class _DashedLinePainter extends CustomPainter {
  final Color color;

  const _DashedLinePainter({required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.0;
    const dashWidth = 5.0;
    const dashSpace = 4.0;
    double startX = 0;
    while (startX < size.width) {
      final endX = (startX + dashWidth).clamp(0.0, size.width);
      canvas.drawLine(Offset(startX, 0.5), Offset(endX, 0.5), paint);
      startX += dashWidth + dashSpace;
    }
  }

  @override
  bool shouldRepaint(covariant _DashedLinePainter oldDelegate) => oldDelegate.color != color;
}

class _StaticOrShimmerBar extends StatelessWidget {
  final double width;
  final double height;
  final bool disableAnim;

  const _StaticOrShimmerBar({
    required this.width,
    required this.height,
    required this.disableAnim,
  });

  @override
  Widget build(BuildContext context) {
    final bar = Container(
      width: width,
      height: height,
      decoration: BoxDecoration(
        color: kBorderColor,
        borderRadius: BorderRadius.circular(8),
      ),
    );
    if (disableAnim) return bar;
    return ShimmerLoadingWrapper(isLoading: true, child: bar);
  }
}
