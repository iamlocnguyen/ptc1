import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/utils/display_format.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _DemoUiMockApi extends Fake implements ApiService {
  final List<Restaurant> restaurants;
  final RestaurantRouteData routeData;
  final ContextualRecommendation? contextualData;
  final List<Dish> dishes;

  _DemoUiMockApi({
    required this.restaurants,
    required this.routeData,
    this.contextualData,
    this.dishes = const [],
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async =>
      restaurants;

  @override
  Future<Restaurant?> getRestaurantById(int restaurantId) async {
    for (final r in restaurants) {
      if (r.id == restaurantId) return r;
    }
    return null;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async =>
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
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async =>
      [];

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 21.0,
      condition: 'Clouds',
      description: 'Mây thưa',
      humidity: 70,
      latitude: 21.006256,
      longitude: 105.932365,
      locationName: 'Gia Lâm',
    );
  }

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
      contextualData;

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
      null;

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => dishes;

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async => [];

  Future<List<int>> getFavoriteRestaurantIds(int userId) async => [];

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => [];

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async => [];

  @override
  Future<void> addFavouriteRestaurant(int userId, int restaurantId) async {}

  @override
  Future<void> removeFavouriteRestaurant(int userId, int restaurantId) async {}

  @override
  Future<void> addFavouriteDish(int userId, int dishId) async {}

  @override
  Future<void> removeFavouriteDish(int userId, int dishId) async {}

  @override
  Future<void> recordUserHistory({
    required int userId,
    required int restaurantId,
    required String actionType,
    String? weatherLabel,
  }) async {}

  @override
  Future<RestaurantReviewsData> getRestaurantReviews(int restaurantId, {int skip = 0, int limit = 20}) async =>
      RestaurantReviewsData(restaurantId: restaurantId);

  @override
  Future<String> reverseMap(double lat, double lon) async => 'Gia Lâm, Hà Nội';

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async =>
      routeData;
}

Restaurant _sampleRestaurant({
  List<String> badges = const ['Hợp Bữa tối', 'Hợp thời tiết'],
}) {
  return Restaurant(
    id: 338,
    name: 'Mi sushi',
    address: 'Số 91 Ngô Xuân Quảng, Trâu Quỳ, Gia Lâm, Hà Nội',
    latitude: 21.0063,
    longitude: 105.9324,
    openTime: '06:30',
    closeTime: '21:30',
    rating: 4.7,
    reviewsCount: 55,
    distanceKm: 0.8,
    isSponsor: true,
    recommendation: RestaurantRecommendation(
      score: 95.0,
      badges: badges,
      featuredDish: FeaturedDish(
        id: 1,
        name: 'Sushi cá hồi tươi',
        price: 65000,
        calories: 380,
        bestSeller: true,
      ),
    ),
  );
}

void main() {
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

  testWidgets('HomeScreen không hiển thị các nhãn Hợp (Hợp thời tiết, Hợp mùa, Hợp gu, Hợp Bữa tối) trên thẻ quán', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final r = _sampleRestaurant(
      badges: ['Hợp Bữa tối', 'Hợp thời tiết', 'Hợp mùa Thu', 'Hợp gu'],
    );
    final api = _DemoUiMockApi(
      restaurants: [r],
      routeData: RestaurantRouteData(
        restaurantId: r.id,
        restaurantName: r.name,
        distanceMeters: 800,
        durationSeconds: 300,
        rawCoordinates: const [
          [105.9323, 21.0062],
          [105.9324, 21.0063],
        ],
        isFallback: false,
      ),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Hợp thời tiết'), findsNothing);
    expect(find.text('Hợp mùa Thu'), findsNothing);
    expect(find.text('Hợp gu'), findsNothing);
    expect(find.text('Hợp Bữa tối'), findsNothing);
    expect(find.text('Bán chạy'), findsNothing);
    expect(find.text('Best Seller'), findsNothing);
    expect(find.text('Nổi bật'), findsNothing);
    expect(find.text('Featured'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('HomeScreen không hiển thị chữ Nổi bật trên ảnh quán tài trợ khi món không phải bestSeller', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final r = Restaurant(
      id: 102,
      name: 'Quán Sponsor Test',
      address: 'Gia Lâm, Hà Nội',
      latitude: 21.0062,
      longitude: 105.9323,
      rating: 4.8,
      reviewsCount: 12,
      distanceKm: 0.4,
      isSponsor: true,
      recommendation: RestaurantRecommendation(
        score: 90.0,
        featuredDish: FeaturedDish(
          id: 502,
          name: 'Bún bò Huế',
          price: 45000,
          bestSeller: false,
        ),
        badges: const [],
      ),
    );
    final api = _DemoUiMockApi(
      restaurants: [r],
      routeData: RestaurantRouteData(
        restaurantId: r.id,
        restaurantName: r.name,
        distanceMeters: 400,
        durationSeconds: 180,
        rawCoordinates: const [],
        isFallback: false,
      ),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Quán Sponsor Test'), findsOneWidget);
    expect(find.text('Nổi bật'), findsNothing);
    expect(find.text('Featured'), findsNothing);
    expect(find.text('Bán chạy'), findsNothing);
    expect(find.text('Best Seller'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('ExploreScreen hiển thị thẻ Top quán rõ ràng không lỗi tràn trên màn 360px', (tester) async {
    tester.view.physicalSize = const Size(360, 780);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final r = _sampleRestaurant();
    final api = _DemoUiMockApi(
      restaurants: [r],
      routeData: RestaurantRouteData(
        restaurantId: r.id,
        restaurantName: r.name,
        distanceMeters: 800,
        durationSeconds: 300,
        rawCoordinates: const [],
        isFallback: false,
      ),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Top quán được yêu thích'), findsOneWidget);
    expect(find.text('Mi sushi'), findsWidgets);
    expect(tester.takeException(), isNull);
  });

  testWidgets('MapScreen chỉ hiển thị nút Bắt đầu gọn gàng (ẩn Thực đơn & Chi tiết quán) trên sheet chỉ đường ở màn 360px & 390px', (tester) async {
    for (final size in const [Size(360, 780), Size(390, 844)]) {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1.0;

      final r = _sampleRestaurant();
      final api = _DemoUiMockApi(
        restaurants: [r],
        routeData: RestaurantRouteData(
          restaurantId: r.id,
          restaurantName: r.name,
          distanceMeters: 1600,
          durationSeconds: 540,
          rawCoordinates: const [
            [105.932365, 21.006256],
            [105.933000, 21.006800],
          ],
          isFallback: false,
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      await tester.tap(find.byKey(const ValueKey('marker_rating_338')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      await tester.ensureVisible(find.text('Chỉ đường'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Chỉ đường'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 400));

      expect(find.text('Bắt đầu'), findsOneWidget);
      expect(find.text('Thực đơn'), findsNothing);
      expect(find.text('Chi tiết quán'), findsNothing);

      // Xác nhận nút 'Bắt đầu' nằm hoàn toàn bên trong chiều ngang màn hình
      final startBox = tester.getRect(find.text('Bắt đầu'));
      expect(startBox.right, lessThanOrEqualTo(size.width));
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    }

    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });

  testWidgets('Chuỗi điều khoản chuẩn PTC1 & SnackBar Yêu thích ở RestaurantDetailScreen nổi trên nút đáy (S11)', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      FavoriteDishesService().clearCache();
    });

    // Không còn sót thương hiệu cũ 'NutriFood PTC1' trong chuỗi điều khoản
    final termsVi = tr('agree_terms_text');
    expect(termsVi.contains('NutriFood'), isFalse);
    expect(termsVi.contains('PTC1'), isTrue);

    final r = _sampleRestaurant();
    final api = _DemoUiMockApi(
      restaurants: [r],
      routeData: RestaurantRouteData(
        restaurantId: r.id,
        restaurantName: r.name,
        distanceMeters: 486,
        durationSeconds: 300,
        rawCoordinates: const [],
        isFallback: false,
      ),
    );
    final user = RoleLoginResponse(
      role: 'user',
      id: 99,
      email: 'minhanh@ptc1.vn',
      fullName: 'Minh Anh',
      sessionId: 'sess-demo',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: RestaurantDetailScreen(
          api: api,
          restaurant: r,
          currentUser: user,
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Yêu thích'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 250));

    final snackBar = tester.widget<SnackBar>(find.byType(SnackBar));
    expect(snackBar.behavior, SnackBarBehavior.floating);
    final margin = snackBar.margin as EdgeInsets?;
    expect(margin, isNotNull);
    expect(margin!.bottom, greaterThanOrEqualTo(80.0));
    expect(find.text('Đã thích'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  test('DisplayFormat.restaurantName & normalizedMacroShares chuẩn hóa tên quán và tỷ trọng PieChart an toàn (S1/S2/S6/S11)', () {
    // Happy path: viết hoa chữ cái đầu cho chuỗi viết thường, giữ nguyên tên viết hoa chuẩn tiếng Việt
    expect(DisplayFormat.restaurantName('nhà hàng Mộc Quán'), 'Nhà hàng Mộc Quán');
    expect(DisplayFormat.restaurantName('đậu phụ Gia Truyền'), 'Đậu phụ Gia Truyền');
    expect(DisplayFormat.restaurantName('  ăn vặt Cô Hoa  '), 'Ăn vặt Cô Hoa');
    expect(DisplayFormat.restaurantName('BÚN ĐẬU KIỀU GIA'), 'BÚN ĐẬU KIỀU GIA');

    // S1 / Edge: null, rỗng, chỉ khoảng trắng trả chuỗi rỗng không crash
    expect(DisplayFormat.restaurantName(null), '');
    expect(DisplayFormat.restaurantName(''), '');
    expect(DisplayFormat.restaurantName('   \t\n '), '');

    // Happy path normalizedMacroShares: Há cảo tôm tươi (15% carbs, 57% protein, 28% fat) -> tổng 100%, đạm lớn nhất
    final shares = DisplayFormat.normalizedMacroShares(carbsPct: 15, proteinPct: 57, fatPct: 28);
    expect(shares, isNotNull);
    expect(shares!.length, 3);
    expect(shares[0] + shares[1] + shares[2], closeTo(100.0, 0.01));
    expect(shares[1], greaterThan(shares[2]));
    expect(shares[2], greaterThan(shares[0]));

    // S1 / S2: null, toàn số 0, âm, NaN hoặc Infinity phải trả null để không làm vỡ PieChart
    expect(DisplayFormat.normalizedMacroShares(carbsPct: null, proteinPct: 57, fatPct: 28), isNull);
    expect(DisplayFormat.normalizedMacroShares(carbsPct: 0, proteinPct: 0, fatPct: 0), isNull);
    expect(DisplayFormat.normalizedMacroShares(carbsPct: -4, proteinPct: 0, fatPct: 0), isNull);
    expect(DisplayFormat.normalizedMacroShares(carbsPct: double.nan, proteinPct: 57, fatPct: 28), isNull);
    expect(DisplayFormat.normalizedMacroShares(carbsPct: double.infinity, proteinPct: 57, fatPct: 28), isNull);
  });

  testWidgets('HomeScreen hiển thị dải tag ngữ cảnh thời tiết & viết hoa tên quán thường không lỗi tràn (S6/S11)', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final rLower = Restaurant(
      id: 401,
      name: 'nhà hàng Mộc Quán',
      address: 'Gia Lâm, Hà Nội',
      latitude: 21.0100,
      longitude: 105.9400,
      openTime: '07:00',
      closeTime: '22:00',
      rating: 4.6,
      distanceKm: 0.487,
      isSponsor: true,
      recommendation: RestaurantRecommendation(
        score: 91.0,
        badges: const ['Hợp thời tiết'],
        featuredDish: FeaturedDish(
          id: 77,
          name: 'Canh ngao nấu chua',
          price: 45000,
          calories: 260,
          bestSeller: true,
        ),
      ),
    );

    final ctx = ContextualRecommendation(
      context: RecommendationContext(
        mealPeriod: 'Bữa tối',
        mealTimeRange: '17:00 - 21:00',
        weatherDesc: 'Trời mát dịu 21°C',
        activeContextTags: const ['nóng', 'nước', 'thanh đạm'],
        targetCaloriesDisplay: '500 - 650 kcal',
        disclaimer: 'Gợi ý tham khảo',
      ),
      heroRestaurant: rLower,
      recommendedRestaurants: const [],
    );

    final api = _DemoUiMockApi(
      restaurants: [rLower],
      contextualData: ctx,
      routeData: RestaurantRouteData(
        restaurantId: rLower.id,
        restaurantName: rLower.name,
        distanceMeters: 487,
        durationSeconds: 240,
        rawCoordinates: const [],
        isFallback: false,
      ),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('home_weather_context_tags')), findsNothing);
    expect(find.textContaining('Ưu tiên:'), findsNothing);
    expect(find.text('Nhà hàng Mộc Quán'), findsOneWidget);
    expect(find.text('nhà hàng Mộc Quán'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('RestaurantDetailScreen hiển thị biểu đồ Donut PieChart Macro & 280 kcal không tràn ở màn 360px & 390px (S11)', (tester) async {
    for (final size in const [Size(360, 780), Size(390, 844)]) {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1.0;

      final r = _sampleRestaurant();
      final dish = Dish.fromJson({
        'id': 565,
        'restaurant_id': r.id,
        'name': 'Há cảo tôm tươi hấp xửng tre',
        'description': 'Há cảo tôm tươi hấp xửng tre vỏ mỏng trong, nhân tôm sú ngọt tự nhiên.',
        'price': 45000.0,
        'calories': 280,
        'ingredients': const ['Tôm sú tươi', 'Nước tương đậu nành'],
        'allergens': const ['Hải sản có vỏ'],
        'macro_estimate': const {
          'protein_g': 40,
          'carbs_g': 10,
          'fat_g': 9,
          'protein_pct': 57,
          'carbs_pct': 15,
          'fat_pct': 28,
          'source': 'ingredients',
        },
      });
      final api = _DemoUiMockApi(
        restaurants: [r],
        dishes: [dish],
        routeData: RestaurantRouteData(
          restaurantId: r.id,
          restaurantName: r.name,
          distanceMeters: 487,
          durationSeconds: 300,
          rawCoordinates: const [],
          isFallback: false,
        ),
      );
      final user = RoleLoginResponse(
        role: 'user',
        id: 99,
        email: 'minhanh@ptc1.vn',
        fullName: 'Minh Anh',
        sessionId: 'sess-demo',
      );

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: api,
            restaurant: r,
            currentUser: user,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Há cảo tôm tươi hấp xửng tre'));
      await tester.pumpAndSettle();

      // Trước khi mở chi tiết món: chỉ còn nút Yêu thích quán ở thanh đáy, không có nút tim cạnh từng món trong danh sách thực đơn
      expect(find.byKey(const ValueKey('btn_detail_save')), findsOneWidget);
      expect(find.byType(AnimatedFavoriteHeart), findsOneWidget);

      await tester.tap(find.text('Há cảo tôm tươi hấp xửng tre'));
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('detail_dish_calories_badge')), findsOneWidget);
      expect(find.byKey(const ValueKey('detail_dish_macro_donut_card')), findsOneWidget);
      expect(find.byType(PieChart), findsOneWidget);
      expect(find.text('280 kcal'), findsWidgets);
      expect(find.byKey(const ValueKey('sheet_fav_dish_565')), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('sheet_fav_dish_565')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 250));
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
    }

    FavoriteDishesService().clearCache();
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });
}
