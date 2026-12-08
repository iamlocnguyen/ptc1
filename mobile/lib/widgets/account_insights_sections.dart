import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../theme/app_colors.dart';
import '../theme/app_typography.dart';
import '../utils/display_format.dart';
import 'app_animations.dart';
import 'editorial/editorial_image.dart';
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
  final double? budgetMealMax;
  final List<String> favoriteTags;

  const AccountPreferencesSnapshot({
    this.radiusKm,
    this.maxBudget,
    this.budgetMealMax,
    this.favoriteTags = const [],
  });

  const AccountPreferencesSnapshot.empty()
      : radiusKm = null,
        maxBudget = null,
        budgetMealMax = null,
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

/// Kế hoạch năng lượng & phân bổ bữa ăn tính từ hồ sơ thật khớp Backend (`REQ-117`).
class AccountNutritionPlan {
  final int dailyKcal;
  final int breakfastKcal;
  final int lunchKcal;
  final int dinnerKcal;
  final int snackKcal;
  final String effectiveGoal;
  final bool protectedFromDeficit;
  final String currentMealKey;

  const AccountNutritionPlan({
    required this.dailyKcal,
    required this.breakfastKcal,
    required this.lunchKcal,
    required this.dinnerKcal,
    required this.snackKcal,
    required this.effectiveGoal,
    required this.protectedFromDeficit,
    required this.currentMealKey,
  });
}

/// Trạng thái hoàn thiện hồ sơ thực khách cho SaaS Identity Header (`REQ-124`).
enum AccountProfileStatus {
  loading,
  unknown,
  complete,
  incomplete,
}

/// Bộ hàm thuần xử lý chuẩn hóa & hiển thị dữ liệu thật cho `AccountScreen` (S1–S11).
class AccountInsightsHelper {
  AccountInsightsHelper._();

