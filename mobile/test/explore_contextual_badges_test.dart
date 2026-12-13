import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/editorial/contextual_badge_pill.dart';
import 'package:mobile/widgets/editorial/editorial_image.dart';
import 'package:mobile/widgets/editorial/editorial_magazine_card.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _StubContextualApi extends Fake implements ApiService {
  final CuratedHubResponse hub;
  final List<FavouriteDish> favDishes;
  final List<Restaurant>? restaurantsOverride;

  _StubContextualApi({
    required this.hub,
    this.favDishes = const [],
    this.restaurantsOverride,
  });

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 25,
      condition: 'Clear',
      description: 'Trời quang',
      humidity: 60,
      latitude: 21.006,
      longitude: 105.932,
      locationName: 'Gia Lâm',
    );
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    return UserProfile(
      id: 1,
      userId: userId,
      fullName: 'Nguyễn An',
      budgetRange: 'budget',
      isOnboarded: true,
    );
  }

  @override
  Future<CuratedHubResponse?> getCuratedHub({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async =>
      hub;

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async =>
      restaurantsOverride ??
      [
        ...hub.top3QuickPicks,
        ...hub.nutritionPicks,
        ...hub.criticPicks,
        ...hub.budgetPicks,
      ];

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => favDishes;

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async => const [];
}

Restaurant _makeCuratedRestaurant({
  required int id,
  required String name,
  required String dishName,
  required double price,
  int? calories,
  double? rating = 4.6,
  int reviewsCount = 20,
  bool bestSeller = false,
}) {
  return Restaurant(
    id: id,
    name: name,
    address: 'Gia Lâm, Hà Nội',
    latitude: 21.006,
    longitude: 105.932,
    rating: rating,
    reviewsCount: reviewsCount,
    distanceKm: 0.5,
    isSponsor: true,
    recommendation: RestaurantRecommendation(
      score: 90,
      featuredDish: FeaturedDish(
        id: id * 10,
        name: dishName,
        price: price,
        calories: calories,
        bestSeller: bestSeller,
      ),
    ),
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
    FavoriteDishesService().clearCache();
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  testWidgets(
      'ExploreScreen shows section-matched badges: Top yêu thích, kcal, Điểm cao, and Tiết kiệm (never kcal in budget)',
      (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final hub = CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: [
        _makeCuratedRestaurant(
          id: 1,
          name: 'Quán Top 1',
          dishName: 'Bún chả đặc biệt',
          price: 45000,
          calories: 550,
        ),
      ],
      nutritionPicks: [
        _makeCuratedRestaurant(
          id: 2,
          name: 'Quán Calo',
          dishName: 'Cơm gạo lứt ức gà',
          price: 55000,
          calories: 480,
        ),
      ],
      criticPicks: [
        _makeCuratedRestaurant(
          id: 3,
          name: 'Quán Điểm Cao',
          dishName: 'Phở bò tái lăn',
          price: 50000,
          calories: 510,
          rating: 4.8,
          reviewsCount: 35,
        ),
      ],
      budgetPicks: [
        _makeCuratedRestaurant(
          id: 4,
          name: 'Quán Tiết Kiệm',
          dishName: 'Bánh mì thịt nướng',
          price: 25000,
          calories: 390, // Must NOT show "390 kcal" in budget section!
        ),
      ],
    );

    final user = RoleLoginResponse(
      id: 7,
      email: 'user@ptc1.vn',
      fullName: 'Nguyễn An',
      role: 'user',
      sessionId: 'sess-7',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: _StubContextualApi(hub: hub),
          currentUser: user,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Gợi ý cấp tốc: hiển thị tên quán + sao đánh giá (không hiện khoảng cách m/km, #1 hay price tag)
    final topRestaurantCard = find.ancestor(
      of: find.text('Quán Top 1'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(find.text('Quán Top 1'), findsOneWidget);
    expect(
      find.descendant(of: topRestaurantCard, matching: find.byIcon(Icons.star_rounded)),
      findsOneWidget,
    );
    expect(
      find.descendant(of: topRestaurantCard, matching: find.textContaining('4.6')),
      findsOneWidget,
    );
    expect(
      find.descendant(of: topRestaurantCard, matching: find.textContaining('500m')),
      findsNothing,
    );
    expect(find.text('45.000đ'), findsNothing);
    expect(find.text('#1 · 4.6★'), findsNothing);
    expect(
      find.byWidgetPredicate((w) => w is Text && (w.data == '480 kcal' || w.data == '480kcal')),
      findsOneWidget,
    );
    // REQ-123: ảnh sạch hoàn toàn, không còn badge pill trên vùng ảnh
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_image_area')),
        matching: find.byType(ContextualBadgePill),
      ),
      findsNothing,
    );

    await tester.scrollUntilVisible(find.text('Bữa Ăn Tiết Kiệm'), 250);
    await tester.pumpAndSettle();

    expect(find.text('4.8'), findsOneWidget);
    expect(find.textContaining('/5'), findsNothing);
    expect(find.text('Điểm chuyên gia cao & chuẩn ATTP'), findsNothing);
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_image_area')),
        matching: find.byType(ContextualBadgePill),
      ),
      findsNothing,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_footer')),
        matching: find.text('4.8'),
      ),
      findsOneWidget,
    );
    expect(find.text('25k'), findsNothing);
    expect(find.text('Tiết kiệm'), findsNothing);
    expect(find.text('390 kcal'), findsNothing);
    expect(find.text('390kcal'), findsNothing);
    // Thẻ món ăn chỉ hiển thị tên món + giá, không hiển thị tên quán và không gắn giá vào pill label
    expect(find.text('Cơm gạo lứt ức gà'), findsOneWidget);
    expect(find.text('Phở bò tái lăn'), findsOneWidget);
    expect(find.text('Bánh mì thịt nướng'), findsOneWidget);
    expect(find.textContaining('25.000đ'), findsOneWidget);
    expect(find.text('Quán Calo'), findsNothing);
    expect(find.text('Quán Điểm Cao'), findsNothing);
    expect(find.text('Quán Tiết Kiệm'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('ExploreScreen critic ATTP restaurant renders single green ATTP pill cleanly without duplicate', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final hub = CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      criticPicks: [
        Restaurant(
          id: 9,
          name: 'Quán Bún Đậu Sạch',
          address: 'Gia Lâm, Hà Nội',
          latitude: 21.006,
          longitude: 105.932,
          rating: null,
          reviewsCount: 0,
          distanceKm: 0.3,
          isSponsor: true,
          serviceLicenses: const ['ATTP', 'HACCP'],
          licenseBadges: const [
            LicenseBadgeInfo(code: 'ATTP', label: 'ATTP'),
            LicenseBadgeInfo(code: 'HACCP', label: 'HACCP'),
          ],
          recommendation: RestaurantRecommendation(
            score: 88,
            featuredDish: FeaturedDish(
              id: 90,
              name: 'Bún đậu mắm tôm đầy đủ',
              price: 45000,
            ),
          ),
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: _StubContextualApi(hub: hub),
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_image_area')),
        matching: find.byType(ContextualBadgePill),
      ),
      findsNothing,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_footer')),
        matching: find.byType(ContextualBadgePill),
      ),
      findsNothing,
    );
    expect(find.byKey(const ValueKey('editorial_magazine_license_row')), findsOneWidget);
    expect(find.text('ATTP'), findsOneWidget);
    expect(find.text('HACCP'), findsOneWidget);
    final attpText = tester.widget<Text>(find.text('ATTP'));
    expect(attpText.style?.color, kBadgeGreen);
    final haccpText = tester.widget<Text>(find.text('HACCP'));
    expect(haccpText.style?.color, kPriceTagText);
    expect(tester.takeException(), isNull);
  });

  testWidgets('FavouritesScreen dish card shows kcal badge cleanly without blocking EditorialFavoriteButton',
      (tester) async {
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final favDishes = [
      FavouriteDish(
        id: 1,
        userId: 8,
        dishId: 101,
        createdAt: '2026-12-05T10:00:00Z',
        dish: Dish(
          id: 101,
          restaurantId: 10,
          name: 'Salad ức gà áp chảo',
          price: 45000,
          calories: 340,
        ),
      ),
    ];
    final user = RoleLoginResponse(
      id: 8,
      email: 'fav@ptc1.vn',
      fullName: 'Minh Thư',
      role: 'user',
      sessionId: 'sess-8',
    );
    await FavoriteDishesService().getFavorites(
      user.id,
      api: _StubContextualApi(
        hub: CuratedHubResponse(
          context: RecommendationContext(
            mealPeriod: 'Trưa',
            mealTimeRange: '',
            weatherDesc: '',
            targetCaloriesDisplay: '',
            disclaimer: '',
          ),
        ),
        favDishes: favDishes,
      ),
    );

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
        child: MaterialApp(
          home: FavouritesScreen(
            api: _StubContextualApi(
              hub: CuratedHubResponse(
                context: RecommendationContext(
                  mealPeriod: 'Trưa',
                  mealTimeRange: '',
                  weatherDesc: '',
                  targetCaloriesDisplay: '',
                  disclaimer: '',
                ),
              ),
              favDishes: favDishes,
            ),
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Món ăn'));
    await tester.pumpAndSettle();

    expect(
      find.byWidgetPredicate((w) => w is Text && (w.data == '340 kcal' || w.data == '340kcal')),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_image_area')),
        matching: find.byType(ContextualBadgePill),
      ),
      findsNothing,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_footer')),
        matching: find.byType(ContextualBadgePill),
      ),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('fav_dish_remove_101')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
      'REQ-124 ExploreScreen highlights best-seller curated dish cards while never highlighting restaurant cards or null featuredDish',
      (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final hub = CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: [
        _makeCuratedRestaurant(
          id: 1,
          name: 'Quán Top 1',
          dishName: 'Bún chả đặc biệt',
          price: 45000,
          bestSeller: true, // Restaurant card must NOT highlight even if featuredDish is bestSeller
        ),
      ],
      nutritionPicks: [
        _makeCuratedRestaurant(
          id: 2,
          name: 'Quán Calo',
          dishName: 'Cơm gạo lứt ức gà',
          price: 55000,
          calories: 480,
          bestSeller: true,
        ),
      ],
      criticPicks: [
        Restaurant(
          id: 3,
          name: 'Quán Chưa Có Món Nổi Bật',
          address: 'Gia Lâm, Hà Nội',
          latitude: 21.006,
          longitude: 105.932,
          rating: 4.8,
          reviewsCount: 30,
          isSponsor: true,
          recommendation: null, // S2: null recommendation / featuredDish safe
        ),
      ],
    );

    final user = RoleLoginResponse(
      id: 7,
      email: 'user@ptc1.vn',
      fullName: 'Nguyễn An',
      role: 'user',
      sessionId: 'sess-7',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: _StubContextualApi(hub: hub),
          currentUser: user,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Top restaurant card does not highlight
    final topRestaurantCard = find.ancestor(
      of: find.text('Quán Top 1'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(
      find.descendant(
        of: topRestaurantCard,
        matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')),
      ),
      findsNothing,
    );

    // Nutrition curated dish card with bestSeller=true highlights
    final curatedDishCard = find.ancestor(
      of: find.text('Cơm gạo lứt ức gà'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(
      find.descendant(
        of: curatedDishCard,
        matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')),
      ),
      findsOneWidget,
    );
    expect(find.byIcon(Icons.local_fire_department_rounded), findsOneWidget); // only the 480 kcal badge icon
    expect(tester.takeException(), isNull);
  });

  testWidgets(
      'REQ-124 FavouritesScreen shows bright border + kcal badge (never Hot pill) on bestSeller dish and preserves favorite tap',
      (tester) async {
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final favDishes = [
      FavouriteDish(
        id: 1,
        userId: 8,
        dishId: 101,
        createdAt: '2026-12-05T10:00:00Z',
        dish: Dish(
          id: 101,
          restaurantId: 10,
          name: 'Bún bò Huế đặc biệt',
          price: 45000,
          calories: 340,
          bestSeller: true,
        ),
      ),
    ];
    final user = RoleLoginResponse(
      id: 8,
      email: 'fav@ptc1.vn',
      fullName: 'Minh Thư',
      role: 'user',
      sessionId: 'sess-8',
    );
    await FavoriteDishesService().getFavorites(
      user.id,
      api: _StubContextualApi(
        hub: CuratedHubResponse(
          context: RecommendationContext(
            mealPeriod: 'Trưa',
            mealTimeRange: '',
            weatherDesc: '',
            targetCaloriesDisplay: '',
            disclaimer: '',
          ),
        ),
        favDishes: favDishes,
      ),
    );

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
        child: MaterialApp(
          home: FavouritesScreen(
            api: _StubContextualApi(
              hub: CuratedHubResponse(
                context: RecommendationContext(
                  mealPeriod: 'Trưa',
                  mealTimeRange: '',
                  weatherDesc: '',
                  targetCaloriesDisplay: '',
                  disclaimer: '',
                ),
              ),
              favDishes: favDishes,
            ),
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Món ăn'));
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')), findsOneWidget);
    expect(find.text('Hot'), findsNothing);
    expect(
      find.byWidgetPredicate((w) => w is Text && (w.data == '340 kcal' || w.data == '340kcal')),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('fav_dish_remove_101')), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('SearchScreen shows 4.7/5 label for verified high-rated restaurants and hides it for low/unverified',
      (tester) async {
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final restaurants = [
      _makeCuratedRestaurant(
        id: 21,
        name: 'Phở Ngon Cao Điểm',
        dishName: 'Phở bò',
        price: 45000,
        rating: 4.7,
        reviewsCount: 25,
      ),
      _makeCuratedRestaurant(
        id: 22,
        name: 'Phở Bình Thường',
        dishName: 'Phở gà',
        price: 40000,
        rating: 4.2,
        reviewsCount: 30,
      ),
    ];

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
        child: MaterialApp(
          home: SearchScreen(
            api: _StubContextualApi(
              hub: CuratedHubResponse(
                context: RecommendationContext(
                  mealPeriod: 'Sáng',
                  mealTimeRange: '',
                  weatherDesc: '',
                  targetCaloriesDisplay: '',
                  disclaimer: '',
                ),
              ),
              restaurantsOverride: restaurants,
            ),
            onRequireLogin: () {},
            initialRestaurants: restaurants,
            initialQuery: 'Phở',
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Phở Ngon Cao Điểm'), findsOneWidget);
    expect(find.text('Phở Bình Thường'), findsOneWidget);
    expect(find.text('4.7/5'), findsOneWidget);
    expect(find.text('4.2/5'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
      'Top quán được yêu thích displays star + distance across valid/invalid inputs (S1-S11) without overflow at 360px',
      (tester) async {
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final hub = CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: [
        Restaurant(
          id: 101,
          name: 'Bún Chả Hàng Quạt Truyền Thống Gia Truyền',
          address: 'Gia Lâm, Hà Nội',
          latitude: 21.006,
          longitude: 105.932,
          rating: 4.9,
          reviewsCount: 42,
          distanceKm: 2.3,
          isSponsor: true,
          recommendation: RestaurantRecommendation(
            score: 95,
            featuredDish: FeaturedDish(
              id: 1010,
              name: 'Bún chả đặc biệt',
              price: 45000,
              bestSeller: true,
            ),
          ),
        ),
        Restaurant(
          id: 102,
          name: 'Quán Chưa Có Đánh Giá',
          address: 'Trâu Quỳ, Gia Lâm',
          latitude: 21.007,
          longitude: 105.933,
          rating: null,
          reviewsCount: 0,
          distanceMeters: 420,
          isSponsor: true,
        ),
        Restaurant(
          id: 103,
          name: 'Quán Điểm Biên Sai',
          address: 'Trâu Quỳ, Gia Lâm',
          latitude: 21.008,
          longitude: 105.934,
          rating: 5.5, // S2 out-of-range
          reviewsCount: 0,
          distanceKm: -1.5, // S2 negative distance
          isSponsor: true,
        ),
        Restaurant(
          id: 104,
          name: 'Quán Điểm Không Hợp Lệ',
          address: 'Trâu Quỳ, Gia Lâm',
          latitude: 21.009,
          longitude: 105.935,
          rating: double.nan, // S2 NaN
          reviewsCount: 0,
          distanceKm: 0,
          isSponsor: true,
        ),
      ],
    );

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
        child: MaterialApp(
          home: ExploreScreen(
            api: _StubContextualApi(hub: hub),
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Valid card: shows star + rating, hides distance (km/m), price tag, bestSeller highlight, review count
    final validCard = find.ancestor(
      of: find.text('Bún Chả Hàng Quạt Truyền Thống Gia Truyền'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(find.descendant(of: validCard, matching: find.byIcon(Icons.star_rounded)), findsOneWidget);
    expect(find.descendant(of: validCard, matching: find.textContaining('4.9')), findsOneWidget);
    expect(find.descendant(of: validCard, matching: find.textContaining('2.3 km')), findsNothing);
    expect(find.descendant(of: validCard, matching: find.byKey(const ValueKey('editorial_magazine_price_tag'))), findsNothing);
    expect(
      find.descendant(of: validCard, matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight'))),
      findsNothing,
    );
    expect(find.descendant(of: validCard, matching: find.textContaining('đánh giá')), findsNothing);

    // Null rating + meters distance: omits star icon and omits 420m
    final nullRatingCard = find.ancestor(
      of: find.text('Quán Chưa Có Đánh Giá'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(find.descendant(of: nullRatingCard, matching: find.byIcon(Icons.star_rounded)), findsNothing);
    expect(find.descendant(of: nullRatingCard, matching: find.textContaining('420m')), findsNothing);

    // Scroll horizontal list to inspect S2 invalid rating / negative distance cards
    final horizontalList = find.byType(ListView).first;
    await tester.drag(horizontalList, const Offset(-400, 0));
    await tester.pumpAndSettle();

    final invalidRangeCard = find.ancestor(
      of: find.text('Quán Điểm Biên Sai'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(find.descendant(of: invalidRangeCard, matching: find.byIcon(Icons.star_rounded)), findsNothing);
    expect(find.descendant(of: invalidRangeCard, matching: find.textContaining('5.5')), findsNothing);
    expect(find.descendant(of: invalidRangeCard, matching: find.textContaining('-1.5')), findsNothing);
    expect(find.descendant(of: invalidRangeCard, matching: find.textContaining('Gần bạn')), findsNothing);

    await tester.drag(horizontalList, const Offset(-300, 0));
    await tester.pumpAndSettle();

    final nanCard = find.ancestor(
      of: find.text('Quán Điểm Không Hợp Lệ'),
      matching: find.byType(EditorialMagazineCard),
    );
    expect(find.descendant(of: nanCard, matching: find.byIcon(Icons.star_rounded)), findsNothing);
    expect(find.descendant(of: nanCard, matching: find.textContaining('NaN')), findsNothing);
    expect(find.descendant(of: nanCard, matching: find.textContaining('Gần bạn')), findsNothing);

    expect(tester.takeException(), isNull);
  });

  testWidgets(
      'Top quán được yêu thích uses restaurant storeImageUrl (never dish image) and shows default fallback when missing (S1/S2/S7)',
      (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final hub = CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: [
        Restaurant(
          id: 201,
          name: 'Quán Có Ảnh Riêng',
          address: 'Gia Lâm, Hà Nội',
          latitude: 21.006,
          longitude: 105.932,
          rating: 4.8,
          distanceKm: 0.6,
          isSponsor: true,
          rawImageUrl: 'https://cdn.example.com/store_201.webp',
          recommendation: RestaurantRecommendation(
            score: 95,
            featuredDish: FeaturedDish(
              id: 2010,
              name: 'Phở bò',
              price: 45000,
              imageUrl: 'https://cdn.example.com/dish_2010.webp',
            ),
          ),
        ),
        Restaurant(
          id: 202,
          name: 'Quán Không Có Ảnh',
          address: 'Trâu Quỳ, Gia Lâm',
          latitude: 21.007,
          longitude: 105.933,
          rating: 4.7,
          distanceKm: 0.9,
          isSponsor: true,
          rawImageUrl: null, // S1: null store image despite featuredDish having an image
          recommendation: RestaurantRecommendation(
            score: 92,
            featuredDish: FeaturedDish(
              id: 2020,
              name: 'Bún bò',
              price: 40000,
              imageUrl: 'https://cdn.example.com/dish_2020.webp',
            ),
          ),
        ),
        Restaurant(
          id: 203,
          name: 'Quán Ảnh Rỗng Sai URL',
          address: 'Trâu Quỳ, Gia Lâm',
          latitude: 21.008,
          longitude: 105.934,
          rating: 4.5,
          distanceKm: 1.1,
          isSponsor: true,
          rawImageUrl: 'javascript:alert(1)', // S7: invalid scheme despite featuredDish having an image
          recommendation: RestaurantRecommendation(
            score: 90,
            featuredDish: FeaturedDish(
              id: 2030,
              name: 'Cơm tấm',
              price: 50000,
              imageUrl: 'https://cdn.example.com/dish_2030.webp',
            ),
          ),
        ),
      ],
      nutritionPicks: [
        Restaurant(
          id: 204,
          name: 'Quán Cụm Món',
          address: 'Gia Lâm, Hà Nội',
          latitude: 21.009,
          longitude: 105.935,
          rating: 4.6,
          distanceKm: 0.4,
          isSponsor: true,
          rawImageUrl: 'https://cdn.example.com/store_204.webp',
          recommendation: RestaurantRecommendation(
            score: 91,
            featuredDish: FeaturedDish(
              id: 2040,
              name: 'Cơm Gạo Lứt Đậu Hũ',
              price: 42000,
              calories: 460,
              imageUrl: 'https://cdn.example.com/dish_2040.webp',
            ),
          ),
        ),
        Restaurant(
          id: 205,
          name: 'Quán Món Thiếu Ảnh',
          address: 'Gia Lâm, Hà Nội',
          latitude: 21.010,
          longitude: 105.936,
          rating: 4.5,
          distanceKm: 0.5,
          isSponsor: true,
          rawImageUrl: 'https://cdn.example.com/store_205.webp',
          recommendation: RestaurantRecommendation(
            score: 89,
            featuredDish: FeaturedDish(
              id: 2050,
              name: 'Canh Chua Thiếu Ảnh',
              price: 38000,
              calories: 320,
              imageUrl: null,
            ),
          ),
        ),
      ],
    );

    final user = RoleLoginResponse(
      id: 9,
      email: 'imgtest@ptc1.vn',
      fullName: 'Lan Anh',
      role: 'user',
      sessionId: 'sess-9',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: _StubContextualApi(hub: hub),
          currentUser: user,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 1. Store with rawImageUrl uses storeImageUrl, never featuredDish.imageUrl
    final storeCard = find.ancestor(
      of: find.text('Quán Có Ảnh Riêng'),
      matching: find.byType(EditorialMagazineCard),
    );
    final storeImageWidget = tester.widget<EditorialImage>(
      find.descendant(of: storeCard, matching: find.byType(EditorialImage)),
    );
    expect(storeImageWidget.imageUrl, 'https://cdn.example.com/store_201.webp');
    expect(storeImageWidget.fallbackIcon, Icons.storefront_outlined);

    // 2. Store with null rawImageUrl falls back to neutral placeholder, NOT dish image
    final noImageCard = find.ancestor(
      of: find.text('Quán Không Có Ảnh'),
      matching: find.byType(EditorialMagazineCard),
    );
    final noImageWidget = tester.widget<EditorialImage>(
      find.descendant(of: noImageCard, matching: find.byType(EditorialImage)),
    );
    expect(noImageWidget.imageUrl, isNull);
    expect(
      find.descendant(of: noImageCard, matching: find.byKey(const ValueKey('editorial_image_fallback'))),
      findsOneWidget,
    );
    expect(
      find.descendant(of: noImageCard, matching: find.byIcon(Icons.storefront_outlined)),
      findsOneWidget,
    );

    // 3. Scroll horizontal carousel to verify invalid scheme rawImageUrl also falls back to default placeholder
    final horizontalList = find.byType(ListView).first;
    await tester.drag(horizontalList, const Offset(-320, 0));
    await tester.pumpAndSettle();

    final invalidUrlCard = find.ancestor(
      of: find.text('Quán Ảnh Rỗng Sai URL'),
      matching: find.byType(EditorialMagazineCard),
    );
    final invalidUrlWidget = tester.widget<EditorialImage>(
      find.descendant(of: invalidUrlCard, matching: find.byType(EditorialImage)),
    );
    expect(invalidUrlWidget.imageUrl, isNull);
    expect(
      find.descendant(of: invalidUrlCard, matching: find.byKey(const ValueKey('editorial_image_fallback'))),
      findsOneWidget,
    );

    // 4. Dish curated card in nutritionPicks uses dish imageUrl & dish fallback icon
    final dishCard = find.ancestor(
      of: find.text('Cơm Gạo Lứt Đậu Hũ'),
      matching: find.byType(EditorialMagazineCard),
    );
    final dishImageWidget = tester.widget<EditorialImage>(
      find.descendant(of: dishCard, matching: find.byType(EditorialImage)),
    );
    expect(dishImageWidget.imageUrl, 'https://cdn.example.com/dish_2040.webp');
    expect(dishImageWidget.fallbackIcon, Icons.ramen_dining_outlined);

    // 5. Dish curated card without dish imageUrl never falls back to restaurant storeImageUrl
    final dishNoImgCard = find.ancestor(
      of: find.text('Canh Chua Thiếu Ảnh'),
      matching: find.byType(EditorialMagazineCard),
    );
    final dishNoImgWidget = tester.widget<EditorialImage>(
      find.descendant(of: dishNoImgCard, matching: find.byType(EditorialImage)),
    );
    expect(dishNoImgWidget.imageUrl, isNull);
    expect(dishNoImgWidget.fallbackIcon, Icons.ramen_dining_outlined);
    expect(
      find.descendant(of: dishNoImgCard, matching: find.byIcon(Icons.ramen_dining_outlined)),
      findsOneWidget,
    );

    expect(tester.takeException(), isNull);
  });
}
