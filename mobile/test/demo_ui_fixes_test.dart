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
import 'package:shared_preferences/shared_preferences.dart';

class _DemoUiMockApi extends Fake implements ApiService {
  final List<Restaurant> restaurants;
  final RestaurantRouteData routeData;

  _DemoUiMockApi({
    required this.restaurants,
    required this.routeData,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async =>
      restaurants;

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
      null;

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
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => [];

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
  Future<void> recordUserHistory({
    required int userId,
    required int restaurantId,
    required String actionType,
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

  test('HomeScreen.pickPriorityContextBadge ưu tiên Hợp thời tiết -> Hợp mùa -> Hợp gu -> Hợp bữa (S1/S2/S11)', () {
    expect(
      HomeScreen.pickPriorityContextBadge(['Hợp Bữa tối', 'Hợp thời tiết']),
      'Hợp thời tiết',
    );
    expect(
      HomeScreen.pickPriorityContextBadge(['Hợp Bữa tối', 'Hợp mùa Thu']),
      'Hợp mùa Thu',
    );
    expect(
      HomeScreen.pickPriorityContextBadge(['Hợp Bữa trưa', 'Hợp gu']),
      'Hợp gu',
    );
    expect(
      HomeScreen.pickPriorityContextBadge(['Hợp Bữa tối', 'Hợp gu', 'Hợp thời tiết']),
      'Hợp thời tiết',
    );
    expect(
      HomeScreen.pickPriorityContextBadge(['Hợp Bữa tối']),
      'Hợp Bữa tối',
    );
    expect(HomeScreen.pickPriorityContextBadge(null), isNull);
    expect(HomeScreen.pickPriorityContextBadge(const ['', '   ']), isNull);
  });

  testWidgets('HomeScreen ưu tiên hiển thị nhãn Hợp thời tiết thay vì Hợp Bữa tối trên thẻ quán', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final r = _sampleRestaurant(badges: ['Hợp Bữa tối', 'Hợp thời tiết']);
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

    expect(find.text('Hợp thời tiết'), findsOneWidget);
    expect(find.text('Hợp Bữa tối'), findsNothing);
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

  testWidgets('MapScreen hiển thị đủ 3 nút Bắt đầu, Thực đơn, Chi tiết quán không cắt/tràn ở màn 360px & 390px', (tester) async {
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
      expect(find.text('Thực đơn'), findsOneWidget);
      expect(find.text('Chi tiết quán'), findsOneWidget);

      // Xác nhận toàn bộ box của nút 'Chi tiết quán' nằm hoàn toàn bên trong chiều ngang màn hình
      final detailBox = tester.getRect(find.text('Chi tiết quán'));
      expect(detailBox.right, lessThanOrEqualTo(size.width));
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
}