  static const int historyWindowLimit = 50;
  static const String supportEmail = 'hotro@ptc1.vn';
  static const String emptyValue = '--';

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
  /// Nếu người dùng đã cấu hình thêm trần Bữa ăn tiết kiệm (`budgetMealMax`), nối thêm tóm tắt ngắn gọn.
  static String formatBudget(
    UserProfile? profile,
    AccountPreferencesSnapshot prefs, {
    required bool isVi,
  }) {
    final notSet = isVi ? 'Chưa thiết lập' : 'Not set';
    final budgetMeal = prefs.budgetMealMax;
    final budgetMealSuffix = (budgetMeal != null && budgetMeal.isFinite && budgetMeal > 0)
        ? (isVi
            ? ' · Tiết kiệm ≤ ${DisplayFormat.priceShort(budgetMeal)}'
            : ' · Budget ≤ ${DisplayFormat.priceShort(budgetMeal)}')
        : '';

    final maxBudget = prefs.maxBudget;
    if (maxBudget != null && maxBudget.isFinite && maxBudget > 0) {
      return '≤ ${DisplayFormat.priceShort(maxBudget)}$budgetMealSuffix';
    }

    final raw = profile?.budgetRange?.trim();
    if (raw == null || raw.isEmpty) {
      return budgetMealSuffix.isNotEmpty
          ? (isVi
              ? 'Tiết kiệm ≤ ${DisplayFormat.priceShort(budgetMeal!)}'
              : 'Budget ≤ ${DisplayFormat.priceShort(budgetMeal!)}')
          : notSet;
    }
    final lower = raw.toLowerCase();
    if (lower == 'budget' || lower.contains('tiết kiệm') || lower.contains('tiet kiem')) {
      return '${isVi ? 'Tiết kiệm (< 40k)' : 'Budget (< 40k)'}$budgetMealSuffix';
    }
    if (lower == 'moderate' || lower.contains('tầm trung') || lower.contains('vừa')) {
      return '${isVi ? 'Tầm trung (40k–100k)' : 'Moderate (40k–100k)'}$budgetMealSuffix';
    }
    if (lower == 'premium' || lower.contains('cao cấp') || lower.contains('cao cap')) {
      return '${isVi ? 'Cao cấp (> 100k)' : 'Premium (> 100k)'}$budgetMealSuffix';
    }
    final numeric = double.tryParse(raw.replaceAll(',', '').replaceAll('.', ''));
    if (numeric != null && numeric.isFinite && numeric > 0) {
      return '≤ ${DisplayFormat.priceShort(numeric)}$budgetMealSuffix';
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

  /// Tính TDEE & phân bổ calo bữa ăn khớp logic Backend (`Mifflin-St Jeor` + bảo vệ BMI < 18.5).
  static AccountNutritionPlan? calculateNutritionPlan(
    UserProfile? profile, {
    DateTime? now,
  }) {
    if (profile == null) return null;
    final h = profile.heightCm;
    final w = profile.weightKg;
    final birthYear = profile.birthYear;
    final genderRaw = profile.gender;
    if (h == null || w == null || birthYear == null || genderRaw == null) {
      return null;
    }
    if (!h.isFinite || !w.isFinite || h < 100.0 || h > 230.0 || w < 25.0 || w > 250.0) {
      return null;
    }
    final currentTime = now ?? DateTime.now();
    final age = currentTime.year - birthYear;
    if (age < 10 || age > 100) return null;

    final genderNorm = genderRaw.trim().toLowerCase();
    int? genderOffset;
    if (genderNorm == 'male' || genderNorm == 'nam') {
      genderOffset = 5;
    } else if (genderNorm == 'female' || genderNorm == 'nữ' || genderNorm == 'nu') {
      genderOffset = -161;
    }
    if (genderOffset == null) return null;

    final bmr = 10.0 * w + 6.25 * h - 5.0 * age + genderOffset;
    const palMap = <String, double>{
      'sedentary': 1.2,
      'light': 1.375,
      'moderate': 1.55,
      'active': 1.725,
      'very_active': 1.9,
    };
    final palKey = (profile.activityLevel ?? '').trim().toLowerCase();
    final pal = palMap[palKey] ?? 1.375;
    var tdee = bmr * pal;
    if (!tdee.isFinite || tdee <= 0) return null;

    final bmi = resolveValidBmi(profile) ?? (w / ((h / 100.0) * (h / 100.0)));
    final goalRaw = (profile.targetGoal ?? '').trim().toLowerCase();
    var effectiveGoal =
        (goalRaw == 'maintain' || goalRaw == 'lose_weight' || goalRaw == 'gain_muscle' || goalRaw == 'eat_healthy')
            ? goalRaw
            : 'maintain';

    var protectedFromDeficit = false;
    if (bmi < 18.5 && effectiveGoal == 'lose_weight') {
      effectiveGoal = 'maintain';
      protectedFromDeficit = true;
    }

    if (effectiveGoal == 'lose_weight') {
      tdee *= 0.85;
    } else if (effectiveGoal == 'gain_muscle') {
      tdee *= 1.10;
    }

    final daily = tdee.round();
    final minuteOfDay = currentTime.hour * 60 + currentTime.minute;
    final String currentMealKey;
    if (minuteOfDay >= 6 * 60 && minuteOfDay < 10 * 60) {
      currentMealKey = 'breakfast';
    } else if (minuteOfDay >= 10 * 60 && minuteOfDay < 14 * 60) {
      currentMealKey = 'lunch';
    } else if (minuteOfDay >= 17 * 60 && minuteOfDay < 23 * 60) {
      currentMealKey = 'dinner';
    } else {
      currentMealKey = 'snack';
    }

    return AccountNutritionPlan(
      dailyKcal: daily,
      breakfastKcal: (tdee * 0.25).round(),
      lunchKcal: (tdee * 0.35).round(),
      dinnerKcal: (tdee * 0.30).round(),
      snackKcal: (tdee * 0.10).round(),
      effectiveGoal: effectiveGoal,
      protectedFromDeficit: protectedFromDeficit,
      currentMealKey: currentMealKey,
    );
  }

  /// Quy đổi chỉ số BMI sang vị trí chuẩn `[0.0..1.0]` trên thanh tham chiếu Châu Á (`14..32`).
  static double? asianBmiProgress(double? bmi) {
    if (bmi == null || !bmi.isFinite || bmi <= 0) return null;
    return ((bmi - 14.0) / 18.0).clamp(0.03, 0.97);
  }

  /// Lọc trùng `UserHistoryItem` theo `restaurantId`, giữ lượt tương tác mới nhất (tối đa `maxItems`).
  static List<UserHistoryItem> dedupeRecentHistory(
    List<UserHistoryItem> items, {
    int maxItems = 8,
  }) {
    if (items.isEmpty || maxItems <= 0) return const [];
    final seen = <int>{};
    final out = <UserHistoryItem>[];
    for (final item in items) {
      if (item.restaurantId <= 0 || item.restaurantName.trim().isEmpty) continue;
      if (seen.add(item.restaurantId)) {
        out.add(item);
        if (out.length >= maxItems) break;
      }
    }
    return out;
  }

  /// Đếm số trường thể chất/dinh dưỡng cốt lõi còn thiếu thật (không bịa % hoàn thành).
  static int missingProfileFieldCount(UserProfile? profile) {
    var missing = 0;
    if (resolveValidBmi(profile) == null) missing++;
    if (profile?.birthYear == null) missing++;
    if (profile?.gender == null || profile!.gender!.trim().isEmpty) missing++;
    if (profile?.targetGoal == null || profile!.targetGoal!.trim().isEmpty) missing++;
    return missing;
  }

  /// Suy diễn trạng thái hồ sơ nhất quán cho header & badge SaaS (`REQ-124`, `DEC-014`).
  static AccountProfileStatus profileStatus(
    UserProfile? profile, {
    required bool isLoading,
    required bool hasError,
  }) {
    if (isLoading && profile == null) return AccountProfileStatus.loading;
    if (hasError && profile == null) return AccountProfileStatus.unknown;
    if (profile == null) return AccountProfileStatus.incomplete;
    final ok = profile.isOnboarded == true && missingProfileFieldCount(profile) == 0;
    return ok ? AccountProfileStatus.complete : AccountProfileStatus.incomplete;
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

    final inner = LayoutBuilder(
      builder: (context, constraints) {
        final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
        final maxVisibleTags = (textScale > 1.2 || constraints.maxWidth < 310) ? 2 : 3;
        final shownTags = tags.take(maxVisibleTags).toList();
        final extraTags = tags.length > maxVisibleTags ? tags.length - maxVisibleTags : 0;

        if (embedded) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.tune_rounded, size: 16, color: kTextDark),
                  const SizedBox(width: 6),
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
              const SizedBox(height: 5),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  _CompactTasteMetric(icon: Icons.payments_outlined, value: budgetText),
                  Text('·', style: appFont(fontSize: 12, color: kTextSecondary)),
                  _CompactTasteMetric(icon: Icons.local_fire_department_outlined, value: spicyText),
                  Text('·', style: appFont(fontSize: 12, color: kTextSecondary)),
                  _CompactTasteMetric(icon: Icons.radar_rounded, value: radiusText),
                ],
              ),
              if (shownTags.isNotEmpty) ...[
                const SizedBox(height: 5),
                Wrap(
                  spacing: 5,
                  runSpacing: 4,
                  children: [
                    for (final tag in shownTags)
                      ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 150),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                          decoration: BoxDecoration(
                            color: kScaffoldBg,
                            borderRadius: BorderRadius.circular(12),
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
                    if (extraTags > 0)
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                        decoration: BoxDecoration(
                          color: kPrimary,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          '+$extraTags',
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
                const SizedBox(height: 6),
                const Divider(height: 1, color: kBorderSubtle),
                InkWell(
                  key: const ValueKey('account_complete_bmi_cta'),
                  onTap: onCompleteBodyMetrics,
                  borderRadius: BorderRadius.circular(10),
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(minHeight: 44),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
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
                ),
              ],
            ],
          );
        }

        return Column(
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
                          isVi ? 'Bổ sung chiều cao & cân nặng để tính BMI' : 'Add height & weight to calculate BMI',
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
      },
    );

    if (embedded) {
      return InkWell(
        key: const ValueKey('account_editorial_taste_budget_card'),
        onTap: onEditPreferences,
        borderRadius: BorderRadius.circular(12),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 48),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 2),
            child: inner,
          ),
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

class _CompactTasteMetric extends StatelessWidget {
  final IconData icon;
  final String value;

