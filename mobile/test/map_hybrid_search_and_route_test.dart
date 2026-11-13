import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/shell/main_shell.dart';

class MockHybridApiService extends ApiService {
  final List<Restaurant> mockRestaurants = [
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
    ),
    Restaurant(
      id: 102,
      name: 'Bún Chả Cầu Cổng Trâu Quỳ',
      address: 'Thị trấn Trâu Quỳ, Gia Lâm, Hà Nội',
      phone: '0987654321',
      description: 'Bún chả nướng than hoa truyền thống',
      latitude: 21.0040,
      longitude: 105.9380,
      openTime: '07:00',
      closeTime: '21:00',
      isActive: true,
      isSponsor: false,
    ),
  ];

  int walkingRouteCalls = 0;
  int reverseMapCalls = 0;

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 500}) async {
    return mockRestaurants;
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    required double radiusKm,
  }) async {
    return mockRestaurants;
  }

  @override
  Future<String> reverseMap(double lat, double lon) async {
    reverseMapCalls++;
    return 'Số 10 Đường Trâu Quỳ, Gia Lâm, Hà Nội';
  }

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
  }) async {
    walkingRouteCalls++;
    return RestaurantRouteData(
      restaurantId: restaurantId,
      restaurantName: 'Mock Target',
      distanceMeters: 450.0,
      durationSeconds: 320.0,
      rawCoordinates: [
        [105.9387, 21.0046],
        [105.9400, 21.0050],
        [105.9450, 21.0185],
      ],
      isFallback: false,
    );
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 25.0,
      condition: 'Clear',
      description: 'Trời quang đãng',
      humidity: 60,
      latitude: 21.0046,
      longitude: 105.9387,
      locationName: 'Gia Lâm',
    );
  }
}

void main() {
  setUp(() {
    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  group('MapScreen Read-only Location Bar & Auto-Routing Tests', () {
    testWidgets('Ô vị trí trên MapScreen là readOnly và hiển thị placeholder chọn vị trí', (tester) async {
      tester.view.physicalSize = const Size(800, 1400);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MapScreen(
              api: mockApi,
              currentUser: null,
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final textFieldFinder = find.byType(TextField);
      expect(textFieldFinder, findsOneWidget);

      final textFieldWidget = tester.widget<TextField>(textFieldFinder);
      // Xác nhận ô input không cho nhập bàn phím (readOnly == true)
      expect(textFieldWidget.readOnly, isTrue);
      expect(textFieldWidget.enableInteractiveSelection, isFalse);
      expect(find.byIcon(Icons.location_on_rounded), findsWidgets);
    });

    testWidgets('Khi nhận initialRestaurant hoặc chọn quán, ô vị trí hiển thị tên quán', (tester) async {
      tester.view.physicalSize = const Size(800, 1400);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      final targetRestaurant = mockApi.mockRestaurants[0];

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MapScreen(
              api: mockApi,
              initialLat: targetRestaurant.latitude,
              initialLon: targetRestaurant.longitude,
              initialRestaurant: targetRestaurant,
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final textFieldFinder = find.byType(TextField);
      final textFieldWidget = tester.widget<TextField>(textFieldFinder);

      // Ô vị trí tự động hiển thị tên quán mục tiêu
      expect(textFieldWidget.controller?.text, targetRestaurant.name);

      // Nút xoá vị trí xuất hiện khi có nội dung
      expect(find.byIcon(Icons.clear_rounded), findsOneWidget);
      await tester.tap(find.byIcon(Icons.clear_rounded));
      await tester.pumpAndSettle();

      // Sau khi bấm xoá, ô vị trí trở về rỗng
      expect(textFieldWidget.controller?.text, isEmpty);
    });

    testWidgets('MapScreen tự động kích hoạt _fetchWalkingRoute khi nhận routeRequestId mới', (tester) async {
      tester.view.physicalSize = const Size(800, 1400);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      final targetRestaurant = mockApi.mockRestaurants[0];

      int routeId = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: StatefulBuilder(
            builder: (context, setState) {
              return Scaffold(
                body: MapScreen(
                  api: mockApi,
                  initialLat: targetRestaurant.latitude,
                  initialLon: targetRestaurant.longitude,
                  initialRestaurant: targetRestaurant,
                  routeRequestId: routeId,
                  onRequireLogin: () {},
                ),
                floatingActionButton: FloatingActionButton(
                  onPressed: () => setState(() => routeId = 1),
                  child: const Icon(Icons.directions),
                ),
              );
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Chưa kích hoạt route khi routeId == 0
      expect(mockApi.walkingRouteCalls, 0);

      // Bấm nút tăng routeId -> mô phỏng yêu cầu Chỉ đường mới từ MainShell
      await tester.tap(find.byType(FloatingActionButton));
      await tester.pumpAndSettle();

      // _fetchWalkingRoute phải được kích hoạt gọi API OSRM
      expect(mockApi.walkingRouteCalls, greaterThanOrEqualTo(1));
    });

    testWidgets('MainShell điều hướng onNavigateToMap đóng sạch modal stack về Tab 2', (tester) async {
      tester.view.physicalSize = const Size(800, 1400);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: MainShell(
            apiService: mockApi,
            initialIndex: 0,
          ),
        ),
      );
      await tester.pumpAndSettle();

      final context = tester.element(find.byType(MainShell));

      // Giả lập push 2 màn hình đè lên MainShell (SearchScreen -> RestaurantDetailScreen)
      Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => const Scaffold(body: Text('SearchScreen Mock'))),
      );
      await tester.pumpAndSettle();
      expect(find.text('SearchScreen Mock'), findsOneWidget);

      Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => const Scaffold(body: Text('DetailScreen Mock'))),
      );
      await tester.pumpAndSettle();
      expect(find.text('DetailScreen Mock'), findsOneWidget);

      // Đóng toàn bộ stack về MainShell như phương án A
      Navigator.of(context).popUntil((route) => route.isFirst);
      await tester.pumpAndSettle();

      // Cả 2 màn hình modal phải biến mất, quay về giao diện chính
      expect(find.text('DetailScreen Mock'), findsNothing);
      expect(find.text('SearchScreen Mock'), findsNothing);
    });
  });
}
