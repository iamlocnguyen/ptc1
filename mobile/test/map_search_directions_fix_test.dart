import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/shell/main_shell.dart';
import 'package:mobile/utils/location_guard.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Kiểm thử hồi quy S1–S11 cho luồng Tìm kiếm quán ăn -> Chỉ đường trên MapScreen & MainShell:
/// - S1/S2: Tọa độ quán không hợp lệ (0,0 / NaN), tọa độ ngoài giới hạn 50km
/// - S6: GPS thiết bị > 50km so với quán (fallback điểm mặc định Gia Lâm thay vì HTTP 400)
/// - S7: Race condition / gọi lặp khi đổi quán liên tiếp (discard stale response)
/// - S8/S9/S11: Timeout / SocketException -> thông báo thân thiện, không lộ stack trace, không vẽ route lỗi
/// - S3 (SQL/XSS), S4 (Auth), S5 (Authorization), S10 (File upload): không áp dụng vì luồng chỉ đường bản đồ
///   trên client không render HTML/SQL, là endpoint công khai không yêu cầu đăng nhập và không upload file.
class _RouteFixMockApiService extends ApiService {
  final List<Restaurant> restaurants = [
    Restaurant(
      id: 101,
      name: 'Phở Bò Gia Truyền Đặng Xá',
      address: 'Khu đô thị Đặng Xá, Gia Lâm, Hà Nội',
      phone: '0912345678',
      description: 'Phở bò tái nạm đặc biệt',
      latitude: 21.0185,
      longitude: 105.9450,
      openTime: '06:00',
      closeTime: '22:00',
      isActive: true,
      isSponsor: true,
      rating: 4.8,
    ),
    Restaurant(
      id: 102,
      name: 'Bún Chả Trâu Quỳ',
      address: 'Thị trấn Trâu Quỳ, Gia Lâm, Hà Nội',
      phone: '0987654321',
      description: 'Bún chả nướng than hoa',
      latitude: 21.0040,
      longitude: 105.9380,
      openTime: '07:00',
      closeTime: '21:00',
      isActive: true,
      isSponsor: true,
      rating: 4.6,
    ),
  ];

  int walkingRouteCalls = 0;
  double? lastRouteUserLat;
  double? lastRouteUserLon;
  int? lastRouteRestaurantId;
  Future<RestaurantRouteData> Function({
    required int restaurantId,
    required double userLat,
    required double userLon,
    required String mode,
  })? customRouteHandler;

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({
    String? hub,
    int limit = 100,
  }) async {
    return restaurants;
  }

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => [];

  @override
  Future<RestaurantReviewsData> getRestaurantReviews(
    int restaurantId, {
    int skip = 0,
    int limit = 20,
  }) async {
    return const RestaurantReviewsData(
      restaurantId: 101,
      averageRating: 4.8,
      reviewsCount: 0,
      reviews: [],
    );
  }