  const _CompactTasteMetric({
    required this.icon,
    required this.value,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 13, color: kTextSecondary),
        const SizedBox(width: 4),
        Text(
          value,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: appFont(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: kTextDark,
          ),
        ),
      ],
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
  final bool embedded;
  final bool showRecentLabel;

  const AccountActivityStrip({
    super.key,
    required this.isVi,
    required this.savedRestaurantsCount,
    required this.savedDishesCount,
    required this.historySummary,
    required this.onOpenFavourites,
    required this.onOpenHistory,
    this.embedded = false,
    this.showRecentLabel = true,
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

    final tilesRow = embedded
        ? Container(
            decoration: BoxDecoration(
              color: kScaffoldBg,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: kBorderColor),
            ),
            child: IntrinsicHeight(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(
                    child: _ActivityTile(
                      key: const ValueKey('account_activity_saved_restaurants'),
                      label: isVi ? 'Quán đã lưu' : 'Saved spots',
                      value: AccountInsightsHelper.formatCountBadge(savedRestaurantsCount),
                      sub: isVi ? 'Địa điểm' : 'Places',
                      embedded: true,
                      onTap: onOpenFavourites,
                    ),
                  ),
                  const VerticalDivider(width: 1, thickness: 1, color: kBorderSubtle),
                  Expanded(
                    child: _ActivityTile(
                      key: const ValueKey('account_activity_saved_dishes'),
                      label: isVi ? 'Món đã lưu' : 'Saved dishes',
                      value: AccountInsightsHelper.formatCountBadge(savedDishesCount),
                      sub: isVi ? 'Thực đơn' : 'Menu items',
                      embedded: true,
                      onTap: onOpenFavourites,
                    ),
                  ),
                  const VerticalDivider(width: 1, thickness: 1, color: kBorderSubtle),
                  Expanded(
                    child: _ActivityTile(
                      key: const ValueKey('account_activity_history'),
                      label: isVi ? 'Khám phá' : 'Explored',
                      value: historyValue,
                      sub: historySub,
                      embedded: true,
                      onTap: onOpenHistory,
                    ),
                  ),
                ],
              ),
            ),
          )
        : IntrinsicHeight(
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
          );

