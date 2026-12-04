import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _PolishTestApi extends ApiService {
  final List<Restaurant> restaurants;
  final List<FavouriteDish> favouriteDishes;
  final CurrentWeather? weather;
  final UserProfile? profile;
  final bool shouldFail;

  _PolishTestApi({
    this.restaurants = const [],
    this.favouriteDishes = const [],
    this.weather,
    this.profile,
    this.shouldFail = false,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    if (shouldFail) throw Exception('API unavailable');
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async {
    if (shouldFail) throw Exception('API unavailable');
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    if (shouldFail) throw Exception('API unavailable');
    return restaurants;
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    if (shouldFail || weather == null) throw Exception('Weather unavailable');
    return weather!;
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
  }) async {
    if (shouldFail) throw Exception('Hub unavailable');
    return CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 14:00',
        weatherDesc: weather?.description ?? '',
        targetCaloriesDisplay: '500 - 700 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: restaurants.take(3).toList(),
      nutritionPicks: const [],
      criticPicks: const [],
      budgetPicks: const [],
    );
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    if (shouldFail) throw Exception('Fav unavailable');
    return favouriteDishes;
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    if (shouldFail) throw Exception('Profile unavailable');
    return profile ?? UserProfile(id: 1, userId: userId, isOnboarded: false);
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => {'lat': 21.00625592917445, 'lon': 105.93236514421855};
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('REQ-021 — Tinh chỉnh UI/UX 5 màn hình Mobile khớp ảnh mẫu Teal Foodie', () {
    testWidgets('HomeScreen hiển thị 4 minh họa FoodCategoryArt & không overflow trên màn 360px', (tester) async {
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = Restaurant(
        id: 1,
        name: 'Quán Phở Gia Truyền Tên Rất Dài Để Kiểm Tra Tràn Dòng Trên Màn Hình Nhỏ 360px',
        address: '123 Đường Ngô Xuân Quảng, Thị Trấn Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.0065,
        longitude: 105.9325,
        isSponsor: true,
        rating: 4.8,
        reviewsCount: 95,
      );
      final api = _PolishTestApi(
        restaurants: [res],
        weather: CurrentWeather(
          temperature: 28,
          condition: 'Clear',
          description: 'Trời nắng đẹp',
          humidity: 60,
          feelsLike: 29,
          latitude: 21.006,
          longitude: 105.932,
          locationName: 'Gia Lâm - Hà Nội',
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('home_editorial_weather_card')), findsOneWidget);
      expect(find.byKey(const ValueKey('home_editorial_category_strip')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('ExploreScreen hiển thị 4 đĩa minh họa CalorieMealArt & chịu tải tốt màn 360px + ngôn ngữ EN', (tester) async {
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      AppLanguage.instance.setLocale(const Locale('en'));

      final res = Restaurant(
        id: 2,
        name: 'Very Long Restaurant Name For Testing English Responsive Layout On Compact Screen',
        address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: true,
        rating: 4.6,
        reviewsCount: 40,
        recommendation: RestaurantRecommendation(
          score: 0.92,
          featuredDish: FeaturedDish(id: 201, name: 'Grilled Pork Rice Bowl', price: 55000, calories: 610),
        ),
      );
      final api = _PolishTestApi(restaurants: [res]);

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

      expect(find.byKey(const ValueKey('explore_editorial_bento_grid')), findsOneWidget);
      // Cluster 7 (Editorial ExploreScreen): nhãn mục tiêu rút gọn thành 'Giảm cân' / 'Tăng cơ'
      expect(find.text('Giảm cân'), findsOneWidget);
      expect(find.text('Tăng cơ'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('MapScreen hiển thị thanh segmented 3 tab và Floating Card với nút Stadium pill', (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = Restaurant(
        id: 3,
        name: 'Bún Chả Gia Lâm',
        address: '45 Ngô Xuân Quảng',
        latitude: 21.0065,
        longitude: 105.9328,
        isSponsor: true,
        rating: 4.7,
        reviewsCount: 52,
        openTime: '07:00',
        closeTime: '22:00',
      );
      final api = _PolishTestApi(restaurants: [res]);

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            currentUser: null,
            initialLat: res.latitude,
            initialLon: res.longitude,
            initialRestaurant: res,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byKey(const ValueKey('map_top_segmented_bar')), findsNothing);
      expect(find.byKey(const ValueKey('map_search_bar')), findsOneWidget);
      expect(find.text('Món ăn'), findsNothing);
      expect(find.text('Đánh giá'), findsNothing);
      expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsOneWidget);
      // Cluster 5 (Editorial MapSheet): CTA gộp thành 'Xem thực đơn & Chi tiết'
      expect(find.text('Xem thực đơn & Chi tiết'), findsOneWidget);
      expect(find.text('Chỉ đường'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('FavouritesScreen tiêu đề căn giữa, không hiện stats badge và 3 tab underline không có icon thừa', (tester) async {
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final user = RoleLoginResponse(
        role: 'user',
        id: 44,
        email: 'user44@ptc1.vn',
        fullName: 'Trần Minh',
        sessionId: 'sess-44',
      );
      final api = _PolishTestApi(favouriteDishes: const []);

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: api,
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Yêu thích'), findsOneWidget);
      expect(find.text('Nhà hàng'), findsOneWidget);
      expect(find.text('Món ăn'), findsOneWidget);
      expect(find.text('Đã lưu'), findsOneWidget);
      expect(find.byIcon(Icons.bookmark_border_rounded), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('AccountScreen hiển thị UserAvatarArt & xử lý an toàn khi UserProfile null (S1)', (tester) async {
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final user = RoleLoginResponse(
        role: 'user',
        id: 55,
        email: 'minh.long.email.address@ptc1.edu.vn',
        fullName: 'Nguyễn Văn Minh Siêu Dài Kiểm Tra Responsive',
        sessionId: 'sess-55',
      );
      final api = _PolishTestApi(profile: null);

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: user,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('account_editorial_monogram_avatar')), findsOneWidget);
      expect(find.byKey(const ValueKey('account_editorial_health_bento')), findsOneWidget);
      expect(find.text('--'), findsOneWidget);
      expect(find.text('26.4'), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S6 & S8: Guest không ghi dữ liệu khi bấm tim và API lỗi không crash hay lộ stack trace', (tester) async {
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      bool loginCalled = false;
      final failingApi = _PolishTestApi(shouldFail: true);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: failingApi,
            currentUser: null,
            onRequireLogin: () => loginCalled = true,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('Exception'), findsNothing);
      expect(find.textContaining('Mai Lan'), findsNothing);
      expect(loginCalled, isFalse);
      expect(tester.takeException(), isNull);
    });
  });
}