  @override
  Future<String> reverseMap(double lat, double lon) async {
    return 'Trâu Quỳ, Gia Lâm, Hà Nội';
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 25.0,
      condition: 'Clear',
      description: 'Trời quang đãng',
      humidity: 60,
      latitude: 21.0062,
      longitude: 105.9324,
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
    int? seed,
  }) async {
    return null;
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
    return null;
  }

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async => [];

  @override
  Future<void> recordUserHistory({
    required int userId,
    required int restaurantId,
    required String actionType,
    String? weatherLabel,
  }) async {}

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async {
    walkingRouteCalls++;
    lastRouteRestaurantId = restaurantId;
    lastRouteUserLat = userLat;
    lastRouteUserLon = userLon;

    if (customRouteHandler != null) {
      return customRouteHandler!(
        restaurantId: restaurantId,
        userLat: userLat,
        userLon: userLon,
        mode: mode,
      );
    }

    return RestaurantRouteData(
      restaurantId: restaurantId,
      restaurantName: 'Mock Restaurant $restaurantId',
      distanceMeters: 450.0,
      durationSeconds: 360.0,
      rawCoordinates: [
        [userLon, userLat],
        [105.9410, 21.0120],
        [105.9450, 21.0185],
      ],
      isFallback: false,
    );
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  testWidgets(
    'Happy path: MapScreen -> SearchScreen -> RestaurantDetailScreen -> Chỉ đường đóng sạch stack về MapScreen và vẽ tuyến đường',
    (tester) async {
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = _RouteFixMockApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // 1. Bấm thanh tìm kiếm trên MapScreen -> mở SearchScreen
      await tester.tap(find.byKey(const ValueKey('map_search_bar')));
      await tester.pumpAndSettle();
      expect(find.byType(SearchScreen), findsOneWidget);

      // 2. Nhập từ khóa và bấm vào quán kết quả -> mở RestaurantDetailScreen
      await tester.enterText(find.byType(TextField).last, 'Phở Bò');
      await tester.pump(const Duration(milliseconds: 250));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Phở Bò Gia Truyền Đặng Xá').first);
      await tester.pumpAndSettle();
      expect(find.byType(RestaurantDetailScreen), findsOneWidget);

      // 3. Bấm nút Chỉ đường -> phải đóng CẢ RestaurantDetailScreen lẫn SearchScreen để quay về MapScreen
      await tester.tap(find.text('Chỉ đường').first);
      await tester.pumpAndSettle();

      expect(find.byType(RestaurantDetailScreen), findsNothing);
      expect(find.byType(SearchScreen), findsNothing);
      expect(find.byType(MapScreen), findsOneWidget);
      expect(find.byType(PolylineLayer), findsOneWidget);
      expect(mockApi.walkingRouteCalls, 1);
      expect(mockApi.lastRouteRestaurantId, 101);
      expect(find.textContaining('450 m'), findsOneWidget);
    },
  );

  testWidgets(
    'Happy path: MainShell (HomeScreen -> SearchScreen -> RestaurantDetailScreen -> Chỉ đường) sang Tab Bản đồ không ném lỗi build/didUpdateWidget',
    (tester) async {
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = _RouteFixMockApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: MainShell(
            apiService: mockApi,
            initialIndex: 0,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Mở SearchScreen từ thanh tìm kiếm trên HomeScreen
      await tester.tap(find.text('Tìm quán ăn...').first);
      await tester.pumpAndSettle();
      expect(find.byType(SearchScreen), findsOneWidget);

      // Chọn quán có tọa độ khác tâm mặc định -> mở RestaurantDetailScreen
      await tester.enterText(find.byType(TextField).last, 'Phở Bò');
      await tester.pump(const Duration(milliseconds: 250));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Phở Bò Gia Truyền Đặng Xá').first);
      await tester.pumpAndSettle();
      expect(find.byType(RestaurantDetailScreen), findsOneWidget);

      // Bấm Chỉ đường -> chuyển Tab 2 và vẽ route không lỗi lifecycle
      await tester.tap(find.text('Chỉ đường').first);
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(find.byType(SearchScreen), findsNothing);
      expect(find.byType(RestaurantDetailScreen), findsNothing);
      expect(mockApi.walkingRouteCalls, greaterThanOrEqualTo(1));
      expect(mockApi.lastRouteRestaurantId, 101);
      expect(find.textContaining('450 m'), findsOneWidget);
    },
  );

  testWidgets(
    'Edge/S2 & S6: GPS thiết bị ở xa > 50 km -> fallback về Giảng đường Nguyễn Đăng, không gửi GPS xa lên API và không lỗi 400',
    (tester) async {
      LocationService.debugProvider = () async => {'lat': 37.4219983, 'lon': -122.084};
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = _RouteFixMockApiService();
      final target = mockApi.restaurants[0];

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialLat: target.latitude,
            initialLon: target.longitude,
            initialRestaurant: target,
            routeRequestId: 1,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(mockApi.walkingRouteCalls, 1);
      // Tọa độ gửi lên API phải nằm trong ngưỡng <= 50 km (tại điểm mặc định Gia Lâm)
      final sentDistKm = LocationGuard.distanceKm(
        mockApi.lastRouteUserLat!,
        mockApi.lastRouteUserLon!,
        target.latitude,
        target.longitude,
      );
      expect(sentDistKm, lessThanOrEqualTo(50.0));
      expect(mockApi.lastRouteUserLat, closeTo(LocationGuard.giaLamCenterLat, 0.001));
      expect(mockApi.lastRouteUserLon, closeTo(LocationGuard.giaLamCenterLon, 0.001));

      // Thẻ xuất phát hiển thị đúng điểm mặc định và có thông báo giải thích
      expect(find.text('Giảng đường Nguyễn Đăng'), findsOneWidget);
      expect(
        find.textContaining('Vị trí GPS cách quán hơn 50 km'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'Case SAI S1/S2: Quán ăn có tọa độ không hợp lệ (0,0) -> báo lỗi cụ thể, không gọi API route và không vẽ tuyến đường',
    (tester) async {
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = _RouteFixMockApiService();
      final badRestaurant = Restaurant(
        id: 998,
        name: 'Quán Tọa Độ Lỗi',
        latitude: 0.0,
        longitude: 0.0,
        isActive: true,
        isSponsor: true,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialLat: 21.0062,
            initialLon: 105.9324,
            initialRestaurant: badRestaurant,
            routeRequestId: 1,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(mockApi.walkingRouteCalls, 0);
      expect(find.text('Quán ăn chưa có tọa độ hợp lệ để chỉ đường.'), findsOneWidget);
      expect(find.textContaining('450 m'), findsNothing);
    },
  );

  testWidgets(
    'Case SAI S2/S6: Quán ăn cách mọi điểm xuất phát tại Gia Lâm > 50 km -> chặn gọi API và báo lỗi giới hạn 50 km',
    (tester) async {
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = _RouteFixMockApiService();
      final farRestaurant = Restaurant(
        id: 999,
        name: 'Quán Ở TP.HCM',
        latitude: 10.7769,
        longitude: 106.7009,
        isActive: true,
        isSponsor: true,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialLat: 21.0062,
            initialLon: 105.9324,
            initialRestaurant: farRestaurant,
            routeRequestId: 1,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(mockApi.walkingRouteCalls, 0);
      expect(
        find.text('Khoảng cách đến quán vượt quá giới hạn chỉ đường (tối đa 50 km).'),
        findsOneWidget,
      );
      expect(find.textContaining('450 m'), findsNothing);
    },
  );

  testWidgets(
    'Case SAI S8/S9/S11: Lỗi timeout hoặc mạng khi gọi API route -> hiển thị thông báo thân thiện, không lộ stack trace và không vẽ sheet route',
    (tester) async {
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = _RouteFixMockApiService();
      mockApi.customRouteHandler = ({
        required int restaurantId,
        required double userLat,
        required double userLon,
        required String mode,
      }) async {
        throw TimeoutException('Route timeout secret-internal-host:8001');
      };

      final target = mockApi.restaurants[0];
      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialLat: target.latitude,
            initialLon: target.longitude,
            initialRestaurant: target,
            routeRequestId: 1,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(mockApi.walkingRouteCalls, 1);
      expect(
        find.text('Yêu cầu tìm đường quá thời gian (10s), vui lòng thử lại'),
        findsOneWidget,
      );
      expect(find.textContaining('secret-internal-host'), findsNothing);
      expect(find.textContaining('450 m'), findsNothing);
    },
  );

  testWidgets(
    'Case S7 (Race condition): Đổi quán chỉ đường liên tiếp -> hủy kết quả request cũ đến chậm, chỉ giữ tuyến đường mới nhất',
    (tester) async {
      tester.view.physicalSize = const Size(900, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final firstCompleter = Completer<RestaurantRouteData>();
      final mockApi = _RouteFixMockApiService();
      mockApi.customRouteHandler = ({
        required int restaurantId,
        required double userLat,
        required double userLon,
        required String mode,
      }) {
        if (restaurantId == 101) {
          return firstCompleter.future;
        }
        return Future.value(
          RestaurantRouteData(
            restaurantId: 102,
            restaurantName: 'Bún Chả Trâu Quỳ',
            distanceMeters: 820.0,
            durationSeconds: 600.0,
            rawCoordinates: [
              [userLon, userLat],
              [105.9380, 21.0040],
            ],
            isFallback: false,
          ),
        );
      };

      int routeId = 1;
      Restaurant currentTarget = mockApi.restaurants[0];

      await tester.pumpWidget(
        MaterialApp(
          home: StatefulBuilder(
            builder: (context, setState) {
              return Scaffold(
                body: MapScreen(
                  api: mockApi,
                  initialLat: currentTarget.latitude,
                  initialLon: currentTarget.longitude,
                  initialRestaurant: currentTarget,
                  routeRequestId: routeId,
                  onRequireLogin: () {},
                ),
                floatingActionButton: FloatingActionButton(
                  onPressed: () {
                    setState(() {
                      currentTarget = mockApi.restaurants[1];
                      routeId = 2;
                    });
                  },
                  child: const Icon(Icons.swap_horiz),
                ),
              );
            },
          ),
        ),
      );
      await tester.pump();
      await tester.pump();

      // Request #1 đang pending -> gửi ngay request #2
      await tester.tap(find.byType(FloatingActionButton));
      await tester.pumpAndSettle();

      // Hoàn tất request #1 muộn với khoảng cách 123 m -> phải bị bỏ qua
      firstCompleter.complete(
        RestaurantRouteData(
          restaurantId: 101,
          restaurantName: 'Phở Bò Gia Truyền Đặng Xá',
          distanceMeters: 123.0,
          durationSeconds: 120.0,
          rawCoordinates: [
            [105.9387, 21.0046],
            [105.9450, 21.0185],
          ],
          isFallback: false,
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('820 m'), findsOneWidget);
      expect(find.textContaining('123 m'), findsNothing);
    },
  );
}
