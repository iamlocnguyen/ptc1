import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../theme/app_colors.dart';
import '../theme/app_typography.dart';
import '../utils/display_format.dart';
import 'app_animations.dart';
import 'editorial/editorial_surface.dart';

/// Loader lịch sử xem & chỉ đường có thể inject để tương thích cả runtime và test.
typedef UserHistoryLoader = Future<List<UserHistoryItem>> Function(
  int userId, {
  int limit,
});

/// Snapshot cài đặt khẩu vị & bán kính đọc từ bộ nhớ cục bộ (`StudentPreferencesSheet`).
class AccountPreferencesSnapshot {
  final double? radiusKm;
  final double? maxBudget;
  final List<String> favoriteTags;

  const AccountPreferencesSnapshot({
    this.radiusKm,
    this.maxBudget,
    this.favoriteTags = const [],
  });

  const AccountPreferencesSnapshot.empty()
      : radiusKm = null,
        maxBudget = null,
        favoriteTags = const [];
}

typedef AccountPreferencesLoader = Future<AccountPreferencesSnapshot> Function();

enum AccountLoadStatus {
  loading,
  empty,
  data,
  error,
}

/// Tóm tắt lịch sử xem & chỉ đường gần đây trên `AccountScreen`.
class AccountHistorySummary {
  final AccountLoadStatus status;
  final int viewedCount;
  final int routedCount;
  final bool reachedLimit;

  const AccountHistorySummary({
    required this.status,
    this.viewedCount = 0,
    this.routedCount = 0,
    this.reachedLimit = false,
  });

  const AccountHistorySummary.loading()
      : status = AccountLoadStatus.loading,
        viewedCount = 0,
        routedCount = 0,
        reachedLimit = false;

  const AccountHistorySummary.empty()
      : status = AccountLoadStatus.empty,
        viewedCount = 0,
        routedCount = 0,
        reachedLimit = false;

  const AccountHistorySummary.error()
      : status = AccountLoadStatus.error,
        viewedCount = 0,
        routedCount = 0,
        reachedLimit = false;

  int get totalCount => viewedCount + routedCount;
}

/// Bộ hàm thuần xử lý chuẩn hóa & hiển thị dữ liệu thật cho `AccountScreen` (S1–S11).
class AccountInsightsHelper {
  AccountInsightsHelper._();

  static const int historyWindowLimit = 50;
  static const String supportEmail = 'hotro@ptc1.vn';

  /// Tính BMI hợp lệ từ profile (từ chối `NaN`, `<= 0`, `> 100` hoặc chiều cao/cân nặng ngoài biên).
  static double? resolveValidBmi(UserProfile? profile) {
    if (profile == null) return null;
    final rawBmi = profile.bmi;
    if (rawBmi != null) {
      if (!rawBmi.isFinite || rawBmi <= 0 || rawBmi > 100) return null;
      return rawBmi;
    }
    final h = profile.heightCm;
    final w = profile.weightKg;
    if (h == null || w == null || !h.isFinite || !w.isFinite) return null;
    if (h < 50 || h > 300 || w < 10 || w > 500) return null;
    final computed = w / ((h / 100) * (h / 100));
    if (!computed.isFinite || computed <= 0 || computed > 100) return null;
    return computed;
  }

  /// Định dạng ngân sách ưu tiên mức tùy chỉnh hợp lệ từ `StudentPreferencesSheet`, fallback về `UserProfile.budgetRange`.
  static String formatBudget(
    UserProfile? profile,
    AccountPreferencesSnapshot prefs, {
    required bool isVi,
  }) {
    final notSet = isVi ? 'Chưa thiết lập' : 'Not set';
    final maxBudget = prefs.maxBudget;
    if (maxBudget != null && maxBudget.isFinite && maxBudget > 0) {
      return '≤ ${DisplayFormat.priceShort(maxBudget)}';
    }

    final raw = profile?.budgetRange?.trim();
    if (raw == null || raw.isEmpty) return notSet;
    final lower = raw.toLowerCase();
    if (lower == 'budget' || lower.contains('tiết kiệm') || lower.contains('tiet kiem')) {
      return isVi ? 'Tiết kiệm (< 40k)' : 'Budget (< 40k)';
    }
    if (lower == 'moderate' || lower.contains('tầm trung') || lower.contains('vừa')) {
      return isVi ? 'Tầm trung (40k–100k)' : 'Moderate (40k–100k)';
    }
    if (lower == 'premium' || lower.contains('cao cấp') || lower.contains('cao cap')) {
      return isVi ? 'Cao cấp (> 100k)' : 'Premium (> 100k)';
    }
    final numeric = double.tryParse(raw.replaceAll(',', '').replaceAll('.', ''));
    if (numeric != null && numeric.isFinite && numeric > 0) {
      return '≤ ${DisplayFormat.priceShort(numeric)}';
    }
    return notSet;
  }

