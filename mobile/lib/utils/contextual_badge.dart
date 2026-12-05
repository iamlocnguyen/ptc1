import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';

/// Vị trí hiển thị nhãn ngữ cảnh trên các thẻ quán ăn và món ăn.
enum BadgeSlot {
  exploreFeatured,
  exploreNutrition,
  exploreCritic,
  exploreBudget,
  favouriteDish,
  favouriteRestaurant,
  searchRestaurant,
  homeDishChip,
  homeRestaurantCard,
  menuItem,
}

/// Phân loại nhãn ngữ cảnh chuẩn hóa toàn ứng dụng.
enum BadgeKind {
  topFavorite,
  highScore,
  license,
  calories,
  saving,
  bestSeller,
}

/// Mật độ hiển thị của nhãn (compact cho chip nhỏ, regular cho thẻ chuẩn).
enum BadgeDensity {
  compact,
  regular,
}

/// Bề mặt đặt nhãn: nổi trên ảnh hoặc nằm cùng dòng metadata.
enum BadgeSurface {
  imageOverlay,
  inline,
}

/// Dữ liệu nhãn ngữ cảnh kèm danh sách biến thể từ đầy đủ -> rút gọn (không cắt mất số).
class ContextualBadge {
  final BadgeKind kind;
  final List<String> variants;
  final String semanticsLabel;
  final IconData? icon;
  final bool isIconOnly;

  const ContextualBadge({
    required this.kind,
    required this.variants,
    String? semanticsLabel,
    this.icon,
    this.isIconOnly = false,
  }) : semanticsLabel = semanticsLabel ?? '';

  /// Biến thể ưu tiên đầu tiên (đầy đủ nhất).
  String get label => variants.isNotEmpty ? variants.first : '';

  /// Biến thể ngắn nhất dùng khi không gian cực hẹp.
  String get compactLabel => variants.isNotEmpty ? variants.last : '';

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is ContextualBadge &&
          runtimeType == other.runtimeType &&
          kind == other.kind &&
          _listEquals(variants, other.variants) &&
          semanticsLabel == other.semanticsLabel &&
          icon == other.icon &&
          isIconOnly == other.isIconOnly;

  @override
  int get hashCode => Object.hash(
        kind,
        Object.hashAll(variants),
        semanticsLabel,
        icon,
        isIconOnly,
      );

  static bool _listEquals(List<String> a, List<String> b) {
    if (a.length != b.length) return false;
    for (var i = 0; i < a.length; i++) {
      if (a[i] != b[i]) return false;
    }
    return true;
  }
}

/// Đầu vào thuần dữ liệu thật cho [ContextualBadgeResolver] (không mock, kiểm tra biên an toàn).
class BadgeInput {
  final num? calories;
  final double? rating;
  final int? reviewCount;
  final double? recommendationScore;
  final List<String> serverBadges;
  final bool isBestSeller;
  final bool selectedByServer;
  final int? rank;
  final num? price;
  final double? adminRating;
  final List<String> serviceLicenses;

  const BadgeInput({
    this.calories,
    this.rating,
    this.reviewCount,
    this.recommendationScore,
    this.serverBadges = const [],
    this.isBestSeller = false,
    this.selectedByServer = false,
    this.rank,
    this.price,
    this.adminRating,
    this.serviceLicenses = const [],
  });

  factory BadgeInput.fromRestaurant(
    Restaurant r, {
    bool selectedByServer = false,
    int? rank,
  }) {
    final rec = r.recommendation;
    final dish = rec?.featuredDish;
    return BadgeInput(
      calories: dish?.calories,
      rating: r.rating,
      reviewCount: r.reviewsCount,
      recommendationScore: rec?.score,
      serverBadges: rec?.badges ?? const [],
      isBestSeller: dish?.bestSeller ?? false,
      selectedByServer: selectedByServer,
      rank: rank,
      price: dish?.price,
      adminRating: r.adminRating,
      serviceLicenses: r.serviceLicenses,
    );
  }

  factory BadgeInput.fromDish(
    Dish d, {
    Restaurant? restaurant,
    bool selectedByServer = false,
  }) {
    final rec = restaurant?.recommendation;
    return BadgeInput(
      calories: d.calories,
      rating: restaurant?.rating,
      reviewCount: restaurant?.reviewsCount,
      recommendationScore: rec?.score,
      serverBadges: rec?.badges ?? const [],
      isBestSeller: d.bestSeller,
      selectedByServer: selectedByServer,
      price: d.price,
    );
  }

