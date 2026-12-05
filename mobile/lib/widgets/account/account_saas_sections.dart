import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../../models/models.dart';
import '../../theme/app_colors.dart';
import '../../theme/app_typography.dart';
import '../account_insights_sections.dart';
import '../app_animations.dart';

/// Header chuẩn SaaS cho tab Cá nhân (`REQ-124`, `DEC-015`, `DEC-037`).
class AccountSaasPageHeader extends StatelessWidget {
  final String title;
  final AccountProfileStatus? status;
  final bool isVi;

  const AccountSaasPageHeader({
    super.key,
    required this.title,
    this.status,
    required this.isVi,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Text(
            title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 24,
              fontWeight: FontWeight.w700,
              color: kTextDark,
              letterSpacing: -0.4,
            ),
          ),
        ),
        if (status != null) ...[
          const SizedBox(width: 10),
          AccountSaasStatusPill(status: status!, isVi: isVi),
        ],
      ],
    );
  }
}

/// Pill trạng thái hồ sơ chuẩn SaaS (chỉ hiển thị trạng thái thật, không bịa % hoàn thành).
class AccountSaasStatusPill extends StatelessWidget {
  final AccountProfileStatus status;
  final bool isVi;

  const AccountSaasStatusPill({
    super.key,
    required this.status,
    required this.isVi,
  });

  @override
  Widget build(BuildContext context) {
    switch (status) {
      case AccountProfileStatus.loading:
        return ShimmerLoadingWrapper(
          isLoading: true,
          child: Container(
            key: const ValueKey('account_saas_status_skeleton'),
            width: 96,
            height: 26,
            decoration: BoxDecoration(
              color: kSurfaceMuted,
              borderRadius: BorderRadius.circular(999),
              border: Border.all(color: kBorderColor),
            ),
          ),
        );
      case AccountProfileStatus.unknown:
        return const SizedBox.shrink();
      case AccountProfileStatus.complete:
        return _buildPill(
          key: const ValueKey('account_saas_status_complete'),
          icon: Icons.check_circle_rounded,
          label: isVi ? 'Hồ sơ hoàn tất' : 'Profile complete',
          bgColor: kPrimarySoft,
          borderColor: kTealAccentBorder,
          fgColor: kBadgeGreen,
        );
      case AccountProfileStatus.incomplete:
        return _buildPill(
          key: const ValueKey('account_saas_status_incomplete'),
          icon: Icons.pending_outlined,
          label: isVi ? 'Cần bổ sung' : 'Needs setup',
          bgColor: kAmberSoftBg,
          borderColor: kPriceTagBorder,
          fgColor: kPriceTagText,
        );
    }
  }

  Widget _buildPill({
    Key? key,
    required IconData icon,
    required String label,
    required Color bgColor,
    required Color borderColor,
    required Color fgColor,
  }) {
    return Container(
      key: key,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: borderColor),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: fgColor),
          const SizedBox(width: 5),
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: fgColor,
              height: 1.2,
            ),
          ),
        ],
      ),
    );
  }
}

/// Thẻ định danh tài khoản chuẩn SaaS (`account_editorial_profile_card`).
class AccountSaasIdentityCard extends StatelessWidget {
  final bool isVi;
  final bool isGuest;
  final String displayName;
  final String? email;
  final AccountProfileStatus status;
  final int missingFieldsCount;
  final Widget avatarWidget;
  final VoidCallback? onAvatarTap;
  final VoidCallback? onEditTap;
  final VoidCallback? onRetryProfile;
  final VoidCallback? onGuestLoginTap;
  final String? guestTitle;
  final String? guestSubtitle;
  final String? guestCtaLabel;

