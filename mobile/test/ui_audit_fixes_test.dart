import 'dart:async';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/app.dart';
import 'package:mobile/config/env.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/utils/location_guard.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:mobile/widgets/auth_form_modal.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';
import 'package:mobile/widgets/search_history_block.dart';
import 'package:mobile/widgets/student_preferences_sheet.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _AuditMockApi extends ApiService {
  List<Restaurant> restaurants;
  List<Dish> dishes;
  List<Restaurant> remoteFavRestaurants;
  List<FavouriteDish> remoteFavDishes;
  bool luckyPickThrowError;
  double? lastLuckyPickLat;
  double? lastLuckyPickLon;
  int favRestaurantsFetchCount = 0;
  int favDishesFetchCount = 0;
  bool failFavRestaurants = false;
  bool failFavDishes = false;
  Completer<List<Restaurant>>? pendingFavRestaurantsCompleter;
  Completer<List<FavouriteDish>>? pendingFavDishesCompleter;

  _AuditMockApi({
    this.restaurants = const [],
    this.dishes = const [],
    this.remoteFavRestaurants = const [],
    this.remoteFavDishes = const [],
    this.luckyPickThrowError = false,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async => restaurants;

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({int limit = 100, String? hub}) async => restaurants;

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async =>
      restaurants;

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => dishes;

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async => [];

  @override
  Future<List<String>> getAllergens({bool forceRefresh = false}) async => ['Hải sản', 'Đậu phộng', 'Sữa'];

  @override
  Future<List<String>> getDishTags({bool forceRefresh = false}) async => ['#cơm_bình_dân', '#ăn_vặt'];

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async => CurrentWeather(
        temperature: 26.0,
        feelsLike: 28.0,
        condition: 'Clear',
        description: 'Trời quang',
        icon: '01d',
        humidity: 60,
        latitude: lat ?? 21.006,
        longitude: lon ?? 105.932,
      );

  @override
  Future<UserProfile> getUserProfile(int userId) async => UserProfile(id: userId, userId: userId);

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
  }) async {
    return CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: restaurants.take(3).toList(),
      nutritionPicks: restaurants.take(2).toList(),
      criticPicks: restaurants.take(2).toList(),
      budgetPicks: restaurants.take(2).toList(),
    );
  }

  @override
  Future<LuckyPickResponse?> getLuckyPick({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async {
    lastLuckyPickLat = lat;
    lastLuckyPickLon = lon;
    if (luckyPickThrowError) {
      throw Exception('Network error');
    }
    return LuckyPickResponse(
      context: RecommendationContext(
        mealPeriod: 'Trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      restaurant: null,
      quote: '',
    );
  }

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async {
    return RestaurantRouteData(
      restaurantId: restaurantId,
      restaurantName: 'Quán Test HVNN',
      rawCoordinates: [
        [userLon, userLat],
        [105.9324, 21.0063],
      ],
      distanceMeters: 650,
      durationSeconds: 480,
      isFallback: false,
    );
  }

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async {
    favRestaurantsFetchCount++;
    if (pendingFavRestaurantsCompleter != null) {
      return pendingFavRestaurantsCompleter!.future;
    }
    if (failFavRestaurants) {
      throw Exception('Fetch fav restaurants failed');
    }
    return remoteFavRestaurants;
  }

  @override
  Future<List<Restaurant>> syncFavouriteRestaurants(int userId, List<int> restaurantIds) async {
    favRestaurantsFetchCount++;
    if (pendingFavRestaurantsCompleter != null) {
      return pendingFavRestaurantsCompleter!.future;
    }
    if (failFavRestaurants) {
      throw Exception('Sync fav restaurants failed');
    }
    return remoteFavRestaurants;
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    favDishesFetchCount++;
    if (pendingFavDishesCompleter != null) {
      return pendingFavDishesCompleter!.future;
    }
    if (failFavDishes) {
      throw Exception('Fetch fav dishes failed');
    }
    return remoteFavDishes;
  }
}

Restaurant _makeRestaurant({
  int id = 1,
  String name = 'Quán Test HVNN',
  double lat = 21.006256,
  double lon = 105.932365,
  bool isSponsor = true,
  double? rating = 4.6,
}) {
  return Restaurant(
    id: id,
    name: name,
    address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
    latitude: lat,
    longitude: lon,
    isSponsor: isSponsor,
    rating: rating,
    reviewsCount: 12,
    openTime: '07:00',
    closeTime: '22:00',
    isActive: true,
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    SearchHistoryManager.clear();
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => {'lat': 21.006256, 'lon': 105.932365};
    Env.activePort = 8001;
  });

  tearDown(() {
    LocationService.debugProvider = null;
    SearchHistoryManager.clear();
    AppLanguage.instance.setLocale(const Locale('vi'));
    Env.activePort = 8001;
  });

  group('MOB-001: Explore Gacha anchor, HTTP fallback port & error vs empty UI', () {
    test('S7: _requestWithFallback restores Env.activePort when fallback port returns 404 or 500', () async {
      Env.activePort = 8001;
      final client404 = MockClient((req) async {
        if (req.url.port == 8001) {
          throw http.ClientException('Failed to fetch', req.url);
        }
        return http.Response('{"detail":"Not Found"}', 404);
      });
      final api404 = ApiService(client: client404);
      await expectLater(
        () => api404.getLuckyPick(lat: 21.006, lon: 105.932),
        throwsException,
      );
      expect(Env.activePort, 8001);

      final client500 = MockClient((req) async {
        if (req.url.port == 8001) {
          throw http.ClientException('ClientException: Failed to fetch', req.url);
        }
        return http.Response('{"detail":"Internal Server Error"}', 500);
      });
      final api500 = ApiService(client: client500);
      await expectLater(
        () => api500.getLuckyPick(lat: 21.006, lon: 105.932),
        throwsException,
      );
      expect(Env.activePort, 8001);
    });

    testWidgets(
        'S2 & S6/S7: Far GPS resolves to HVNN anchor; network error shows retry error UI (not empty msg); 200 null shows empty msg',
        (
      tester,
    ) async {
      LocationService.debugProvider = () async => {'lat': 10.7769, 'lon': 106.7009}; // TP.HCM (>1000km)
      final api = _AuditMockApi(
        restaurants: [_makeRestaurant(id: 10, isSponsor: true)],
        luckyPickThrowError: true,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: ExploreScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Chọn ngẫu nhiên'));
      await tester.pumpAndSettle();

      // Anchor must be Gia Lâm HVNN (not raw 10.7769, 106.7009)
      expect(api.lastLuckyPickLat, closeTo(LocationGuard.giaLamCenterLat, 0.0001));
      expect(api.lastLuckyPickLon, closeTo(LocationGuard.giaLamCenterLon, 0.0001));

      // Error state shown instead of "Chưa tìm thấy quán phù hợp quanh đây!"
      expect(find.byKey(const ValueKey('gacha-error')), findsOneWidget);
      expect(find.text('Chưa tìm thấy quán phù hợp quanh đây!'), findsNothing);
      expect(find.text('Thử lại'), findsOneWidget);

      // Now simulate 200 {restaurant: null} and tap retry
      api.luckyPickThrowError = false;
      await tester.tap(find.text('Thử lại'));
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('gacha-empty')), findsOneWidget);
      expect(find.text('Chưa tìm thấy quán phù hợp quanh đây!'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });

  group('MOB-002: MapScreen logout clears active route without null crash', () {
    testWidgets('S6/S7: Logout with active non-sponsor route clears route cleanly without TypeError', (tester) async {
      final nonSponsor = _makeRestaurant(id: 55, name: 'Quán Thường Route', isSponsor: false);
      final api = _AuditMockApi(restaurants: [nonSponsor]);
      final user = RoleLoginResponse(
        role: 'user',
        id: 5,
        email: 'u5@ptc1.vn',
        fullName: 'Nguyễn An',
        sessionId: 's5',
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            currentUser: user,
            initialLat: nonSponsor.latitude,
            initialLon: nonSponsor.longitude,
            initialRestaurant: nonSponsor,
            routeRequestId: 1,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Route sheet is visible
      expect(find.text('Bắt đầu'), findsOneWidget);

      // Rebuild with currentUser: null (logout)
      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            currentUser: null,
            initialLat: nonSponsor.latitude,
            initialLon: nonSponsor.longitude,
            initialRestaurant: nonSponsor,
            routeRequestId: 1,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(find.text('Bắt đầu'), findsNothing);
      expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsNothing);
    });
  });

  group('MOB-004: Live inline height/weight validation', () {
    testWidgets(
        'S1/S2: OnboardingSurveyDialog validates height (50..260) and weight (10..300) live and preserves Save message',
        (
      tester,
    ) async {
      final api = _AuditMockApi();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: OnboardingSurveyDialog(
              api: api,
              userId: 1,
              onCompleted: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('2. Thể Chất'));
      await tester.pumpAndSettle();

      final heightField = find.byKey(const ValueKey('onboarding_height_field'));
      final weightField = find.byKey(const ValueKey('onboarding_weight_field'));

      // Boundary below min
      await tester.enterText(heightField, '49');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_height_error')), findsOneWidget);
      expect(find.text('Từ 50 - 260 cm'), findsOneWidget);

      // Boundary valid min & max
      await tester.enterText(heightField, '50');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_height_error')), findsNothing);

      await tester.enterText(heightField, '260');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_height_error')), findsNothing);

      // Boundary above max
      await tester.enterText(heightField, '261');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_height_error')), findsOneWidget);

      // Weight boundaries
      await tester.enterText(weightField, '9');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_weight_error')), findsOneWidget);
      expect(find.text('Từ 10 - 300 kg'), findsOneWidget);

      await tester.enterText(weightField, '10');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_weight_error')), findsNothing);

      await tester.enterText(weightField, '301');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_weight_error')), findsOneWidget);

      // Fix weight and clear height after touching -> empty height rejected live & on Save
      await tester.enterText(weightField, '60');
      await tester.enterText(heightField, '');
      await tester.pump();
      expect(find.byKey(const ValueKey('onboarding_height_error')), findsOneWidget);

      await tester.tap(find.text('Lưu & Hoàn tất'));
      await tester.pumpAndSettle();
      expect(find.text('Chiều cao phải là số từ 50 đến 260 cm.'), findsOneWidget);
    });

    testWidgets('S1/S2: NutritionSurveyScreen _editNumber shows live inline error on invalid/empty input',
        (tester) async {
      final api = _AuditMockApi();
      await tester.pumpWidget(
        MaterialApp(
          home: NutritionSurveyScreen(api: api),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('165'));
      await tester.pumpAndSettle();

      await tester.enterText(find.byType(TextField), '49');
      await tester.pump();
      expect(find.text('Vui lòng nhập từ 50 đến 260'), findsOneWidget);

      await tester.enterText(find.byType(TextField), '');
      await tester.pump();
      expect(find.text('Vui lòng nhập từ 50 đến 260'), findsOneWidget);

      await tester.enterText(find.byType(TextField), '170');
      await tester.pump();
      expect(find.text('Vui lòng nhập từ 50 đến 260'), findsNothing);
    });
  });

  group('MOB-005: Mouse click reliability & hit-testing hardening', () {
    test('AppScrollBehavior excludes PointerDeviceKind.mouse while MouseDraggable includes it', () {
      const behavior = AppScrollBehavior();
      expect(behavior.dragDevices.contains(PointerDeviceKind.mouse), isFalse);
      expect(behavior.dragDevices.contains(PointerDeviceKind.touch), isTrue);
    });

    testWidgets('Guest AccountScreen handles mouse pointer clicks reliably on CTA and list tiles', (tester) async {
      final api = _AuditMockApi();
      await tester.pumpWidget(
        MaterialApp(
          scrollBehavior: const AppScrollBehavior(),
          home: AccountScreen(
            api: api,
            currentUser: null,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Mouse tap on "Danh sách yêu thích" inside vertical ListView
      final favFinder = find.byKey(const ValueKey('account_favourites_link'));
      await tester.ensureVisible(favFinder);
      await tester.pumpAndSettle();
      final favCenter = tester.getCenter(favFinder);
      final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
      await mouse.addPointer(location: favCenter);
      await tester.pump();
      await mouse.down(favCenter);
      await tester.pump(const Duration(milliseconds: 30));
      await mouse.up();
      await tester.pumpAndSettle();
      expect(find.text('Đăng nhập để sử dụng tính năng này'), findsOneWidget);
      await mouse.removePointer();

      // Mouse tap on "Đăng nhập / Đăng ký"
      final loginFinder = find.text('Đăng nhập / Đăng ký');
      await tester.ensureVisible(loginFinder);
      await tester.pumpAndSettle();
      final loginCenter = tester.getCenter(loginFinder);
      final mouse2 = await tester.createGesture(kind: PointerDeviceKind.mouse);
      await mouse2.addPointer(location: loginCenter);
      await tester.pump();
      await mouse2.down(loginCenter);
      await tester.pump(const Duration(milliseconds: 30));
      await mouse2.up();
      await tester.pumpAndSettle();
      expect(find.text('Đăng nhập khách hàng'), findsOneWidget);
      await mouse2.removePointer();
    });

    testWidgets('PressableScale and StaggeredFadeSlide disable transformHitTests', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StaggeredFadeSlide(
              index: 1,
              child: PressableScale(
                child: Material(
                  type: MaterialType.transparency,
                  child: InkWell(onTap: () {}, child: const Text('Tap Me')),
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 50));

      final pressableTransforms = tester
          .widgetList<Transform>(
            find.descendant(of: find.byType(PressableScale), matching: find.byType(Transform)),
          )
          .toList();
      final slideTransforms = tester
          .widgetList<Transform>(
            find.descendant(of: find.byType(StaggeredFadeSlide), matching: find.byType(Transform)),
          )
          .toList();
      expect(pressableTransforms, isNotEmpty);
      expect(slideTransforms, isNotEmpty);
      for (final t in [...pressableTransforms, ...slideTransforms]) {
        expect(t.transformHitTests, isFalse);
      }
      await tester.pumpAndSettle();
    });
  });

  group('MOB-006: Concurrent favorites sync & listener notification', () {
    test(
        'S7: Concurrent FavoriteRestaurantsService.getFavorites shares one in-flight future, retries after failure, and notifies listeners',
        () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final service = FavoriteRestaurantsService();
      service.setMockPrefs(prefs);
      service.clearCache();

      final api = _AuditMockApi(
        remoteFavRestaurants: [_makeRestaurant(id: 77, name: 'Quán Synced')],
      );

      // 1. Failure must NOT mark user synced
      api.failFavRestaurants = true;
      final failedRes = await service.getFavorites(10, api: api);
      expect(failedRes, isEmpty);
      expect(api.favRestaurantsFetchCount, 1);

      // 2. Concurrent calls while in-flight share one API call & notify listeners
      api.failFavRestaurants = false;
      final completer = Completer<List<Restaurant>>();
      api.pendingFavRestaurantsCompleter = completer;
      int notifyCount = 0;
      void listener() => notifyCount++;
      service.addListener(listener);
      addTearDown(() => service.removeListener(listener));

      final f1 = service.getFavorites(10, api: api);
      final f2 = service.getFavorites(10, api: api);
      expect(identical(f1, f2), isTrue);
      await Future<void>.delayed(Duration.zero);
      expect(api.favRestaurantsFetchCount, 2);

      completer.complete(api.remoteFavRestaurants);
      final r1 = await f1;
      final r2 = await f2;
      expect(r1.length, 1);
      expect(r2.length, 1);
      expect(notifyCount, greaterThanOrEqualTo(1));
    });

    test('S7: Concurrent FavoriteDishesService.getFavorites shares one in-flight future and notifies listeners',
        () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final service = FavoriteDishesService();
      service.setMockPrefs(prefs);
      service.clearCache();

      final api = _AuditMockApi(
        remoteFavDishes: [
          FavouriteDish(
            id: 1,
            userId: 11,
            dishId: 901,
            createdAt: '2026-12-01',
            dish: Dish(id: 901, restaurantId: 1, name: 'Phở Bò', price: 45000),
          ),
        ],
      );

      final completer = Completer<List<FavouriteDish>>();
      api.pendingFavDishesCompleter = completer;
      int notifyCount = 0;
      void listener() => notifyCount++;
      service.addListener(listener);
      addTearDown(() => service.removeListener(listener));

      final f1 = service.getFavorites(11, api: api);
      final f2 = service.getFavorites(11, api: api);
      expect(identical(f1, f2), isTrue);
      await Future<void>.delayed(Duration.zero);
      expect(api.favDishesFetchCount, 1);

      completer.complete(api.remoteFavDishes);
      final d1 = await f1;
      final d2 = await f2;
      expect(d1.length, 1);
      expect(d2.length, 1);
      expect(notifyCount, greaterThanOrEqualTo(1));
    });
  });

  group('MOB-007: MapScreen fallback distance, control collision & inline route notice', () {
    test('MapScreen.overlapsRightControlColumn suppresses labels overlapping right controls', () {
      const mapSize = Size(390, 844);
      // Right control column sits at x ~ [318..386], y ~ [60..336]
      expect(MapScreen.overlapsRightControlColumn(const Offset(350, 180), mapSize), isTrue);
      // Far left marker should not overlap
      expect(MapScreen.overlapsRightControlColumn(const Offset(100, 180), mapSize), isFalse);
      // Below controls should not overlap
      expect(MapScreen.overlapsRightControlColumn(const Offset(350, 500), mapSize), isFalse);
    });

    testWidgets(
        'Far GPS (>50km) uses HVNN anchor distance in sheet and shows inline route banner without bottom SnackBar', (
      tester,
    ) async {
      LocationService.debugProvider = () async => {'lat': 20.3000, 'lon': 105.932365}; // ~78 km south
      final target = _makeRestaurant(
        id: 22,
        name: 'Quán Cạnh HVNN',
        lat: LocationGuard.giaLamCenterLat,
        lon: LocationGuard.giaLamCenterLon,
        isSponsor: true,
      );
      final api = _AuditMockApi(restaurants: [target]);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MapScreen(
              api: api,
              currentUser: null,
              initialLat: target.latitude,
              initialLon: target.longitude,
              initialRestaurant: target,
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Distance shown from HVNN anchor (0 m), not ~78 km, with fallback label
      expect(find.byKey(const ValueKey('restaurant_distance_km_text')), findsOneWidget);
      final distText = tester.widget<Text>(find.byKey(const ValueKey('restaurant_distance_km_text')));
      expect(distText.data, 'Khoảng cách: 0 m');
      expect(find.byKey(const ValueKey('restaurant_distance_fallback_label')), findsOneWidget);

      // Tap Directions -> inline banner inside route sheet, NO SnackBar covering bottom sheet
      await tester.tap(find.text('Chỉ đường'));
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('route_gps_fallback_banner')), findsOneWidget);
      expect(find.byType(SnackBar), findsNothing);
    });

    testWidgets(
        'Mid-range GPS (18km..50km, e.g. ~21km) shows real GPS distance in restaurant sheet without HVNN fallback label', (
      tester,
    ) async {
      // Hạp Lĩnh, Bắc Ninh (~21.4 km northeast of HVNN Gia Lâm, >18 km coverageRadiusKm but <49.5 km routing limit)
      LocationService.debugProvider = () async => {'lat': 21.1480, 'lon': 106.0700};
      final target = _makeRestaurant(
        id: 23,
        name: 'Nhà Hàng Thanh Tú',
        lat: LocationGuard.giaLamCenterLat,
        lon: LocationGuard.giaLamCenterLon,
        isSponsor: true,
      );
      final api = _AuditMockApi(restaurants: [target]);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MapScreen(
              api: api,
              currentUser: null,
              initialLat: target.latitude,
              initialLon: target.longitude,
              initialRestaurant: target,
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final expectedKm = LocationGuard.distanceKm(
        21.1480,
        106.0700,
        target.latitude,
        target.longitude,
      );
      expect(expectedKm, greaterThan(18.0));
      expect(expectedKm, lessThan(49.5));

      expect(find.byKey(const ValueKey('restaurant_distance_km_text')), findsOneWidget);
      final distText = tester.widget<Text>(find.byKey(const ValueKey('restaurant_distance_km_text')));
      expect(distText.data, 'Khoảng cách: ${expectedKm.toStringAsFixed(1)} km');
      expect(find.byKey(const ValueKey('restaurant_distance_fallback_label')), findsNothing);
    });
  });

  group('MOB-008: SearchScreen top alignment & query history validation', () {
    test('S1/S2: SearchHistoryManager.add rejects >60 chars and symbol-only strings', () {
      SearchHistoryManager.clear();
      SearchHistoryManager.add('!@#\$%^&*()');
      SearchHistoryManager.add('   ---   ');
      SearchHistoryManager.add('a' * 61);
      expect(SearchHistoryManager.history, isEmpty);

      SearchHistoryManager.add('a' * 60);
      expect(SearchHistoryManager.history.length, 1);
      SearchHistoryManager.add('Phở Bò 123');
      expect(SearchHistoryManager.history.first, 'Phở Bò 123');
    });

    testWidgets('Initial suggestions top-aligned (no ~210px gap) & no-result query not added to history',
        (tester) async {
      tester.view.physicalSize = const Size(800, 600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _AuditMockApi(
        restaurants: [_makeRestaurant(id: 1, name: 'Phở Hà Nội', isSponsor: true)],
      );

      await tester.pumpWidget(
        MaterialApp(
          home: SearchScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      final topSponsorsPos = tester.getTopLeft(find.text('Top 5 quán tài trợ'));
      expect(topSponsorsPos.dy, lessThan(160.0));

      // Submit non-matching query -> not saved to history
      await tester.enterText(find.byType(TextField), 'zzzznonexistent');
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pumpAndSettle();
      expect(SearchHistoryManager.history, isEmpty);

      // Submit matching query -> saved to history
      await tester.enterText(find.byType(TextField), 'Phở');
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pumpAndSettle();
      expect(SearchHistoryManager.history, contains('Phở'));
    });
  });

  group('MOB-010: Restaurant auth copy, initials & narrow 360x640 textScale 1.3 fit', () {
    test('AccountScreen.computeUserInitials strips parenthetical notes and non-letters', () {
      expect(
        AccountScreen.computeUserInitials(fullName: 'Nguyễn Văn Thực Khách (Giảm cân, Dị ứng)'),
        'NK',
      );
      expect(AccountScreen.computeUserInitials(fullName: 'Trần An'), 'TA');
      expect(AccountScreen.computeUserInitials(fullName: '', email: 'guest@ptc1.vn'), 'G');
    });

    testWidgets('RestaurantDetailScreen guest favorite uses restaurant-specific prompt (not dish copy)',
        (tester) async {
      final res = _makeRestaurant(id: 88, name: 'Bún Chả Phố Cổ', isSponsor: true);
      final api = _AuditMockApi(restaurants: [res], dishes: []);

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: api,
            restaurant: res,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const ValueKey('btn_detail_save')));
      await tester.pumpAndSettle();

      expect(
        find.text('Bạn cần đăng nhập tài khoản Thực khách để lưu quán ăn này vào danh sách yêu thích.'),
        findsOneWidget,
      );
      expect(
        find.text('Bạn cần đăng nhập tài khoản Thực khách để lưu món ăn này vào danh sách yêu thích.'),
        findsNothing,
      );
    });

    testWidgets('RestaurantDetailScreen strips leading comma in address & dish detail sheet scrolls safely',
        (tester) async {
      tester.view.physicalSize = const Size(360, 480);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = _makeRestaurant(id: 89, name: 'Dơm - Vua Bánh Tráng').copyWith(
        address: ', Gia Lâm, Hà Nội',
      );
      final dish = Dish.fromJson({
        'id': 777,
        'restaurant_id': res.id,
        'name': 'Ốc mít xào dừa cay mặn ngọt #24',
        'description': 'Ốc mít tươi sống xào cùng nước cốt dừa béo ngậy, sả ớt thơm lừng, ăn kèm bánh tráng nướng.',
        'price': 60000.0,
        'calories': 310,
        'ingredients': List.generate(16, (i) => 'Nguyên liệu tươi số ${i + 1}'),
        'allergens': const ['Hải sản có vỏ', 'Đậu phộng'],
        'macro_estimate': const {
          'protein_g': 19,
          'carbs_g': 40,
          'fat_g': 8,
          'protein_pct': 24,
          'carbs_pct': 52,
          'fat_pct': 24,
          'source': 'ingredients',
        },
      });
      final api = _AuditMockApi(restaurants: [res], dishes: [dish]);

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: api,
            restaurant: res,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Gia Lâm, Hà Nội'), findsOneWidget);
      expect(find.text(', Gia Lâm, Hà Nội'), findsNothing);

      await tester.scrollUntilVisible(
        find.text(dish.displayName),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text(dish.displayName));
      await tester.pumpAndSettle();

      final scrollFinder = find.byKey(const ValueKey('detail_dish_sheet_scroll'));
      expect(scrollFinder, findsOneWidget);
      final scrollWidget = tester.widget<SingleChildScrollView>(scrollFinder);
      expect(scrollWidget.padding, const EdgeInsets.fromLTRB(20, 0, 20, 24));

      await tester.drag(scrollFinder, const Offset(0, -250));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('S10: Narrow 360x640 textScale 1.3 renders labels without 1-line clipping/overflow errors',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _AuditMockApi(restaurants: [_makeRestaurant(id: 1, isSponsor: true)]);
      final user = RoleLoginResponse(
        role: 'user',
        id: 1,
        email: 'user@example.com',
        fullName: 'Nguyễn Văn Thực Khách (Giảm cân, Dị ứng)',
        sessionId: 's1',
      );

      Widget wrapScaled(Widget child) => MaterialApp(
            builder: (context, c) => MediaQuery(
              data: MediaQuery.of(context).copyWith(textScaler: const TextScaler.linear(1.3)),
              child: c!,
            ),
            home: Scaffold(body: child),
          );

      // 1. AuthFormModal: "Ghi nhớ đăng nhập"
      await tester.pumpWidget(wrapScaled(AuthFormModal(api: api, onSuccess: (_) {})));
      await tester.pumpAndSettle();
      final rememberText = tester.widget<Text>(find.text('Ghi nhớ đăng nhập'));
      expect(rememberText.maxLines, 2);
      expect(tester.takeException(), isNull);

      // 2. ExploreScreen: "Gợi ý theo mức chi"
      await tester.pumpWidget(wrapScaled(ExploreScreen(api: api, currentUser: null, onRequireLogin: () {})));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(find.text('Gợi ý theo mức chi'), 200);
      await tester.pumpAndSettle();
      final budgetTitle = tester.widget<Text>(find.text('Gợi ý theo mức chi'));
      expect(budgetTitle.maxLines, 2);
      expect(tester.takeException(), isNull);

      // 3. StudentPreferencesSheet: "2. Bán kính tìm kiếm quanh trường"
      await tester.pumpWidget(wrapScaled(StudentPreferencesSheet(api: api, currentUser: user)));
      await tester.pumpAndSettle();
      final radiusTitle = tester.widget<Text>(find.text('2. Bán kính tìm kiếm quanh trường'));
      expect(radiusTitle.maxLines, 2);
      expect(tester.takeException(), isNull);

      // 4. AccountScreen + AccountActivityStrip: "Phiên bản ứng dụng", fullName, "2 xem · 0 đường"
      await tester.pumpWidget(
        wrapScaled(
          Column(
            children: [
              AccountActivityStrip(
                isVi: true,
                savedRestaurantsCount: 1,
                savedDishesCount: 2,
                historySummary: const AccountHistorySummary(
                  status: AccountLoadStatus.data,
                  viewedCount: 2,
                  routedCount: 0,
                ),
                onOpenFavourites: () {},
                onOpenHistory: () {},
              ),
              Expanded(
                child: AccountScreen(
                  api: api,
                  currentUser: user,
                  onLoginSuccess: (_) {},
                  onLogout: () {},
                ),
              ),
            ],
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(tester.widget<Text>(find.text('2 xem · 0 đường')).maxLines, 2);
      expect(tester.widget<Text>(find.text('Phiên bản ứng dụng')).maxLines, 2);
      expect(find.text('NK'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('RestaurantDetailScreen khử trùng nhãn chứng nhận ISO_22000 / ISO 22000', (tester) async {
      final api = _AuditMockApi();
      final restaurant = Restaurant(
        id: 46,
        name: 'Nhà Hàng Chay Cao Cấp Belotus',
        address: 'Số 47 Nguyễn Mậu Tài, Thị trấn Trâu Quỳ, Huyện Gia Lâm, Hà Nội',
        phone: '0964814806',
        latitude: 21.0105367,
        longitude: 105.9381369,
        isSponsor: true,
        serviceLicenses: const ['ATTP', 'HACCP', 'ISO_22000'],
        licenseBadges: const [
          LicenseBadgeInfo(code: 'ATTP', label: 'ATTP'),
          LicenseBadgeInfo(code: 'HACCP', label: 'HACCP'),
          LicenseBadgeInfo(code: 'ISO_22000', label: 'ISO 22000'),
        ],
        recommendation: RestaurantRecommendation(
          score: 0.9,
          badges: const ['🔥 Bán chạy', 'Chuẩn ATTP', 'HACCP', 'ISO 22000'],
          explanation: 'Gợi ý phù hợp',
          featuredDish: FeaturedDish(
            id: 159,
            name: 'Bún riêu chay',
            price: 45000,
            bestSeller: true,
          ),
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: api,
            restaurant: restaurant,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Bán chạy'), findsOneWidget);
      expect(find.text('Nhà tài trợ'), findsOneWidget);
      expect(find.text('ATTP'), findsOneWidget);
      expect(find.text('HACCP'), findsOneWidget);
      expect(find.text('ISO 22000'), findsOneWidget);
      expect(find.text('ISO_22000'), findsNothing);
    });
  });
}
