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

  testWidgets('ExploreScreen shows section-matched badges: Top yêu thích, kcal, Điểm cao, and Tiết kiệm (never kcal in budget)',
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

    expect(find.text('#1 · 4.6★'), findsOneWidget);
    expect(
      find.byWidgetPredicate((w) => w is Text && (w.data == '480 kcal' || w.data == '480kcal')),
      findsOneWidget,
    );

    await tester.scrollUntilVisible(find.text('Bữa Ăn Tiết Kiệm'), 250);
    await tester.pumpAndSettle();

    expect(find.text('4.8/5'), findsOneWidget);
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
}