  factory BadgeInput.fromFavouriteDish(FavouriteDish fav) {
    final d = fav.dish;
    return BadgeInput(
      calories: d?.calories,
      isBestSeller: d?.bestSeller ?? false,
      price: d?.price,
    );
  }
}

/// Bộ giải quyết nhãn ngữ cảnh thuần Dart (section-driven + data-gated + metric-backed).
abstract final class ContextualBadgeResolver {
  static const double minHighScoreRating = 4.5;
  static const int minHighScoreReviews = 5;
  static const int maxPlausibleKcal = 5000;
  static const num maxPlausiblePrice = 1000000000;

  static ContextualBadge? resolve(
    BadgeSlot slot,
    BadgeInput input, {
    BadgeDensity density = BadgeDensity.regular,
  }) {
    switch (slot) {
      case BadgeSlot.exploreFeatured:
        return _featured(input);
      case BadgeSlot.exploreNutrition:
        return _calories(input, density);
      case BadgeSlot.exploreCritic:
        return _critic(input);
      case BadgeSlot.exploreBudget:
        return _budget(input);
      case BadgeSlot.homeRestaurantCard:
        // Tuân thủ demo_ui_fixes_test.dart: không gắn nhãn text đè lên thẻ quán HomeScreen.
        return null;
      case BadgeSlot.homeDishChip:
        return input.isBestSeller ? _bestSeller(iconOnly: true) : null;
      case BadgeSlot.favouriteRestaurant:
      case BadgeSlot.searchRestaurant:
      case BadgeSlot.menuItem:
        return _generalScore(input);
      case BadgeSlot.favouriteDish:
        return _generalScore(input) ??
            (input.isBestSeller ? _bestSeller() : null) ??
            _calories(input, density);
    }
  }

  /// Định dạng điểm đánh giá thang 5 hợp lệ (`0 < r <= 5.0`), loại bỏ `NaN`/âm/`0.0`/`> 5`.
  static String? formatScore(double? raw) {
    if (raw == null || !raw.isFinite || raw <= 0 || raw > 5.0) return null;
    final formatted = raw.toStringAsFixed(1);
    return formatted == '0.0' ? null : formatted;
  }

  /// Định dạng giá rút gọn làm tròn lên cho nhãn `"Chỉ 25k"` (không hạ giá thật, giữ nguyên `DisplayFormat.priceShort`).
  static String? compactPrice(num? price) {
    if (price == null || !price.isFinite || price < 1 || price > maxPlausiblePrice) {
      return null;
    }
    final v = price.ceil();
    if (v < 1000) return '$vđ';

    String formatTenths(int tenths, String unit) {
      final whole = tenths ~/ 10;
      final frac = tenths % 10;
      return frac == 0 ? '$whole$unit' : '$whole,$frac$unit';
    }

    final hundreds = (v + 99) ~/ 100;
    if (hundreds < 10000) {
      return formatTenths(hundreds, 'k');
    }
    final hundredThousands = (v + 99999) ~/ 100000;
    return formatTenths(hundredThousands, 'tr');
  }

  /// Kiểm tra lượng calo hợp lệ (`1..5000` kcal).
  static int? validCalories(num? raw) {
    if (raw == null || !raw.isFinite || raw <= 0 || raw > maxPlausibleKcal) {
      return null;
    }
    final rounded = raw.round();
    return rounded > 0 && rounded <= maxPlausibleKcal ? rounded : null;
  }

  /// Kiểm tra ngưỡng điểm cao hợp lệ từ dữ liệu thật (từ chối `NaN`, âm, `> 5.0`, `< 4.5` hoặc ít đánh giá).
  static bool isHighScore(BadgeInput input) {
    final rating = input.rating;
    final reviews = input.reviewCount ?? 0;
    if (rating != null &&
        rating.isFinite &&
        rating >= minHighScoreRating &&
        rating <= 5.0 &&
        reviews >= minHighScoreReviews) {
      return true;
    }
    if (_hasServerHighScore(input.serverBadges)) {
      if (rating == null || (rating.isFinite && rating >= 4.0 && rating <= 5.0)) {
        return true;
      }
    }
    return false;
  }

  static bool _hasServerHighScore(List<String> serverBadges) {
    for (final raw in serverBadges) {
      final norm = raw.trim().toLowerCase();
      if (norm.contains('điểm cao') ||
          norm.contains('đánh giá cao') ||
          norm.contains('top rated')) {
        return true;
      }
    }
    return false;
  }

