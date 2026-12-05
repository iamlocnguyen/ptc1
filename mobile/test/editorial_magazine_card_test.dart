import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/utils/contextual_badge.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:mobile/widgets/editorial/contextual_badge_pill.dart';
import 'package:mobile/widgets/editorial/editorial_favorite_button.dart';
import 'package:mobile/widgets/editorial/editorial_magazine_card.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _MagazineHomeStubApi extends Fake implements ApiService {
  final List<Restaurant> restaurants;
  final Map<int, List<Dish>> dishesByRestaurant;

  _MagazineHomeStubApi({
    required this.restaurants,
    required this.dishesByRestaurant,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async =>
      restaurants;

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async =>
      restaurants;

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async =>
      restaurants;

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async =>
      CurrentWeather(
        temperature: 24,
        condition: 'Clear',
        description: 'Trời quang',
        humidity: 60,
        latitude: 21.006,
        longitude: 105.932,
        locationName: 'Gia Lâm',
      );

  @override
  Future<ContextualRecommendation?> getContextualRecommendations({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
  }) async =>
      null;

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async =>
      dishesByRestaurant[restaurantId] ?? [];

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async => [];

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async => [];
}

UserHistoryItem _history(int id, int restaurantId, String name, {String action = 'view'}) {
  return UserHistoryItem(
    id: id,
    userId: 1,
    restaurantId: restaurantId,
    actionType: action,
    createdAt: '2026-12-05T10:00:00Z',
    restaurantName: name,
    restaurantRating: 4.7,
    restaurantReviewsCount: 15,
  );
}

void main() {
  setUpAll(() async {
    final loader = FontLoader('BeVietnamPro')
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-Regular.ttf'))
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-Medium.ttf'))
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-SemiBold.ttf'))
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-Bold.ttf'));
    await loader.load();
  });

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => const {
          'lat': 21.006256,
          'lon': 105.932365,
        };
    FavoriteRestaurantsService().clearCache();
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('EditorialMagazineCard (S1-S11)', () {
    testWidgets('Favourite grid card isolates 44x44 favorite button tap from card tap and avoids overflow at 360x640 scale 1.3',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      var cardTapped = 0;
      var favTapped = 0;

      final badge = ContextualBadgeResolver.resolve(
        BadgeSlot.favouriteDish,
        const BadgeInput(calories: 480, isBestSeller: true),
      )!;

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: Padding(
                padding: const EdgeInsets.all(20),
                child: LayoutBuilder(
                  builder: (ctx, c) {
                    final tileW = (c.maxWidth - 12) / 2;
                    return GridView.builder(
                      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: 2,
                        crossAxisSpacing: 12,
                        mainAxisSpacing: 14,
                        mainAxisExtent: EditorialMagazineCard.heightFor(
                          ctx,
                          MagazineCardVariant.favouriteGrid,
                          tileW,
                        ),
                      ),
                      itemCount: 1,
                      itemBuilder: (_, __) => EditorialMagazineCard(
                        variant: MagazineCardVariant.favouriteGrid,
                        width: tileW,
                        onTap: () => cardTapped++,
                        topRightReservedWidth: 50,
                        topRightAction: EditorialFavoriteButton(
                          key: const ValueKey('mag_fav_btn'),
                          isFavorite: true,
                          surface: FavoriteButtonSurface.imageOverlay,
                          semanticsLabel: 'Bỏ yêu thích Bún bò Huế',
                          onTap: () => favTapped++,
                        ),
                        data: MagazineCardData(
                          title: 'Bún bò Huế đặc biệt thập cẩm siêu nhiều thịt bò 🍜🔥',
                          imageUrl: null,
                          priceText: '45.000đ',
                          badge: ContextualBadgePill(badge: badge, maxWidth: 140),
                        ),
                      ),
                    );
                  },
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('editorial_image_fallback')), findsOneWidget);
      expect(find.textContaining('45.000đ'), findsOneWidget);
      final imageRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_image_area')));
      final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')));
      expect(imageRect.bottom, lessThanOrEqualTo(footerRect.top));
      expect(tester.takeException(), isNull);

      // Tapping favorite button must NOT trigger card onTap
      await tester.tap(find.byKey(const ValueKey('mag_fav_btn')));
      await tester.pumpAndSettle();
      expect(favTapped, 1);
      expect(cardTapped, 0);

      // Tapping bottom center of card triggers card onTap ONLY
      final cardRect = tester.getRect(find.byType(EditorialMagazineCard));
      await tester.tapAt(Offset(cardRect.center.dx, cardRect.bottom - 16));
      await tester.pumpAndSettle();
      expect(cardTapped, 1);
      expect(favTapped, 1);
    });

    testWidgets('Explore wide and homeDish variants handle missing optional fields cleanly at textScale 1.3',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: ListView(
                padding: const EdgeInsets.all(16),
                children: const [
                  EditorialMagazineCard(
                    variant: MagazineCardVariant.exploreWide,
                    data: MagazineCardData(
                      title: 'Cơm tấm sườn bì chả trứng ốp la đặc biệt Gia Lâm',
                      priceText: '35.000đ',
                    ),
                  ),
                  SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: EditorialMagazineCard(
                      variant: MagazineCardVariant.homeDish,
                      data: MagazineCardData(
                        title: 'Phở bò tái chín nạm gầu đặc biệt',
                        priceText: '45.000đ',
                      ),
                    ),
                  ),
                  SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: EditorialMagazineCard(
                      variant: MagazineCardVariant.explore,
                      data: MagazineCardData(
                        title: 'Món chưa cập nhật giá',
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('35.000đ'), findsOneWidget);
      expect(find.text('45.000đ'), findsOneWidget);
      expect(find.text('0đ'), findsNothing);
      final images = tester.widgetList<Widget>(find.byKey(const ValueKey('editorial_magazine_image_area'))).length;
      expect(images, 3);
      for (var i = 0; i < images; i++) {
        final imgR = tester.getRect(find.byKey(const ValueKey('editorial_magazine_image_area')).at(i));
        final ftrR = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')).at(i));
        expect(imgR.bottom, lessThanOrEqualTo(ftrR.top));
      }
      expect(tester.takeException(), isNull);
    });

    testWidgets('HomeScreen renders enlarged top-image + white-footer dish strip cleanly at 360x640 scale 1.3',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final r = Restaurant(
        id: 51,
        name: 'Bún Chả Phố Cổ',
        address: 'Gia Lâm, Hà Nội',
        latitude: 21.006,
        longitude: 105.932,
        rating: 4.7,
        reviewsCount: 30,
        distanceKm: 0.4,
        isSponsor: true,
        recommendation: RestaurantRecommendation(
          score: 92,
          featuredDish: FeaturedDish(
            id: 501,
            name: 'Bún chả thịt nướng than hoa đặc biệt',
            price: 45000,
            bestSeller: true,
          ),
        ),
      );
      final api = _MagazineHomeStubApi(
        restaurants: [r],
        dishesByRestaurant: {
          51: [
            Dish(
              id: 501,
              restaurantId: 51,
              name: 'Bún chả thịt nướng than hoa đặc biệt',
              price: 45000,
              bestSeller: true,
            ),
            Dish(
              id: 502,
              restaurantId: 51,
              name: 'Nem cua bể giòn tan',
              price: 35000,
              bestSeller: false,
            ),
          ],
        },
      );

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: HomeScreen(api: api, onRequireLogin: () {}),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final dishCardFinder = find.byType(EditorialMagazineCard);
      expect(dishCardFinder, findsWidgets);
      final cardContext = tester.element(dishCardFinder.first);
      final box = tester.getSize(dishCardFinder.first);
      expect(box.width, 152);
      expect(
        box.height,
        EditorialMagazineCard.heightFor(cardContext, MagazineCardVariant.homeDish, 152),
      );
      final imgRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_image_area')).first);
      final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')).first);
      expect(imgRect.bottom, lessThanOrEqualTo(footerRect.top));
      expect(find.byKey(const ValueKey('home_dish_bestseller_fire_501')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });

  group('AccountInsightsHelper Nutrition Plan & History Dedupe (S1-S11)', () {
    test('Matches Backend Mifflin-St Jeor formula across goals and meal periods', () {
      final nowLunch = DateTime(2026, 12, 5, 12, 0);
      final maleMaintain = UserProfile(
        id: 1,
        userId: 1,
        heightCm: 170,
        weightKg: 65,
        birthYear: 2000,
        gender: 'male',
        activityLevel: 'moderate',
        targetGoal: 'maintain',
      );
      final plan = AccountInsightsHelper.calculateNutritionPlan(maleMaintain, now: nowLunch);
      expect(plan, isNotNull);
      // BMR = 650 + 1062.5 - 130 + 5 = 1587.5; * 1.55 = 2460.625 -> 2461
      expect(plan!.dailyKcal, 2461);
      expect(plan.breakfastKcal, 615);
      expect(plan.lunchKcal, 861);
      expect(plan.dinnerKcal, 738);
      expect(plan.currentMealKey, 'lunch');
      expect(plan.protectedFromDeficit, isFalse);

      // Female lose_weight
      final femaleLose = UserProfile(
        id: 2,
        userId: 2,
        heightCm: 160,
        weightKg: 62,
        birthYear: 2001,
        gender: 'Nữ',
        activityLevel: 'light',
        targetGoal: 'lose_weight',
      );
      final losePlan = AccountInsightsHelper.calculateNutritionPlan(
        femaleLose,
        now: DateTime(2026, 12, 5, 19, 0),
      );
      expect(losePlan, isNotNull);
      // BMR = 620 + 1000 - 125 - 161 = 1334; * 1.375 * 0.85 = 1559.1125 -> 1559
      expect(losePlan!.dailyKcal, 1559);
      expect(losePlan.currentMealKey, 'dinner');
    });

    test('S4/S9 guard: Underweight BMI < 18.5 prevents lose_weight deficit', () {
      final underweight = UserProfile(
        id: 3,
        userId: 3,
        heightCm: 170,
        weightKg: 50, // BMI = 17.3 < 18.5
        birthYear: 2000,
        gender: 'male',
        activityLevel: 'light',
        targetGoal: 'lose_weight',
      );
      final plan = AccountInsightsHelper.calculateNutritionPlan(
        underweight,
        now: DateTime(2026, 12, 5, 8, 0),
      );
      expect(plan, isNotNull);
      expect(plan!.effectiveGoal, 'maintain');
      expect(plan.protectedFromDeficit, isTrue);
      // BMR = 500 + 1062.5 - 130 + 5 = 1437.5; * 1.375 = 1976.5625 -> 1977 (no * 0.85)
      expect(plan.dailyKcal, 1977);
      expect(plan.currentMealKey, 'breakfast');
    });

    test('S1/S2 boundary & invalid inputs return null safely', () {
      final now = DateTime(2026, 12, 5, 12, 0);
      expect(AccountInsightsHelper.calculateNutritionPlan(null, now: now), isNull);

      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 99.9, weightKg: 60, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 230.1, weightKg: 60, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 24.9, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: double.nan, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 60, birthYear: 2017, gender: 'male'), // age 9
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 60, birthYear: 2000, gender: 'unknown'),
          now: now,
        ),
        isNull,
      );

      // Valid min bounds (height 100, weight 25, age 10)
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 100, weightKg: 25, birthYear: 2016, gender: 'nam'),
          now: now,
        ),
        isNotNull,
      );
    });

    test('asianBmiProgress & dedupeRecentHistory handle edges cleanly', () {
      expect(AccountInsightsHelper.asianBmiProgress(null), isNull);
      expect(AccountInsightsHelper.asianBmiProgress(double.nan), isNull);
      expect(AccountInsightsHelper.asianBmiProgress(0), isNull);
      expect(AccountInsightsHelper.asianBmiProgress(10), 0.03);
      expect(AccountInsightsHelper.asianBmiProgress(45), 0.97);

      final raw = [
        _history(1, 0, 'Invalid Zero'),
        _history(2, 10, '   '),
        _history(3, 101, 'Quán A', action: 'click_route'),
        _history(4, 101, 'Quán A (cũ hơn)', action: 'view'),
        for (var i = 0; i < 12; i++) _history(10 + i, 200 + i, 'Quán ${200 + i}'),
      ];
      final deduped = AccountInsightsHelper.dedupeRecentHistory(raw);
      expect(deduped.length, 8);
      expect(deduped.first.restaurantId, 101);
      expect(deduped.first.actionType, 'click_route');
      expect(deduped.where((e) => e.restaurantId == 101).length, 1);
    });
  });
}