  /// Ánh xạ độ cay chuẩn theo thang `OnboardingSurveyDialog`, từ chối giá trị lạ hoặc ngoài thang.
  static String formatSpicy(String? raw, {required bool isVi}) {
    final notSet = isVi ? 'Chưa thiết lập' : 'Not set';
    if (raw == null) return notSet;
    final normalized = raw.trim().toLowerCase();
    if (normalized.isEmpty) return notSet;

    const allowed = {
      'none': 'spicy.none',
      'khong_cay': 'spicy.none',
      'không cay': 'spicy.none',
      'mild': 'spicy.mild',
      'cay_nhe': 'spicy.mild',
      'cay nhẹ': 'spicy.mild',
      'medium': 'spicy.medium',
      'cay_vua': 'spicy.medium',
      'cay vừa': 'spicy.medium',
      'hot': 'spicy.hot',
      'rat_cay': 'spicy.hot',
      'rất cay': 'spicy.hot',
    };
    final key = allowed[normalized];
    if (key == null) return notSet;
    return tr(key);
  }

  /// Chuẩn hóa bán kính tìm kiếm trong khoảng `[0.2, 50.0]` km.
  static String formatRadius(double? radiusKm, {required bool isVi}) {
    final notSet = isVi ? 'Chưa thiết lập' : 'Not set';
    if (radiusKm == null || !radiusKm.isFinite || radiusKm <= 0) return notSet;
    final clamped = radiusKm.clamp(0.2, 50.0);
    if (clamped < 1.0) {
      return '${(clamped * 1000).round()} m';
    }
    if ((clamped - clamped.roundToDouble()).abs() < 0.05) {
      return '${clamped.round()} km';
    }
    return '${clamped.toStringAsFixed(1)} km';
  }

  /// Làm sạch, ánh xạ chế độ ăn chuẩn và loại trùng không phân biệt hoa-thường.
  static List<String> sanitizeTags(
    UserProfile? profile,
    AccountPreferencesSnapshot prefs,
  ) {
    final seen = <String>{};
    final result = <String>[];
    final combined = <String>[
      ...?profile?.dietaryPreferences,
      ...prefs.favoriteTags,
    ];

    for (final raw in combined) {
      final trimmed = raw.trim();
      if (trimmed.isEmpty) continue;
      final label = _friendlyDietOrTag(trimmed);
      if (label.isEmpty) continue;
      final dedupKey = label.toLowerCase().replaceFirst(RegExp(r'^#'), '');
      if (seen.add(dedupKey)) {
        result.add(label);
      }
    }
    return result;
  }

  static String _friendlyDietOrTag(String raw) {
    switch (raw.toLowerCase()) {
      case 'clean_eating':
      case 'eat_clean':
        return tr('diet_eat_clean');
      case 'low_carb':
        return tr('diet_low_carb');
      case 'keto':
        return tr('diet_keto');
      case 'vegetarian':
        return tr('diet_vegetarian');
      case 'halal':
        return tr('diet_halal');
      case 'high_protein':
        return tr('diet_high_protein');
      case 'low_fat':
        return tr('diet_low_fat');
      case 'gluten_free':
        return tr('diet_gluten_free');
      default:
        return raw;
    }
  }

  /// Tổng hợp lượt xem và lượt chỉ đường từ tập lịch sử gần đây.
  static AccountHistorySummary summarizeHistory(
    List<UserHistoryItem> items, {
    int limit = historyWindowLimit,
  }) {
    if (items.isEmpty) return const AccountHistorySummary.empty();
    int viewed = 0;
    int routed = 0;
    for (final item in items) {
      final action = item.actionType.trim().toLowerCase();
      if (action == 'click_route' || action == 'route' || action == 'directions') {
        routed++;
      } else {
        viewed++;
      }
    }
    return AccountHistorySummary(
      status: AccountLoadStatus.data,
      viewedCount: viewed,
      routedCount: routed,
      reachedLimit: items.length >= limit,
    );
  }