  static bool _hasAttp(List<String> licenses) {
    return licenses.any((e) => e.trim().toUpperCase() == 'ATTP');
  }

  static ContextualBadge _scoreBadge(String scoreStr, {bool isAdmin = false}) {
    final full = trArgs('badge_score_value', {'score': scoreStr});
    final semantics = isAdmin
        ? trArgs('badge_admin_score_value', {'score': scoreStr})
        : full;
    return ContextualBadge(
      kind: BadgeKind.highScore,
      variants: [full, '$scoreStr/5', scoreStr],
      semanticsLabel: semantics,
      icon: Icons.star_rounded,
    );
  }

  static ContextualBadge? _generalScore(BadgeInput input) {
    if (!isHighScore(input)) return null;
    final s = formatScore(input.rating);
    if (s != null) return _scoreBadge(s);
    final label = tr('badge_high_score_label');
    return ContextualBadge(
      kind: BadgeKind.highScore,
      variants: [label],
      semanticsLabel: label,
      icon: Icons.star_rounded,
    );
  }

  static ContextualBadge? _critic(BadgeInput input) {
    if (!input.selectedByServer) return _generalScore(input);

    final adminStr = formatScore(input.adminRating);
    if (adminStr != null) {
      return _scoreBadge(adminStr, isAdmin: true);
    }

    final userStr = formatScore(input.rating);
    if (userStr != null) {
      return _scoreBadge(userStr);
    }

    if (_hasAttp(input.serviceLicenses)) {
      final attp = tr('badge_attp');
      return ContextualBadge(
        kind: BadgeKind.license,
        variants: [attp, 'ATTP'],
        semanticsLabel: attp,
        icon: Icons.verified_outlined,
      );
    }

    final fallback = tr('badge_high_score_label');
    return ContextualBadge(
      kind: BadgeKind.highScore,
      variants: [fallback],
      semanticsLabel: fallback,
      icon: Icons.star_rounded,
    );
  }

  static ContextualBadge _budget(BadgeInput input) {
    final p = compactPrice(input.price);
    if (p == null) {
      final label = tr('badge_saving');
      return ContextualBadge(
        kind: BadgeKind.saving,
        variants: [label],
        semanticsLabel: label,
        icon: Icons.local_offer_outlined,
      );
    }
    final full = trArgs('badge_budget_price', {'price': p});
    return ContextualBadge(
      kind: BadgeKind.saving,
      variants: [full, p],
      semanticsLabel: full,
      icon: Icons.local_offer_outlined,
    );
  }

  static ContextualBadge _featured(BadgeInput input) {
    final rank = input.rank;
    if (rank == null || rank < 1) {
      final top = tr('badge_top_favorite');
      return ContextualBadge(
        kind: BadgeKind.topFavorite,
        variants: [top, 'Top'],
        semanticsLabel: top,
        icon: Icons.favorite_rounded,
      );
    }

    final s = formatScore(input.rating);
    if (s == null) {
      return ContextualBadge(
        kind: BadgeKind.topFavorite,
        variants: ['Top #$rank'],
        semanticsLabel: 'Top #$rank',
        icon: Icons.favorite_rounded,
      );
    }

    final full = 'Top #$rank · $s★';
    return ContextualBadge(
      kind: BadgeKind.topFavorite,
      variants: [full, '#$rank · $s★', 'Top #$rank'],
      semanticsLabel: 'Top #$rank, ${trArgs('badge_score_value', {'score': s})}',
      icon: Icons.favorite_rounded,
    );
  }

  static ContextualBadge? _calories(BadgeInput input, BadgeDensity density) {
    final c = validCalories(input.calories);
    if (c == null) return null;
    final regular = trArgs('badge_kcal_unit', {'kcal': '$c'});
    final compact = trArgs('badge_compact_kcal', {'kcal': '$c'});
    return ContextualBadge(
      kind: BadgeKind.calories,
      variants: density == BadgeDensity.compact ? [compact] : [regular, compact],
      semanticsLabel: regular,
      icon: Icons.local_fire_department_rounded,
    );
  }

  static ContextualBadge _bestSeller({bool iconOnly = false}) {
    final label = tr('badge_bestseller');
    return ContextualBadge(
      kind: BadgeKind.bestSeller,
      variants: [label],
      semanticsLabel: label,
      icon: Icons.local_fire_department_rounded,
      isIconOnly: iconOnly,
    );
  }
}