    return Column(
      key: const ValueKey('account_editorial_activity_strip'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            if (embedded) ...[
              const Icon(Icons.insights_rounded, size: 16, color: kTextDark),
              const SizedBox(width: 6),
            ],
            Expanded(
              child: Text(
                isVi ? 'Hoạt động của bạn' : 'Your activity',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: embedded ? 14 : 15,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
            ),
            if (showRecentLabel) ...[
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
          ],
        ),
        const SizedBox(height: 8),
        tilesRow,
      ],
    );
  }
}

class _ActivityTile extends StatelessWidget {
  final String label;
  final String value;
  final String sub;
  final bool embedded;
  final VoidCallback onTap;

  const _ActivityTile({
    super.key,
    required this.label,
    required this.value,
    required this.sub,
    this.embedded = false,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final content = Column(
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
        SizedBox(height: embedded ? 2 : 4),
        FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            value,
            maxLines: 1,
            textAlign: TextAlign.center,
            style: appFont(
              fontSize: embedded ? 16 : 17,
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
    );

    return MediaQuery.withClampedTextScaling(
      maxScaleFactor: 1.15,
      child: embedded
          ? Material(
              type: MaterialType.transparency,
              child: InkWell(
                onTap: onTap,
                borderRadius: BorderRadius.circular(10),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 7),
                  child: content,
                ),
              ),
            )
          : EditorialSurface(
              borderRadius: 14,
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 9),
              onTap: onTap,
              child: content,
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
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 44),
            child: Padding(
              padding: EdgeInsets.symmetric(
                horizontal: compact ? 12 : 14,
                vertical: compact ? 10 : 13.5,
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

/// Khối Mục tiêu Calo/ngày, phân bổ theo bữa & thanh thang BMI Châu Á (`REQ-117`).
class AccountNutritionPlanSection extends StatelessWidget {
  final bool isVi;
  final double? bmi;
  final AccountNutritionPlan? plan;
  final VoidCallback onCompleteProfile;

  const AccountNutritionPlanSection({
    super.key,
    required this.isVi,
    required this.bmi,
    required this.plan,
    required this.onCompleteProfile,
  });

  @override
  Widget build(BuildContext context) {
    final bmiProgress = AccountInsightsHelper.asianBmiProgress(bmi);
    if (plan == null && bmiProgress == null) {
      return const SizedBox.shrink();
    }

    return Column(
      key: const ValueKey('account_nutrition_plan_section'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (bmiProgress != null) ...[
          _AsianBmiScaleBar(isVi: isVi, progress: bmiProgress),
          if (plan != null) const SizedBox(height: 8),
        ],
        if (plan != null) ...[
          LayoutBuilder(
            builder: (context, constraints) {
              final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
              final compactRow = constraints.maxWidth >= 320 && textScale <= 1.15;

              final mealRow = Row(
                children: [
                  Expanded(
                    child: _MealCaloriePill(
                      label: isVi ? 'Sáng' : 'Breakfast',
                      kcal: plan!.breakfastKcal,
                      active: plan!.currentMealKey == 'breakfast',
                      compact: compactRow,
                    ),
                  ),
                  const SizedBox(width: 5),
                  Expanded(
                    child: _MealCaloriePill(
                      label: isVi ? 'Trưa' : 'Lunch',
                      kcal: plan!.lunchKcal,
                      active: plan!.currentMealKey == 'lunch',
                      compact: compactRow,
                    ),
                  ),
                  const SizedBox(width: 5),
                  Expanded(
                    child: _MealCaloriePill(
                      label: isVi ? 'Tối' : 'Dinner',
                      kcal: plan!.dinnerKcal,
                      active: plan!.currentMealKey == 'dinner',
                      compact: compactRow,
                    ),
                  ),
                ],
              );

              if (compactRow) {
                return IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      ConstrainedBox(
                        constraints: const BoxConstraints(minWidth: 96, maxWidth: 112),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
                          decoration: BoxDecoration(
                            color: kScaffoldBg,
                            borderRadius: BorderRadius.circular(11),
                            border: Border.all(color: kBorderColor),
                          ),
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  const Icon(
                                    Icons.local_fire_department_outlined,
                                    size: 13,
                                    color: kPrimary,
                                  ),
                                  const SizedBox(width: 3),
                                  Flexible(
                                    child: Text(
                                      isVi ? 'Mục tiêu' : 'Target',
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: appFont(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w500,
                                        color: kTextSecondary,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 1),
                              FittedBox(
                                fit: BoxFit.scaleDown,
                                alignment: Alignment.centerLeft,
                                child: Text(
                                  '${plan!.dailyKcal} kcal/${isVi ? 'ngày' : 'day'}',
                                  key: const ValueKey('account_daily_kcal_value'),
                                  maxLines: 1,
                                  style: appFont(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w700,
                                    color: kPrimary,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Expanded(child: mealRow),
                    ],
                  ),
                );
              }

              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.local_fire_department_outlined, size: 16, color: kTextDark),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          isVi ? 'Mục tiêu năng lượng' : 'Daily calorie target',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: kTextDark,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        '${plan!.dailyKcal} kcal/${isVi ? 'ngày' : 'day'}',
                        key: const ValueKey('account_daily_kcal_value'),
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: kPrimary,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 7),
                  mealRow,
                ],
              );
            },
          ),
          if (plan!.protectedFromDeficit) ...[
            const SizedBox(height: 5),
            Text(
              isVi
                  ? 'Đã giữ mức duy trì để bảo vệ thể trạng (BMI < 18.5)'
                  : 'Kept at maintenance calories to protect underweight BMI',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kAmberGold,
              ),
            ),
          ],
        ] else ...[
          const SizedBox(height: 4),
          InkWell(
            key: const ValueKey('account_complete_calorie_cta'),
            onTap: onCompleteProfile,
            borderRadius: BorderRadius.circular(10),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 44),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  children: [
                    const Icon(Icons.bolt_outlined, size: 15, color: kAmberGold),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        isVi
                            ? 'Bổ sung giới tính & năm sinh để tính mục tiêu Calo'
                            : 'Add gender & birth year to compute daily calories',
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: appFont(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: kTextDark,
                        ),
                      ),
                    ),
                    const Icon(Icons.arrow_forward_rounded, size: 15, color: kTextSecondary),
                  ],
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}

class _AsianBmiScaleBar extends StatelessWidget {
  final bool isVi;
  final double progress;

  const _AsianBmiScaleBar({
    required this.isVi,
    required this.progress,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final markerLeft = ((width - 10) * progress).clamp(0.0, width - 10);
            return SizedBox(
              height: 14,
              child: Stack(
                alignment: Alignment.centerLeft,
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(6),
                    child: Row(
                      children: [
                        Expanded(
                          flex: 25,
                          child: Container(height: 5, color: kAmberGold.withValues(alpha: 0.45)),
                        ),
                        Expanded(
                          flex: 25,
                          child: Container(height: 5, color: kBadgeGreen.withValues(alpha: 0.72)),
                        ),
                        Expanded(
                          flex: 25,
                          child: Container(height: 5, color: kAmberGold.withValues(alpha: 0.8)),
                        ),
                        Expanded(
                          flex: 25,
                          child: Container(height: 5, color: kBadgeRed.withValues(alpha: 0.75)),
                        ),
                      ],
                    ),
                  ),
                  Positioned(
                    left: markerLeft,
                    child: Container(
                      width: 10,
                      height: 10,
                      decoration: BoxDecoration(
                        color: kPrimary,
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.white, width: 2),
                        boxShadow: kCardShadow,
                      ),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
        const SizedBox(height: 2),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerLeft,
                child: Text(
                  isVi ? 'Gầy' : 'Low',
                  maxLines: 1,
                  style: appFont(fontSize: 12, color: kTextSecondary),
                ),
              ),
            ),
            const SizedBox(width: 6),
            Flexible(
              flex: 2,
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  isVi ? 'Chuẩn (18.5–22.9)' : 'Normal (18.5–22.9)',
                  maxLines: 1,
                  textAlign: TextAlign.center,
                  style: appFont(fontSize: 12, fontWeight: FontWeight.w600, color: kTextDark),
                ),
              ),
            ),
            const SizedBox(width: 6),
            Flexible(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerRight,
                child: Text(
                  isVi ? 'Cao' : 'High',
                  maxLines: 1,
                  style: appFont(fontSize: 12, color: kTextSecondary),
                ),
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _MealCaloriePill extends StatelessWidget {
  final String label;
  final int kcal;
  final bool active;
  final bool compact;

  const _MealCaloriePill({
    required this.label,
    required this.kcal,
    required this.active,
    this.compact = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 4 : 6,
        vertical: compact ? 5 : 7,
      ),
      decoration: BoxDecoration(
        color: active ? kPrimary : kScaffoldBg,
        borderRadius: BorderRadius.circular(11),
        border: Border.all(color: active ? kPrimary : kBorderColor),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w500,
              color: active ? Colors.white.withValues(alpha: 0.85) : kTextSecondary,
            ),
          ),
          const SizedBox(height: 1),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              '$kcal kcal',
              maxLines: 1,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: active ? Colors.white : kTextDark,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Dải preview "Xem & chỉ đường gần đây" từ dữ liệu thật `UserHistory` (`REQ-117`).
class AccountRecentHistoryStrip extends StatelessWidget {
  final bool isVi;
  final AccountLoadStatus status;
  final List<UserHistoryItem> items;
  final ValueChanged<UserHistoryItem> onSelectItem;
  final VoidCallback onSeeAll;
  final bool embedded;

  const AccountRecentHistoryStrip({
    super.key,
    required this.isVi,
    required this.status,
    required this.items,
    required this.onSelectItem,
    required this.onSeeAll,
    this.embedded = false,
  });

  @override
  Widget build(BuildContext context) {
    if (status == AccountLoadStatus.empty ||
        status == AccountLoadStatus.error ||
        (status == AccountLoadStatus.data && items.isEmpty)) {
      return const SizedBox.shrink();
    }

    final textScale = (MediaQuery.textScalerOf(context).scale(14) / 14).clamp(1.0, 1.35);
    final stripHeight = embedded ? (68 * textScale).ceilToDouble() : (102 * textScale).ceilToDouble();
    final cardWidth = embedded ? 196.0 : 224.0;
    final imageSize = embedded ? 50.0 : 76.0;

    return Column(
      key: const ValueKey('account_recent_history_strip'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Expanded(
              child: Text(
                isVi ? 'Gần đây bạn đã xem' : 'Recently explored',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: embedded ? 13 : 15,
                  fontWeight: embedded ? FontWeight.w600 : FontWeight.w700,
                  color: kTextDark,
                ),
              ),
            ),
            TextButton(
              key: const ValueKey('account_recent_history_see_all'),
              onPressed: onSeeAll,
              style: TextButton.styleFrom(
                foregroundColor: kPrimary,
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                minimumSize: const Size(44, 44),
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
              child: Text(
                isVi ? 'Tất cả' : 'See all',
                style: appFont(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: kPrimary,
                ),
              ),
            ),
          ],
        ),
        SizedBox(height: embedded ? 4 : 6),
        SizedBox(
          height: stripHeight,
          child: status == AccountLoadStatus.loading
              ? ListView.separated(
                  scrollDirection: Axis.horizontal,
                  physics: const NeverScrollableScrollPhysics(),
                  itemCount: 3,
                  separatorBuilder: (_, __) => const SizedBox(width: 8),
                  itemBuilder: (_, __) => ShimmerLoadingWrapper(
                    isLoading: true,
                    child: Container(
                      width: cardWidth,
                      decoration: BoxDecoration(
                        color: kSurfaceMuted,
                        borderRadius: BorderRadius.circular(embedded ? 12 : 14),
                        border: Border.all(color: kBorderColor),
                      ),
                    ),
                  ),
                )
              : MouseDraggable(
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    physics: const BouncingScrollPhysics(),
                    itemCount: items.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 8),
                    itemBuilder: (context, idx) {
                      final item = items[idx];
                      final isRoute = item.actionType.trim().toLowerCase() == 'click_route' ||
                          item.actionType.trim().toLowerCase() == 'route' ||
                          item.actionType.trim().toLowerCase() == 'directions';
                      final ratingVal = DisplayFormat.rating(item.restaurantRating);

                      final cardBody = Row(
                        children: [
                          EditorialImage(
                            imageUrl: item.safeRestaurantImageUrl,
                            width: imageSize,
                            height: imageSize,
                            borderRadius: BorderRadius.circular(embedded ? 8 : 10),
                            fallbackIcon: Icons.storefront_outlined,
                            semanticLabel: item.restaurantName,
                          ),
                          SizedBox(width: embedded ? 8 : 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Text(
                                  DisplayFormat.restaurantName(item.restaurantName),
                                  maxLines: embedded ? 1 : 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: appFont(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w700,
                                    color: kTextDark,
                                    height: 1.2,
                                  ),
                                ),
                                SizedBox(height: embedded ? 3 : 5),
                                Row(
                                  children: [
                                    Icon(
                                      isRoute ? Icons.directions_rounded : Icons.visibility_outlined,
                                      size: 13,
                                      color: kTextSecondary,
                                    ),
                                    const SizedBox(width: 3),
                                    Flexible(
                                      child: Text(
                                        isRoute ? (isVi ? 'Đã chỉ đường' : 'Routed') : (isVi ? 'Đã xem' : 'Viewed'),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: appFont(
                                          fontSize: 12,
                                          fontWeight: FontWeight.w500,
                                          color: kTextSecondary,
                                        ),
                                      ),
                                    ),
                                    if (ratingVal != null) ...[
                                      const SizedBox(width: 6),
                                      const Icon(Icons.star_rounded, size: 13, color: kAmberGold),
                                      const SizedBox(width: 2),
                                      Text(
                                        ratingVal,
                                        style: appFont(
                                          fontSize: 12,
                                          fontWeight: FontWeight.w700,
                                          color: kTextDark,
                                        ),
                                      ),
                                    ],
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ],
                      );

                      return SizedBox(
                        width: cardWidth,
                        child: embedded
                            ? Material(
                                color: kScaffoldBg,
                                borderRadius: BorderRadius.circular(12),
                                child: InkWell(
                                  key: ValueKey('account_recent_history_item_${item.restaurantId}'),
                                  onTap: () => onSelectItem(item),
                                  borderRadius: BorderRadius.circular(12),
                                  child: Container(
                                    padding: const EdgeInsets.all(7),
                                    decoration: BoxDecoration(
                                      borderRadius: BorderRadius.circular(12),
                                      border: Border.all(color: kBorderColor),
                                    ),
                                    child: cardBody,
                                  ),
                                ),
                              )
                            : EditorialSurface(
                                key: ValueKey('account_recent_history_item_${item.restaurantId}'),
                                borderRadius: 14,
                                padding: const EdgeInsets.all(10),
                                onTap: () => onSelectItem(item),
                                child: cardBody,
                              ),
                      );
                    },
                  ),
                ),
        ),
      ],
    );
  }
}

/// Thẻ giới thiệu quyền lợi cá nhân hóa dành cho Khách vãng lai (`REQ-117`).
class AccountGuestBenefitsCard extends StatelessWidget {
  final bool isVi;
  final VoidCallback onLoginTap;

  const AccountGuestBenefitsCard({
    super.key,
    required this.isVi,
    required this.onLoginTap,
  });

  @override
  Widget build(BuildContext context) {
    final items = <(IconData, String)>[
      (
        Icons.local_fire_department_outlined,
        isVi ? 'Tính mục tiêu Calo & bữa ăn theo thể trạng' : 'Daily calorie & meal plan for your body',
      ),
      (
        Icons.no_meals_outlined,
        isVi ? 'Tự động lọc món chứa thành phần dị ứng' : 'Filter out allergens automatically',
      ),
      (
        Icons.bookmark_outline_rounded,
        isVi ? 'Lưu quán, món ngon & đồng bộ lịch sử xem' : 'Save favourite spots, dishes & history',
      ),
    ];

    return EditorialSurface(
      key: const ValueKey('account_guest_benefits_card'),
      borderRadius: 16,
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
      onTap: onLoginTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            isVi ? 'Đặc quyền thành viên' : 'Member benefits',
            style: appFont(
              fontSize: 14,
              fontWeight: FontWeight.w700,
              color: kTextDark,
            ),
          ),
          const SizedBox(height: 8),
          for (var i = 0; i < items.length; i++) ...[
            Row(
              children: [
                Icon(items[i].$1, size: 16, color: kPrimary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    items[i].$2,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: kTextSecondary,
                    ),
                  ),
                ),
              ],
            ),
            if (i < items.length - 1) const SizedBox(height: 6),
          ],
        ],
      ),
    );
  }
}
