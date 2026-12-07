import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/utils/contextual_badge.dart';
import 'package:mobile/widgets/editorial/contextual_badge_pill.dart';

void main() {
  setUpAll(() async {
    final loader = FontLoader('BeVietnamPro')
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-SemiBold.ttf'));
    await loader.load();
  });

  setUp(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  tearDown(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('ContextualBadgeResolver — Metric-Backed Badges (Happy Path & S1-S11)', () {
    test('Happy Path: Each Explore section resolves metric-backed labels', () {
      const fullInput = BadgeInput(
        calories: 520,
        rating: 4.8,
        adminRating: 4.9,
        reviewCount: 40,
        price: 25000,
        rank: 1,
        selectedByServer: true,
      );

      final featured = ContextualBadgeResolver.resolve(BadgeSlot.exploreFeatured, fullInput);
      final nutrition = ContextualBadgeResolver.resolve(BadgeSlot.exploreNutrition, fullInput);
      final critic = ContextualBadgeResolver.resolve(BadgeSlot.exploreCritic, fullInput);
      final budget = ContextualBadgeResolver.resolve(BadgeSlot.exploreBudget, fullInput);

      expect(featured?.kind, BadgeKind.topFavorite);
      expect(featured?.variants, ['#1 · 4.8★', '#1']);

      expect(nutrition?.kind, BadgeKind.calories);
      expect(nutrition?.variants, ['520 kcal', '520kcal']);

      // Critic prioritizes adminRating when valid (compact format without '/5' per REQ-131)
      expect(critic?.kind, BadgeKind.highScore);
      expect(critic?.variants, ['4.9']);
      expect(critic?.semanticsLabel, 'Điểm thẩm định 4.9/5');

      expect(budget, isNull);
    });

    test('S1 & S2: Invalid/null/zero/negative/over-limit/NaN calories return null', () {
      for (final invalidCal in [null, 0, -1, -250, 5001, 99999, double.nan, double.infinity, 0.2]) {
        final badge = ContextualBadgeResolver.resolve(
          BadgeSlot.exploreNutrition,
          BadgeInput(calories: invalidCal),
        );
        expect(badge, isNull, reason: 'calories=$invalidCal must produce null');
      }

      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreNutrition,
          const BadgeInput(calories: 1),
        )?.label,
        '1 kcal',
      );
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreNutrition,
          const BadgeInput(calories: 5000),
        )?.label,
        '5000 kcal',
      );
    });

    test('S2 & S3: Rating boundary & unverified reviews in generic slots vs critic fallback chain', () {
      const invalidInputs = [
        BadgeInput(rating: null, reviewCount: 50),
        BadgeInput(rating: double.nan, reviewCount: 50),
        BadgeInput(rating: -1.0, reviewCount: 50),
        BadgeInput(rating: 0.0, reviewCount: 50),
        BadgeInput(rating: 4.49, reviewCount: 100),
        BadgeInput(rating: 4.5, reviewCount: 4),
        BadgeInput(rating: 5.01, reviewCount: 20),
      ];

      for (final input in invalidInputs) {
        expect(ContextualBadgeResolver.resolve(BadgeSlot.searchRestaurant, input), isNull);
        expect(ContextualBadgeResolver.resolve(BadgeSlot.favouriteRestaurant, input), isNull);
      }

      // Valid boundary: 4.5 with 5 reviews -> 4.5/5
      final valid = ContextualBadgeResolver.resolve(
        BadgeSlot.searchRestaurant,
        const BadgeInput(rating: 4.5, reviewCount: 5),
      );
      expect(valid?.kind, BadgeKind.highScore);
      expect(valid?.variants, ['4.5/5', '4.5']);

      // Critic fallback chain: adminRating -> rating -> exact ATTP -> Điểm cao
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreCritic,
          const BadgeInput(adminRating: double.nan, rating: 4.4, selectedByServer: true),
        )?.variants,
        ['4.4'],
      );
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreCritic,
          const BadgeInput(selectedByServer: true, serviceLicenses: ['ATTP']),
        )?.variants,
        ['ATTP'],
      );
      // Non-exact ATTP string does not match
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreCritic,
          const BadgeInput(selectedByServer: true, serviceLicenses: ['Không ATTP', '']),
        )?.variants,
        ['Điểm cao'],
      );
      // ATTP never leaks into general slots
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.searchRestaurant,
          const BadgeInput(serviceLicenses: ['ATTP'], rating: 4.1, reviewCount: 10),
        ),
        isNull,
      );
    });

    test('S4, S5 & S6: Budget price formatting ceiling boundaries and never leaks kcal', () {
      expect(ContextualBadgeResolver.compactPrice(999), '999đ');
      expect(ContextualBadgeResolver.compactPrice(1000), '1k');
      expect(ContextualBadgeResolver.compactPrice(25000), '25k');
      expect(ContextualBadgeResolver.compactPrice(25550), '25,6k');
      expect(ContextualBadgeResolver.compactPrice(999901), '1tr');
      expect(ContextualBadgeResolver.compactPrice(1250000), '1,3tr');
      expect(ContextualBadgeResolver.compactPrice(null), isNull);
      expect(ContextualBadgeResolver.compactPrice(0), isNull);
      expect(ContextualBadgeResolver.compactPrice(-100), isNull);
      expect(ContextualBadgeResolver.compactPrice(double.nan), isNull);
      expect(ContextualBadgeResolver.compactPrice(1000000001), isNull);

      // exploreBudget always returns null (no overlay badge on Bữa ăn tiết kiệm)
      for (final p in [null, 0, -50, double.nan, 25000]) {
        final budgetBadge = ContextualBadgeResolver.resolve(
          BadgeSlot.exploreBudget,
          BadgeInput(price: p, calories: 480, rating: 4.9, reviewCount: 50),
        );
        expect(budgetBadge, isNull);
      }
    });

    test('REQ-131 (S1-S3): formatScoreCompact & exploreCritic omit /5 and trailing .0 while preserving slot isolation', () {
      // Whole numbers strip '.0'; decimals keep 1 digit; rounding consistent with formatScore
      expect(ContextualBadgeResolver.formatScoreCompact(5.0), '5');
      expect(ContextualBadgeResolver.formatScoreCompact(4.0), '4');
      expect(ContextualBadgeResolver.formatScoreCompact(4.96), '5');
      expect(ContextualBadgeResolver.formatScoreCompact(4.95), '5');
      expect(ContextualBadgeResolver.formatScoreCompact(4.94), '4.9');
      expect(ContextualBadgeResolver.formatScoreCompact(4.8), '4.8');
      expect(ContextualBadgeResolver.formatScoreCompact(4.85), '4.8');
      expect(ContextualBadgeResolver.formatScoreCompact(0.05), '0.1');

      // S1/S2: Invalid/out-of-range values never produce '0' or '5'
      for (final invalid in [
        null,
        double.nan,
        double.infinity,
        double.negativeInfinity,
        0.0,
        -0.0,
        -1.0,
        0.04,
        5.0001,
        5.04,
        10.0,
      ]) {
        expect(
          ContextualBadgeResolver.formatScoreCompact(invalid),
          isNull,
          reason: 'invalid=$invalid must return null',
        );
      }

      // exploreCritic with 5.0 -> ['5'] + semantics preserves '/5' scale
      final perfectAdmin = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreCritic,
        const BadgeInput(adminRating: 5.0, selectedByServer: true),
      );
      expect(perfectAdmin?.variants, ['5']);
      expect(perfectAdmin?.semanticsLabel, 'Điểm thẩm định 5/5');

      // exploreCritic with selectedByServer == false also uses compact format
      final nonServerCritic = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreCritic,
        const BadgeInput(rating: 5.0, reviewCount: 10, selectedByServer: false),
      );
      expect(nonServerCritic?.variants, ['5']);
      expect(nonServerCritic?.semanticsLabel, 'Điểm 5/5');

      // Invalid adminRating falls back to valid user rating (without admin semantics)
      final fallbackUser = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreCritic,
        const BadgeInput(adminRating: 5.5, rating: 5.0, selectedByServer: true),
      );
      expect(fallbackUser?.variants, ['5']);
      expect(fallbackUser?.semanticsLabel, 'Điểm 5/5');

      // Slot isolation: Search, Favourites, and Menu keep '/5'
      const fiveInput = BadgeInput(rating: 5.0, reviewCount: 15);
      for (final slot in [
        BadgeSlot.searchRestaurant,
        BadgeSlot.favouriteRestaurant,
        BadgeSlot.favouriteDish,
        BadgeSlot.menuItem,
      ]) {
        expect(
          ContextualBadgeResolver.resolve(slot, fiveInput)?.variants,
          ['5.0/5', '5.0'],
          reason: '$slot must preserve /5 format',
        );
      }
    });

    test('S5 & S9: Generic dish priority and invalid rank handling', () {
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.favouriteDish,
          const BadgeInput(rating: 4.8, reviewCount: 10, calories: 420),
        )?.label,
        '4.8/5',
      );
      final calOnly = ContextualBadgeResolver.resolve(
        BadgeSlot.favouriteDish,
        const BadgeInput(calories: 420),
      );
      expect(calOnly?.kind, BadgeKind.calories);
      expect(calOnly?.label, '420 kcal');
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.favouriteDish,
          const BadgeInput(),
        ),
        isNull,
      );

      // Rank <= 0 or null never prints #0
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreFeatured,
          const BadgeInput(rank: 0, rating: 4.8),
        )?.variants,
        ['Top'],
      );
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.exploreFeatured,
          const BadgeInput(rank: 2, rating: null),
        )?.variants,
        ['#2'],
      );
    });

    test('S7: HomeScreen restaurant cards return null and favouriteDish omits unmetric input', () {
      const input = BadgeInput(
        calories: 450,
        rating: 4.9,
        reviewCount: 100,
        serverBadges: ['Hợp thời tiết', '⭐ Đánh giá cao'],
        selectedByServer: true,
      );
      expect(ContextualBadgeResolver.resolve(BadgeSlot.homeRestaurantCard, input), isNull);
      expect(
        ContextualBadgeResolver.resolve(
          BadgeSlot.favouriteDish,
          const BadgeInput(rating: 4.2, reviewCount: 2),
        ),
        isNull,
      );
    });

    test('S9: All badge localization keys resolve cleanly without raw key names', () {
      const keys = [
        'badge_high_score_label',
        'badge_saving',
        'badge_top_favorite',
        'badge_attp',
        'account_health_taste_title',
        'account_update_action',
      ];
      for (final k in keys) {
        final resolvedVi = tr(k);
        expect(resolvedVi, isNot(k));
        expect(resolvedVi.trim(), isNotEmpty);
      }
      expect(trArgs('badge_score_value', {'score': '4.8'}), 'Điểm 4.8/5');
      expect(trArgs('badge_budget_price', {'price': '25k'}), 'Chỉ 25k');
    });

    testWidgets('S8 & S10/S11: 94dp pill at scale 1.3 picks fitting BeVietnamPro variant without cutting digits and ignores pointer taps',
        (tester) async {
      var tappedUnderlying = false;
      const scoreBadge = ContextualBadge(
        kind: BadgeKind.highScore,
        variants: ['4.8/5', '4.8'],
        semanticsLabel: 'Điểm 4.8/5',
        icon: Icons.star_rounded,
      );

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(size: Size(360, 640), textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: Stack(
                children: [
                  GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTap: () => tappedUnderlying = true,
                    child: const SizedBox(width: 140, height: 48),
                  ),
                  const ContextualBadgePill(
                    badge: scoreBadge,
                    maxWidth: 94,
                  ),
                ],
              ),
            ),
          ),
        ),
      );

      await tester.tapAt(tester.getCenter(find.byType(ContextualBadgePill)));
      expect(tappedUnderlying, isTrue);

      final renderedText = tester.widget<Text>(
        find.byWidgetPredicate((w) => w is Text && scoreBadge.variants.contains(w.data)),
      );
      expect(renderedText.data, anyOf('4.8/5', '4.8'));
      expect(renderedText.style?.fontSize, greaterThanOrEqualTo(12));
      expect(tester.getSize(find.byType(ContextualBadgePill)).width, lessThanOrEqualTo(94));
      expect(tester.takeException(), isNull);
    });

    test('Factory constructors map Restaurant, Dish, and FavouriteDish cleanly without cross-borrowing', () {
      final r = Restaurant(
        id: 1,
        name: 'Quán Test',
        latitude: 21.0,
        longitude: 105.9,
        rating: 4.6,
        adminRating: 4.9,
        reviewsCount: 12,
        serviceLicenses: const ['ATTP'],
        recommendation: RestaurantRecommendation(
          score: 91,
          badges: const ['⭐ Đánh giá cao'],
          featuredDish: FeaturedDish(
            id: 10,
            name: 'Phở bò',
            price: 35000,
            calories: 480,
            bestSeller: true,
          ),
        ),
      );
      final fromRest = BadgeInput.fromRestaurant(r, selectedByServer: true, rank: 1);
      expect(fromRest.price, 35000);
      expect(fromRest.adminRating, 4.9);
      expect(fromRest.serviceLicenses, ['ATTP']);

      final d = Dish(id: 10, restaurantId: 1, name: 'Phở bò', price: 35000, calories: 480);
      final fromDish = BadgeInput.fromDish(d, restaurant: r);
      expect(fromDish.adminRating, isNull);
      expect(fromDish.serviceLicenses, isEmpty);

      final fav = FavouriteDish(
        id: 1,
        userId: 1,
        dishId: 10,
        createdAt: '2026-12-05T10:00:00Z',
        dish: d,
      );
      final favBadge = ContextualBadgeResolver.resolve(
        BadgeSlot.favouriteDish,
        BadgeInput.fromFavouriteDish(fav),
      );
      expect(favBadge?.label, '480 kcal');
    });
  });
}