  const AccountSaasIdentityCard({
    super.key,
    required this.isVi,
    this.isGuest = false,
    required this.displayName,
    this.email,
    required this.status,
    this.missingFieldsCount = 0,
    required this.avatarWidget,
    this.onAvatarTap,
    this.onEditTap,
    this.onRetryProfile,
    this.onGuestLoginTap,
    this.guestTitle,
    this.guestSubtitle,
    this.guestCtaLabel,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      key: const ValueKey('account_editorial_profile_card'),
      color: kSurfaceWhite,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: kBorderColor),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: isGuest ? _buildGuestContent() : _buildMemberContent(context),
      ),
    );
  }

  Widget _buildMemberContent(BuildContext context) {
    final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
    return LayoutBuilder(
      builder: (context, constraints) {
        final compactEdit = constraints.maxWidth < 316 || textScale > 1.15;
        return Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            PressableScale(
              scale: 0.95,
              enabled: onAvatarTap != null,
              child: GestureDetector(
                key: const ValueKey('account_avatar_edit_hit_area'),
                behavior: HitTestBehavior.opaque,
                onTap: onAvatarTap,
                child: Stack(
                  clipBehavior: Clip.none,
                  children: [
                    Container(
                      key: const ValueKey('account_hero_avatar_container'),
                      width: 56,
                      height: 56,
                      padding: const EdgeInsets.all(2),
                      decoration: BoxDecoration(
                        color: kSurfaceWhite,
                        shape: BoxShape.circle,
                        border: Border.all(color: kBorderColor, width: 1.2),
                      ),
                      child: avatarWidget,
                    ),
                    Positioned(
                      right: -2,
                      bottom: -2,
                      child: IgnorePointer(
                        child: Container(
                          width: 20,
                          height: 20,
                          decoration: BoxDecoration(
                            color: kPrimary,
                            shape: BoxShape.circle,
                            border: Border.all(color: kSurfaceWhite, width: 1.8),
                          ),
                          child: const Icon(
                            Icons.photo_camera_outlined,
                            color: kBtnPrimaryFg,
                            size: 11,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    displayName,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                      height: 1.3,
                    ),
                  ),
                  if (email != null && email!.trim().isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Semantics(
                      label: email!.trim(),
                      child: Text(
                        email!.trim(),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w400,
                          color: kTextSecondary,
                          height: 1.35,
                        ),
                      ),
                    ),
                  ],
                  if (status == AccountProfileStatus.unknown) ...[
                    const SizedBox(height: 5),
                    InkWell(
                      onTap: onRetryProfile,
                      borderRadius: BorderRadius.circular(8),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 2),
                        child: Text(
                          isVi ? 'Không tải được hồ sơ · Chạm để thử lại' : 'Could not load profile · Tap to retry',
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: kTerracotta,
                            height: 1.3,
                          ),
                        ),
                      ),
                    ),
                  ] else if (status == AccountProfileStatus.incomplete && missingFieldsCount > 0) ...[
                    const SizedBox(height: 4),
                    Text(
                      isVi ? 'Còn thiếu $missingFieldsCount mục hồ sơ' : '$missingFieldsCount profile items missing',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: appFont(
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                        color: kPriceTagText,
                        height: 1.3,
                      ),
                    ),
                  ],
                ],
              ),
            ),
            if (onEditTap != null) ...[
              const SizedBox(width: 8),
              compactEdit
                  ? IconButton(
                      key: const ValueKey('account_edit_profile_link'),
                      onPressed: onEditTap,
                      tooltip: isVi ? 'Chỉnh sửa hồ sơ' : 'Edit profile',
                      constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
                      style: IconButton.styleFrom(
                        backgroundColor: kSurfaceMuted,
                        side: const BorderSide(color: kBorderColor),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                      icon: const Icon(Icons.edit_outlined, size: 18, color: kTextDark),
                    )
                  : OutlinedButton.icon(
                      key: const ValueKey('account_edit_profile_link'),
                      onPressed: onEditTap,
                      style: OutlinedButton.styleFrom(
                        foregroundColor: kTextDark,
                        backgroundColor: kSurfaceMuted,
                        side: const BorderSide(color: kBorderColor),
                        minimumSize: const Size(44, 44),
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(12),
                        ),
                      ),
                      icon: const Icon(Icons.edit_outlined, size: 15, color: kTextDark),
                      label: Text(
                        isVi ? 'Sửa' : 'Edit',
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: kTextDark,
                        ),
                      ),
                    ),
            ],
          ],
        );
      },
    );
  }

  Widget _buildGuestContent() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Container(
              width: 52,
              height: 52,
              decoration: BoxDecoration(
                color: kTealSoftBg,
                shape: BoxShape.circle,
                border: Border.all(color: kTealAccentBorder),
              ),
              child: const Icon(Icons.person_outline_rounded, size: 26, color: kPrimary),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    guestTitle ?? (isVi ? 'Khách' : 'Guest'),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 17,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                    ),
                  ),
                  if (guestSubtitle != null && guestSubtitle!.isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text(
                      guestSubtitle!,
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
          ],
        ),
        if (guestCtaLabel != null && onGuestLoginTap != null) ...[
          const SizedBox(height: 14),
          Container(
            width: double.infinity,
            height: 46,
            decoration: BoxDecoration(
              gradient: kAuthCtaGradient,
              borderRadius: BorderRadius.circular(12),
              boxShadow: kAuthCtaShadow,
            ),
            child: FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: Colors.transparent,
                shadowColor: Colors.transparent,
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
              onPressed: onGuestLoginTap,
              child: Text(
                guestCtaLabel!,
                style: appFont(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}

/// Dữ liệu cho từng ô KPI trong lưới 2×2 chuẩn SaaS (`REQ-124`).
@immutable
class AccountSaasKpiTileData {
  final Key? tileKey;
  final Key? valueKey;
  final IconData icon;
  final String label;
  final String value;
  final String caption;
  final Color captionColor;
  final Color? captionBgColor;
  final Color? captionBorderColor;
  final IconData? captionIcon;
  final bool isLoading;
  final VoidCallback? onTap;

  const AccountSaasKpiTileData({
    this.tileKey,
    this.valueKey,
    required this.icon,
    required this.label,
    required this.value,
    required this.caption,
    this.captionColor = kTextSecondary,
    this.captionBgColor,
    this.captionBorderColor,
    this.captionIcon,
    this.isLoading = false,
    this.onTap,
  });
}

/// Lưới KPI 2×2 đồng chiều cao tất định theo `TextScaler` (`REQ-124`, `DEC-037`).
class AccountSaasKpiGrid extends StatelessWidget {
  final List<AccountSaasKpiTileData> tiles;

  static const double _gap = 10;
  static const double _pad = 12;
  static const double _labelPx = 12;
  static const double _valuePx = 20;
  static const double _captionPx = 12;
  static const double _labelH = 1.35;
  static const double _valueH = 1.2;
  static const double _captionH = 1.35;

  const AccountSaasKpiGrid({
    super.key,
    required this.tiles,
  });

  /// Nguồn sự thật duy nhất về chiều cao mỗi ô KPI, đảm bảo cả 2 hàng bằng nhau và không tràn.
  static double tileHeight(TextScaler scaler) {
    final labelLine = math.max(16.0, (scaler.scale(_labelPx) * _labelH).ceilToDouble());
    final valueLine = (scaler.scale(_valuePx) * _valueH).ceilToDouble();
    final captionLine = (scaler.scale(_captionPx) * _captionH).ceilToDouble() + 6;
    return (_pad * 2) + labelLine + 6 + valueLine + 6 + captionLine + 4;
  }

  @override
  Widget build(BuildContext context) {
    final rawScale = MediaQuery.textScalerOf(context).scale(16) / 16;
    final stacked = rawScale > 1.6;
    return MediaQuery.withClampedTextScaling(
      minScaleFactor: 1.0,
      maxScaleFactor: 1.6,
      child: Builder(
        builder: (ctx) {
          final h = tileHeight(MediaQuery.textScalerOf(ctx));
          Widget cell(int i) => SizedBox(
                height: h,
                child: AccountSaasKpiTile(data: tiles[i]),
              );
          if (stacked || tiles.length <= 1) {
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (var i = 0; i < tiles.length; i++) ...[
                  cell(i),
                  if (i < tiles.length - 1) const SizedBox(height: _gap),
                ],
              ],
            );
          }
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(child: cell(0)),
                  const SizedBox(width: _gap),
                  Expanded(child: tiles.length > 1 ? cell(1) : const SizedBox.shrink()),
                ],
              ),
              if (tiles.length > 2) ...[
                const SizedBox(height: _gap),
                Row(
                  children: [
                    Expanded(child: cell(2)),
                    const SizedBox(width: _gap),
                    Expanded(child: tiles.length > 3 ? cell(3) : const SizedBox.shrink()),
                  ],
                ),
              ],
            ],
          );
        },
      ),
    );
  }
}

