import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/utils/location_guard.dart';

class _CleanupMockApiService extends ApiService {
  double? lastCuratedLat;
  double? lastCuratedLon;
  bool emptyCuratedHub;
  bool throwOnCuratedHub;
  final List<Restaurant> restaurants;

  _CleanupMockApiService({
    this.emptyCuratedHub = false,
    this.throwOnCuratedHub = false,
    List<Restaurant>? restaurants,
  }) : restaurants = restaurants ??
            [
              Restaurant(
                id: 1,
                name: 'Phở Gia Lâm Thật',
                address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
                latitude: 21.0065,
                longitude: 105.9325,
                rating: 4.7,
                reviewsCount: 120,
                isSponsor: true,
              ),
              Restaurant(
                id: 2,
                name: 'Bún Chả Nông Nghiệp',
                address: 'Ngô Xuân Quảng, Gia Lâm',
                latitude: 21.0070,
                longitude: 105.9330,
                rating: 4.5,
                reviewsCount: 54,
                isSponsor: false,
              ),
            ],
        super();

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 50}) async => restaurants;

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async => CurrentWeather(
        temperature: 22.0,
        feelsLike: 23.0,
        humidity: 70,
        condition: 'Clear',
        description: 'Trời quang',
        latitude: lat ?? LocationGuard.giaLamCenterLat,
        longitude: lon ?? LocationGuard.giaLamCenterLon,
        locationName: 'Gia Lâm',
      );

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
    lastCuratedLat = lat;
    lastCuratedLon = lon;
    if (throwOnCuratedHub) {
      throw Exception('Network timeout');
    }
    if (emptyCuratedHub) {
      return CuratedHubResponse(
        context: RecommendationContext(
          mealPeriod: 'Bữa trưa',
          mealTimeRange: '11:00 - 13:30',
          weatherDesc: 'Trời quang',
          targetCaloriesDisplay: '500 - 650 kcal',
          disclaimer: '',
        ),
        top3QuickPicks: const [],
        nutritionPicks: const [],
        criticPicks: const [],
        budgetPicks: const [],
      );
    }
    return CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Trời quang',
        targetCaloriesDisplay: '500 - 650 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: restaurants,
      nutritionPicks: restaurants,
      criticPicks: const [],
      budgetPicks: const [],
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
  }) async => null;

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => [];

  Future<List<Restaurant>> getFavouriteRestaurants(int userId, {int limit = 200}) async => [];

  @override
  Future<UserProfile> getUserProfile(int userId) async => UserProfile(
        id: 1,
        userId: userId,
        heightCm: 172,
        weightKg: 70,
        bmi: 23.7,
        bmiCategory: 'normal',
        targetGoal: 'lose_weight',
      );
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = null;
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  group('REQ-040: LocationGuard (Happy + Edge + Case SAI S1/S2)', () {
    test('Happy path: GPS trong Gia Lâm giữ nguyên tọa độ và tên khu vực', () {
      final res = LocationGuard.resolveQueryAnchor(
        deviceLat: 21.0080,
        deviceLon: 105.9350,
        resolvedAreaName: 'Trâu Quỳ, Gia Lâm',
      );
      expect(res.isOutOfCoverage, isFalse);
      expect(res.lat, closeTo(21.0080, 0.0001));
      expect(res.lon, closeTo(105.9350, 0.0001));
      expect(res.displayAreaName, 'Trâu Quỳ, Gia Lâm');
    });

    test('Xom Pho / Xóm Phố từ OpenWeather tự động chuẩn hóa về Gia Lâm - Hà Nội', () {
      final resVi = LocationGuard.resolveQueryAnchor(
        deviceLat: 21.0062,
        deviceLon: 105.9323,
        resolvedAreaName: 'Xom Pho',
        isVietnamese: true,
      );
      expect(resVi.displayAreaName, 'Gia Lâm - Hà Nội');

      final resEn = LocationGuard.resolveQueryAnchor(
        deviceLat: 21.0062,
        deviceLon: 105.9323,
        resolvedAreaName: 'xóm phố',
        isVietnamese: false,
      );
      expect(resEn.displayAreaName, 'Gia Lam - Hanoi');
    });

    test('Case SAI S1/S2: GPS ngoài vùng phủ sóng (Phú Thọ ~76km) neo về tâm Gia Lâm', () {
      final res = LocationGuard.resolveQueryAnchor(
        deviceLat: 21.282743,
        deviceLon: 105.255325,
        resolvedAreaName: 'Huyện Tam Thanh',
      );
      expect(res.isOutOfCoverage, isTrue);
      expect(res.lat, LocationGuard.giaLamCenterLat);
      expect(res.lon, LocationGuard.giaLamCenterLon);
      expect(res.displayAreaName, 'Gia Lâm - Hà Nội');
    });

    test('Case SAI S1/S2: null, NaN, Infinity, (0,0), vượt biên [-90..90]/[-180..180] fallback an toàn', () {
      final invalidPairs = <(double?, double?)>[
        (null, null),
        (double.nan, 105.9),
        (21.0, double.infinity),
        (0.0, 0.0),
        (95.0, 105.9),
        (21.0, -181.0),
      ];
      for (final pair in invalidPairs) {
        expect(LocationGuard.isValidCoordinate(pair.$1, pair.$2), isFalse);
        final res = LocationGuard.resolveQueryAnchor(
          deviceLat: pair.$1,
          deviceLon: pair.$2,
        );
        expect(res.isOutOfCoverage, isTrue);
        expect(res.lat, LocationGuard.giaLamCenterLat);
        expect(res.lon, LocationGuard.giaLamCenterLon);
      }
    });
  });

  group('REQ-040: Khắc phục dữ liệu ngoài vùng & Dọn UI thừa 5 màn hình', () {
    testWidgets('ExploreScreen fallback về Gia Lâm khi GPS ở Phú Thọ và khi curated-hub trả rỗng', (tester) async {
      tester.view.physicalSize = const Size(400, 900);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      LocationService.debugProvider = () async => {'lat': 21.282743, 'lon': 105.255325};
      final api = _CleanupMockApiService(emptyCuratedHub: true);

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

      // Phải truyền tọa độ tâm Gia Lâm thay vì tọa độ Phú Thọ
      expect(api.lastCuratedLat, LocationGuard.giaLamCenterLat);
      expect(api.lastCuratedLon, LocationGuard.giaLamCenterLon);
      // Dù curated-hub rỗng vẫn fallback lấy quán tài trợ (Guest) và hiển thị Top 3
      expect(find.text('Phở Gia Lâm Thật'), findsWidgets);
      expect(find.text('Bún Chả Nông Nghiệp'), findsNothing);
    });

    testWidgets('ExploreScreen (Case SAI S8): API curated-hub lỗi mạng vẫn fallback an toàn, không crash', (tester) async {
      final api = _CleanupMockApiService(throwOnCuratedHub: true);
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

      expect(find.text('Phở Gia Lâm Thật'), findsWidgets);
      expect(tester.takeException(), isNull);
    });

    testWidgets('HomeScreen đồng bộ nhãn Gia Lâm khi GPS ở Phú Thọ và loại bỏ khối thừa', (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      LocationService.debugProvider = () async => {'lat': 21.282743, 'lon': 105.255325};
      final api = _CleanupMockApiService();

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

      expect(find.text('Gia Lâm - Hà Nội'), findsOneWidget);
      expect(find.byKey(const ValueKey('home_search_button')), findsOneWidget);
      expect(find.byKey(const ValueKey('home_nearest_places_section')), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('FavouritesScreen mặc định mở tab Nhà hàng và không overflow màn rộng', (tester) async {
      tester.view.physicalSize = const Size(900, 700);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _CleanupMockApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: api,
            currentUser: RoleLoginResponse(
              role: 'user',
              id: 3,
              email: 'user@example.com',
              sessionId: 'sess',
            ),
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Mặc định đang ở tab Nhà hàng
      expect(find.text('Chưa có quán ăn yêu thích'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('AccountScreen (Khách & Đã đăng nhập) bỏ icon ⚡ lặp và bỏ thẻ thừa', (tester) async {
      final api = _CleanupMockApiService();

      // 1. Chế độ Khách: không lặp ⚡ và không có thẻ Lợi ích thừa
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: null,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Không còn nút đăng nhập 1 chạm
      expect(find.text('Đăng nhập 1 chạm (user@example.com)'), findsNothing);
      expect(find.textContaining('⚡'), findsNothing);
      expect(find.text('Lợi ích khi đăng nhập thành viên'), findsNothing);

      // 2. Chế độ Đã đăng nhập: gọn 1 card menu có Ngôn ngữ, bỏ thẻ sức khỏe chi tiết thừa
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: RoleLoginResponse(
              role: 'user',
              id: 3,
              fullName: 'Test User',
              email: 'user@example.com',
              sessionId: 'sess',
            ),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Cluster 6 (REQ-070): AccountScreen không còn mục chuyển đổi Ngôn ngữ
      expect(find.text('Ngôn ngữ'), findsNothing);
      expect(find.text('Phiên bản ứng dụng'), findsOneWidget);
      expect(find.text('Chiều cao'), findsNothing);
    });
  });
}