  /// Định dạng số lượng ngắn gọn (giới hạn `999+` để không vỡ ô Bento).
  static String formatCountBadge(int count) {
    if (count < 0) return '0';
    if (count > 999) return '999+';
    return '$count';
  }
}

/// Thẻ tóm tắt Khẩu vị & Ngân sách hiển thị ngay dưới Bento sức khỏe.
class AccountTasteBudgetCard extends StatelessWidget {
  final bool isVi;
  final UserProfile? profile;
  final AccountPreferencesSnapshot prefs;
  final bool hasValidBmi;
  final VoidCallback onEditPreferences;
  final VoidCallback onCompleteBodyMetrics;
  final bool embedded;

  const AccountTasteBudgetCard({
    super.key,
    required this.isVi,
    required this.profile,
    required this.prefs,
    required this.hasValidBmi,
    required this.onEditPreferences,
    required this.onCompleteBodyMetrics,
    this.embedded = false,
  });

  @override
  Widget build(BuildContext context) {
    final budgetText = AccountInsightsHelper.formatBudget(profile, prefs, isVi: isVi);
    final spicyText = AccountInsightsHelper.formatSpicy(profile?.spicyTolerance, isVi: isVi);
    final radiusText = AccountInsightsHelper.formatRadius(prefs.radiusKm, isVi: isVi);
    final tags = AccountInsightsHelper.sanitizeTags(profile, prefs);
    final visibleTags = tags.take(3).toList();
    final extraTagsCount = tags.length > 3 ? tags.length - 3 : 0;

    final inner = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Icon(Icons.tune_rounded, size: 17, color: kTextDark),
            const SizedBox(width: 7),
            Expanded(
              child: Text(
                isVi ? 'Khẩu vị & Ngân sách' : 'Taste & Budget',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
            ),
            const SizedBox(width: 8),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
              decoration: BoxDecoration(
                color: kScaffoldBg,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: kBorderColor),
              ),
              child: Text(
                isVi ? 'Tùy chỉnh' : 'Edit',
                style: appFont(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: kTextDark,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 12,
          runSpacing: 5,
          children: [
            _TasteInfoRow(
              icon: Icons.payments_outlined,
              label: isVi ? 'Ngân sách' : 'Budget',
              value: budgetText,
            ),
            _TasteInfoRow(
              icon: Icons.local_fire_department_outlined,
              label: isVi ? 'Độ cay' : 'Spicy',
              value: spicyText,
            ),
            _TasteInfoRow(
              icon: Icons.radar_rounded,
              label: isVi ? 'Bán kính' : 'Radius',
              value: radiusText,
            ),
          ],
        ),
        if (visibleTags.isNotEmpty) ...[
          const SizedBox(height: 8),
          Wrap(
            spacing: 6,
            runSpacing: 5,
            children: [
              for (final tag in visibleTags)
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 160),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: kScaffoldBg,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: kBorderColor),
                    ),
                    child: Text(
                      tag,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: appFont(
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                        color: kTextDark,
                      ),
                    ),
                  ),
                ),
              if (extraTagsCount > 0)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                  decoration: BoxDecoration(
                    color: kPrimary,
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Text(
                    '+$extraTagsCount',
                    style: appFont(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: kScaffoldBg,
                    ),
                  ),
                ),
            ],
          ),
        ],
        if (!hasValidBmi) ...[
          const SizedBox(height: 8),
          const Divider(height: 1, color: kBorderSubtle),
          const SizedBox(height: 6),
          InkWell(
            key: const ValueKey('account_complete_bmi_cta'),
            onTap: onCompleteBodyMetrics,
            borderRadius: BorderRadius.circular(10),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 2),
              child: Row(
                children: [
                  const Icon(Icons.monitor_weight_outlined, size: 15, color: kAmberGold),
                  const SizedBox(width: 7),
                  Expanded(
                    child: Text(
                      isVi
                          ? 'Bổ sung chiều cao & cân nặng để tính BMI'
                          : 'Add height & weight to calculate BMI',
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: appFont(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: kTextDark,
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  const Icon(Icons.arrow_forward_rounded, size: 15, color: kTextSecondary),
                ],
              ),
            ),
          ),
        ],
      ],
    );

    if (embedded) {
      return InkWell(
        key: const ValueKey('account_editorial_taste_budget_card'),
        onTap: onEditPreferences,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 2),
          child: inner,
        ),
      );
    }

    return EditorialSurface(
      key: const ValueKey('account_editorial_taste_budget_card'),
      borderRadius: 16,
      padding: const EdgeInsets.fromLTRB(14, 11, 14, 11),
      onTap: onEditPreferences,
      child: inner,
    );
  }
}