class AccountSaasKpiTile extends StatelessWidget {
  final AccountSaasKpiTileData data;

  const AccountSaasKpiTile({
    super.key,
    required this.data,
  });

  @override
  Widget build(BuildContext context) {
    final hasPillBg = data.captionBgColor != null;
    return PressableScale(
      scale: 0.98,
      enabled: data.onTap != null,
      child: Material(
        key: data.tileKey,
        color: kSurfaceWhite,
        clipBehavior: Clip.antiAlias,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: kBorderColor),
        ),
        child: InkWell(
          onTap: data.onTap,
          child: Padding(
            padding: const EdgeInsets.all(AccountSaasKpiGrid._pad),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    Icon(data.icon, size: 15, color: kTextSecondary),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        data.label,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: appFont(
                          fontSize: AccountSaasKpiGrid._labelPx,
                          fontWeight: FontWeight.w500,
                          color: kTextSecondary,
                          height: AccountSaasKpiGrid._labelH,
                        ),
                      ),
                    ),
                  ],
                ),
                if (data.isLoading)
                  ShimmerLoadingWrapper(
                    isLoading: true,
                    child: Container(
                      width: 68,
                      height: 22,
                      decoration: BoxDecoration(
                        color: kSurfaceMuted,
                        borderRadius: BorderRadius.circular(6),
                      ),
                    ),
                  )
                else
                  Align(
                    alignment: Alignment.centerLeft,
                    child: FittedBox(
                      fit: BoxFit.scaleDown,
                      alignment: Alignment.centerLeft,
                      child: Text(
                        data.value,
                        key: data.valueKey,
                        maxLines: 1,
                        style: appFont(
                          fontSize: AccountSaasKpiGrid._valuePx,
                          fontWeight: FontWeight.w700,
                          color: kTextDark,
                          height: AccountSaasKpiGrid._valueH,
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                      ),
                    ),
                  ),
                if (data.isLoading)
                  Container(
                    width: 82,
                    height: 16,
                    decoration: BoxDecoration(
                      color: kSurfaceMuted,
                      borderRadius: BorderRadius.circular(999),
                    ),
                  )
                else
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Container(
                      padding: hasPillBg
                          ? const EdgeInsets.symmetric(horizontal: 7, vertical: 2)
                          : const EdgeInsets.symmetric(vertical: 2),
                      decoration: hasPillBg
                          ? BoxDecoration(
                              color: data.captionBgColor,
                              borderRadius: BorderRadius.circular(999),
                              border: Border.all(
                                color: data.captionBorderColor ?? kBorderSubtle,
                              ),
                            )
                          : null,
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          if (data.captionIcon != null) ...[
                            Icon(data.captionIcon, size: 12, color: data.captionColor),
                            const SizedBox(width: 4),
                          ],
                          Flexible(
                            child: Text(
                              data.caption,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: appFont(
                                fontSize: AccountSaasKpiGrid._captionPx,
                                fontWeight: hasPillBg ? FontWeight.w600 : FontWeight.w500,
                                color: data.captionColor,
                                height: AccountSaasKpiGrid._captionH,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Thẻ tóm tắt Khẩu vị & Ngân sách chuẩn SaaS (chỉ hiển thị thông số thật đã thiết lập).
class AccountSaasTasteSummary extends StatelessWidget {
  final Key? tapKey;
  final bool isVi;
  final UserProfile? profile;
  final AccountPreferencesSnapshot prefs;
  final VoidCallback onEditTap;

  const AccountSaasTasteSummary({
    super.key,
    this.tapKey,
    required this.isVi,
    required this.profile,
    required this.prefs,
    required this.onEditTap,
  });

  @override
  Widget build(BuildContext context) {
    final notSet = isVi ? 'Chưa thiết lập' : 'Not set';
    final budgetText = AccountInsightsHelper.formatBudget(profile, prefs, isVi: isVi);
    final spicyText = AccountInsightsHelper.formatSpicy(profile?.spicyTolerance, isVi: isVi);
    final radiusText = AccountInsightsHelper.formatRadius(prefs.radiusKm, isVi: isVi);
    final tags = AccountInsightsHelper.sanitizeTags(profile, prefs);

    final hasBudget = budgetText != notSet;
    final hasSpicy = spicyText != notSet;
    final hasRadius = radiusText != notSet;
    final hasAny = hasBudget || hasSpicy || hasRadius || tags.isNotEmpty;

    return Material(
      key: const ValueKey('account_saas_taste_summary'),
      color: kSurfaceWhite,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: kBorderColor),
      ),
      child: InkWell(
        key: tapKey,
        onTap: onEditTap,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 12, 10, 12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 28,
                    height: 28,
                    decoration: BoxDecoration(
                      color: kSurfaceMuted,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: kBorderSubtle),
                    ),
                    child: const Icon(Icons.tune_rounded, size: 15, color: kTextDark),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      isVi ? 'Khẩu vị & Ngân sách' : 'Taste & Budget',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: appFont(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                  ),
                  ConstrainedBox(
                    constraints: const BoxConstraints(minWidth: 44, minHeight: 36),
                    child: Center(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 6),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              isVi ? 'Tùy chỉnh' : 'Edit',
                              style: appFont(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: kTextSecondary,
                              ),
                            ),
                            const SizedBox(width: 2),
                            const Icon(Icons.chevron_right_rounded, size: 16, color: kTextSecondary),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              if (!hasAny)
                Text(
                  isVi ? 'Chưa thiết lập khẩu vị · Chạm để tùy chỉnh' : 'No taste preferences set · Tap to customize',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: appFont(
                    fontSize: 13,
                    fontWeight: FontWeight.w400,
                    color: kTextSecondary,
                  ),
                )
              else ...[
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    if (hasBudget)
                      _SaasChip(
                        icon: Icons.payments_outlined,
                        label: budgetText,
                        bgColor: kAmberSoftBg,
                        borderColor: kPriceTagBorder,
                        fgColor: kPriceTagText,
                      ),
                    if (hasSpicy)
                      _SaasChip(
                        icon: Icons.local_fire_department_outlined,
                        label: spicyText,
                      ),
                    if (hasRadius)
                      _SaasChip(
                        icon: Icons.radar_rounded,
                        label: radiusText,
                      ),
                    ..._buildTagChips(context, tags),
                  ],
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _buildTagChips(BuildContext context, List<String> tags) {
    if (tags.isEmpty) return const [];
    final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
    final maxVisible = textScale > 1.2 ? 2 : 3;
    final shown = tags.take(maxVisible).toList();
    final extra = tags.length - shown.length;
    return [
      for (final tag in shown) _SaasChip(label: tag),
      if (extra > 0)
        _SaasChip(
          label: '+$extra',
          bgColor: kPrimary,
          borderColor: kPrimary,
          fgColor: kBtnPrimaryFg,
        ),
    ];
  }
}

class _SaasChip extends StatelessWidget {
  final IconData? icon;
  final String label;
  final Color bgColor;
  final Color borderColor;
  final Color fgColor;

  const _SaasChip({
    this.icon,
    required this.label,
    this.bgColor = kSurfaceMuted,
    this.borderColor = kBorderSubtle,
    this.fgColor = kTextDark,
  });

  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 148),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
        decoration: BoxDecoration(
          color: bgColor,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: borderColor),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[
              Icon(icon, size: 13, color: fgColor),
              const SizedBox(width: 4),
            ],
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: fgColor,
                  height: 1.2,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Nhóm menu cài đặt chuẩn SaaS với icon box `32×32` (`REQ-124`).
class AccountSaasSettingsGroup extends StatelessWidget {
  final String title;
  final List<Widget> rows;

  const AccountSaasSettingsGroup({
    super.key,
    required this.title,
    required this.rows,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.only(left: 4, bottom: 8),
          child: Text(
            title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: kTextSecondary,
              letterSpacing: 0.3,
            ),
          ),
        ),
        Material(
          color: kSurfaceWhite,
          clipBehavior: Clip.antiAlias,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
            side: const BorderSide(color: kBorderColor),
          ),
          child: Column(
            children: [
              for (var i = 0; i < rows.length; i++) ...[
                if (i > 0) const Divider(height: 1, indent: 58, color: kBorderSubtle),
                rows[i],
              ],
            ],
          ),
        ),
      ],
    );
  }
}

class AccountSaasSettingsRow extends StatelessWidget {
  final IconData icon;
  final String title;
  final String? subtitle;
  final String? trailingText;
  final Color? trailingBgColor;
  final Color? trailingTextColor;
  final bool showChevron;
  final VoidCallback? onTap;

  const AccountSaasSettingsRow({
    super.key,
    required this.icon,
    required this.title,
    this.subtitle,
    this.trailingText,
    this.trailingBgColor,
    this.trailingTextColor,
    this.showChevron = true,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return PressableScale(
      scale: 0.99,
      enabled: onTap != null,
      child: Material(
        type: MaterialType.transparency,
        child: InkWell(
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 54),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Row(
                children: [
                  Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(
                      color: kSurfaceMuted,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: kBorderSubtle),
                    ),
                    child: Icon(icon, size: 17, color: kTextDark),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          title,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 15,
                            fontWeight: FontWeight.w500,
                            color: kTextDark,
                          ),
                        ),
                        if (subtitle != null && subtitle!.isNotEmpty) ...[
                          const SizedBox(height: 2),
                          Text(
                            subtitle!,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              fontSize: 12,
                              fontWeight: FontWeight.w500,
                              color: kTextSecondary,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                  if (trailingText != null && trailingText!.isNotEmpty) ...[
                    const SizedBox(width: 8),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 112),
                      child: trailingBgColor != null
                          ? Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                              decoration: BoxDecoration(
                                color: trailingBgColor,
                                borderRadius: BorderRadius.circular(999),
                                border: Border.all(color: kBorderSubtle),
                              ),
                              child: Text(
                                trailingText!,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: appFont(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  color: trailingTextColor ?? kTextSecondary,
                                  height: 1.2,
                                ),
                              ),
                            )
                          : Text(
                              trailingText!,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              textAlign: TextAlign.end,
                              style: appFont(
                                fontSize: 13,
                                fontWeight: FontWeight.w500,
                                color: trailingTextColor ?? kTextSecondary,
                              ),
                            ),
                    ),
                  ],
                  if (showChevron) ...[
                    const SizedBox(width: 4),
                    const Icon(Icons.chevron_right_rounded, size: 19, color: kTextSecondary),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Chân trang Đăng xuất + Phiên bản chuẩn SaaS (`REQ-124`).
class AccountSaasFooter extends StatelessWidget {
  final String logoutLabel;
  final String versionLabel;
  final VoidCallback onLogoutTap;

  const AccountSaasFooter({
    super.key,
    required this.logoutLabel,
    required this.versionLabel,
    required this.onLogoutTap,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        PressableScale(
          scale: 0.98,
          child: OutlinedButton.icon(
            onPressed: onLogoutTap,
            style: OutlinedButton.styleFrom(
              foregroundColor: kTerracotta,
              backgroundColor: kSurfaceWhite,
              side: BorderSide(color: kTerracotta.withValues(alpha: 0.35)),
              minimumSize: const Size.fromHeight(48),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
              ),
            ),
            icon: const Icon(Icons.logout_rounded, size: 18, color: kTerracotta),
            label: Text(
              logoutLabel,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: appFont(
                fontSize: 14,
                fontWeight: FontWeight.w600,
                color: kTerracotta,
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Flexible(
              child: Text(
                versionLabel,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 12,
                  fontWeight: FontWeight.w500,
                  color: kTextSecondary,
                ),
              ),
            ),
            Text(
              ' · v1.0.0',
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
              ),
            ),
          ],
        ),
      ],
    );
  }
}