class _TasteInfoRow extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;

  const _TasteInfoRow({
    required this.icon,
    required this.label,
    required this.value,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 14, color: kTextSecondary),
        const SizedBox(width: 4),
        Text(
          '$label:',
          style: appFont(
            fontSize: 12,
            fontWeight: FontWeight.w500,
            color: kTextSecondary,
          ),
        ),
        const SizedBox(width: 4),
        Flexible(
          child: Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: kTextDark,
            ),
          ),
        ),
      ],
    );
  }
}

/// Dải 3 ô thống kê hoạt động thật: Quán đã lưu, Món đã lưu, và Lượt xem / chỉ đường.
class AccountActivityStrip extends StatelessWidget {
  final bool isVi;
  final int savedRestaurantsCount;
  final int savedDishesCount;
  final AccountHistorySummary historySummary;
  final VoidCallback onOpenFavourites;
  final VoidCallback onOpenHistory;

  const AccountActivityStrip({
    super.key,
    required this.isVi,
    required this.savedRestaurantsCount,
    required this.savedDishesCount,
    required this.historySummary,
    required this.onOpenFavourites,
    required this.onOpenHistory,
  });

  @override
  Widget build(BuildContext context) {
    final String historyValue;
    final String historySub;
    switch (historySummary.status) {
      case AccountLoadStatus.loading:
        historyValue = '…';
        historySub = isVi ? 'Đang tải' : 'Loading';
        break;
      case AccountLoadStatus.error:
        historyValue = '—';
        historySub = isVi ? 'Chưa tải được' : 'Unavailable';
        break;
      case AccountLoadStatus.empty:
        historyValue = '0';
        historySub = isVi ? 'Chưa có lượt' : 'No activity';
        break;
      case AccountLoadStatus.data:
        final total = historySummary.totalCount;
        historyValue = historySummary.reachedLimit
            ? '${AccountInsightsHelper.historyWindowLimit}+'
            : AccountInsightsHelper.formatCountBadge(total);
        historySub = isVi
            ? '${historySummary.viewedCount} xem · ${historySummary.routedCount} đường'
            : '${historySummary.viewedCount} view · ${historySummary.routedCount} route';
        break;
    }

    return Column(
      key: const ValueKey('account_editorial_activity_strip'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Expanded(
              child: Text(
                isVi ? 'Hoạt động của bạn' : 'Your activity',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
            ),
            const SizedBox(width: 8),
            Text(
              isVi ? 'Gần đây' : 'Recent',
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Expanded(
                child: _ActivityTile(
                  key: const ValueKey('account_activity_saved_restaurants'),
                  label: isVi ? 'Quán đã lưu' : 'Saved spots',
                  value: AccountInsightsHelper.formatCountBadge(savedRestaurantsCount),
                  sub: isVi ? 'Địa điểm' : 'Places',
                  onTap: onOpenFavourites,
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _ActivityTile(
                  key: const ValueKey('account_activity_saved_dishes'),
                  label: isVi ? 'Món đã lưu' : 'Saved dishes',
                  value: AccountInsightsHelper.formatCountBadge(savedDishesCount),
                  sub: isVi ? 'Thực đơn' : 'Menu items',
                  onTap: onOpenFavourites,
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _ActivityTile(
                  key: const ValueKey('account_activity_history'),
                  label: isVi ? 'Khám phá' : 'Explored',
                  value: historyValue,
                  sub: historySub,
                  onTap: onOpenHistory,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ActivityTile extends StatelessWidget {
  final String label;
  final String value;
  final String sub;
  final VoidCallback onTap;

  const _ActivityTile({
    super.key,
    required this.label,
    required this.value,
    required this.sub,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return MediaQuery.withClampedTextScaling(
      maxScaleFactor: 1.15,
      child: EditorialSurface(
        borderRadius: 14,
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 9),
        onTap: onTap,
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(
              label,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
              ),
            ),
            const SizedBox(height: 4),
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(
                value,
                maxLines: 1,
                textAlign: TextAlign.center,
                style: appFont(
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
            ),
            const SizedBox(height: 2),
            Text(
              sub,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Khối Hỗ trợ & Góp ý nhỏ gọn nằm phía trên hoặc ngang hàng Đăng xuất.
class AccountSupportSection extends StatelessWidget {
  final bool isVi;
  final VoidCallback onTap;
  final bool compact;

  const AccountSupportSection({
    super.key,
    required this.isVi,
    required this.onTap,
    this.compact = false,
  });

  @override
  Widget build(BuildContext context) {
    return EditorialSurface(
      key: const ValueKey('account_editorial_support_group'),
      borderRadius: 14,
      child: PressableScale(
        scale: 0.985,
        child: InkWell(
          key: const ValueKey('account_support_link'),
          onTap: onTap,
          borderRadius: BorderRadius.circular(14),
          child: Padding(
            padding: EdgeInsets.symmetric(
              horizontal: compact ? 12 : 14,
              vertical: compact ? 11 : 13.5,
            ),
            child: compact
                ? Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.support_agent_outlined, size: 18, color: kTextDark),
                      const SizedBox(width: 7),
                      Flexible(
                        child: Text(
                          isVi ? 'Hỗ trợ & Góp ý' : 'Support & Feedback',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: kTextDark,
                          ),
                        ),
                      ),
                    ],
                  )
                : Row(
                    children: [
                      const Icon(Icons.support_agent_outlined, size: 20, color: kTextDark),
                      const SizedBox(width: 14),
                      Expanded(
                        flex: 3,
                        child: Text(
                          isVi ? 'Hỗ trợ & Góp ý' : 'Support & Feedback',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 15,
                            fontWeight: FontWeight.w500,
                            color: kTextDark,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Flexible(
                        flex: 2,
                        child: Text(
                          AccountInsightsHelper.supportEmail,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          textAlign: TextAlign.end,
                          style: appFont(
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                            color: kTextSecondary,
                          ),
                        ),
                      ),
                      const SizedBox(width: 6),
                      const Icon(Icons.north_east_rounded, size: 17, color: kTextSecondary),
                    ],
                  ),
          ),
        ),
      ),
    );
  }
}

/// Mở bottom sheet hỗ trợ & sao chép email liên hệ.
Future<void> showAccountSupportSheet(BuildContext context, {required bool isVi}) {
  return showEditorialSheet<void>(
    context: context,
    backgroundColor: kSurfaceWhite,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    ),
    builder: (ctx) => SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 22),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Center(
              child: Container(
                width: 38,
                height: 4,
                decoration: BoxDecoration(
                  color: kBorderColor,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              isVi ? 'Hỗ trợ & Góp ý' : 'Support & Feedback',
              style: appFont(
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              isVi
                  ? 'Cần trợ giúp về tài khoản, thông tin quán ăn hoặc góp ý trải nghiệm, vui lòng liên hệ đội ngũ PTC1 qua email:'
                  : 'Need help with your account, restaurant info, or feedback? Reach the PTC1 team via email:',
              style: appFont(
                fontSize: 14,
                color: kTextSecondary,
                height: 1.45,
              ),
            ),
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              decoration: BoxDecoration(
                color: kScaffoldBg,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: kBorderColor),
              ),
              child: Row(
                children: [
                  const Icon(Icons.mail_outline_rounded, size: 18, color: kTextDark),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      AccountInsightsHelper.supportEmail,
                      style: appFont(
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                        color: kTextDark,
                      ),
                    ),
                  ),
                  FilledButton.icon(
                    key: const ValueKey('account_support_copy_email_btn'),
                    style: FilledButton.styleFrom(
                      backgroundColor: kPrimary,
                      foregroundColor: kScaffoldBg,
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                    onPressed: () {
                      Clipboard.setData(
                        const ClipboardData(text: AccountInsightsHelper.supportEmail),
                      );
                      final messenger = ScaffoldMessenger.of(context);
                      Navigator.of(ctx).pop();
                      messenger.showSnackBar(
                        SnackBar(
                          content: Text(
                            isVi
                                ? 'Đã sao chép ${AccountInsightsHelper.supportEmail}'
                                : 'Copied ${AccountInsightsHelper.supportEmail}',
                          ),
                          backgroundColor: kPrimary,
                        ),
                      );
                    },
                    icon: const Icon(Icons.copy_rounded, size: 15),
                    label: Text(
                      isVi ? 'Sao chép' : 'Copy',
                      style: appFont(fontSize: 13, fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    ),
  );
}
