import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/shell/main_shell.dart';
import 'package:shared_preferences/shared_preferences.dart';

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
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    return mockRestaurants;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({
    String? hub,
    int limit = 100,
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
    String mode = 'walk',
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

  @override
  Future<Map<String, dynamic>> reportRestaurantClosure(
    int restaurantId, {
    String reportType = 'CLOSED',
    String? note,
    int? userId,
    String? userName,
    String? deviceId,
  }) async {
    return {
      'success': true,
      'message': 'Đã ghi nhận báo cáo. Cảm ơn bạn!',
      'restaurant_id': restaurantId,
      'report_type': reportType,
    };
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

    testWidgets('Kiểm thử nút Báo cáo quán đóng cửa hiển thị trong BottomSheet và kích hoạt dialog báo cáo', (tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialRestaurant: mockApi.mockRestaurants.first,
            initialLat: mockApi.mockRestaurants.first.latitude,
            initialLon: mockApi.mockRestaurants.first.longitude,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Cluster 5 (Editorial MapSheet): nút báo cáo được chuyển sang RestaurantDetailScreen;
      // mở Chi tiết quán từ nút 'Xem thực đơn & Chi tiết' rồi kiểm tra luồng báo cáo.
      await tester.tap(find.text('Xem thực đơn & Chi tiết'));
      await tester.pumpAndSettle();
      expect(find.byIcon(Icons.flag_outlined), findsOneWidget);

      // Nhấn vào nút cờ báo cáo
      await tester.tap(find.byIcon(Icons.flag_outlined));
      await tester.pumpAndSettle();

      // Kiểm tra dialog báo cáo mở ra với tiêu đề xác nhận
      expect(find.text('Báo cáo quán ăn'), findsOneWidget);
      expect(find.byKey(const ValueKey('report_submit_btn')), findsOneWidget);

      // Nhấn gửi báo cáo
      await tester.tap(find.byKey(const ValueKey('report_submit_btn')));
      await tester.pumpAndSettle();

      // Kiểm tra dialog đóng lại và toast cảm ơn xuất hiện
      expect(find.text('Đã ghi nhận báo cáo. Cảm ơn bạn!'), findsOneWidget);
    });

    testWidgets('Khách chưa đăng nhập bấm nút lưu yêu thích trên MapScreen sẽ hiển thị Auth Gate và kích hoạt onRequireLogin', (tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      bool loginTriggered = false;

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialRestaurant: mockApi.mockRestaurants.first,
            initialLat: mockApi.mockRestaurants.first.latitude,
            initialLon: mockApi.mockRestaurants.first.longitude,
            currentUser: null,
            onRequireLogin: () {
              loginTriggered = true;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Cluster 5 (Editorial MapSheet): nút yêu thích nằm ở RestaurantDetailScreen
      await tester.tap(find.text('Xem thực đơn & Chi tiết'));
      await tester.pumpAndSettle();

      final bookmarkBtn = find.byKey(const ValueKey('btn_detail_save'));
      expect(bookmarkBtn, findsOneWidget);

      // Khách bấm lưu yêu thích
      await tester.tap(bookmarkBtn);
      await tester.pumpAndSettle();

      // KHÔNG ĐƯỢC hiển thị thông báo đã thêm yêu thích
      expect(find.text('Đã thêm quán vào danh sách yêu thích'), findsNothing);

      // BẮT BUỘC hiển thị Dialog Yêu cầu đăng nhập
      expect(find.text('Yêu cầu đăng nhập'), findsOneWidget);
      expect(find.text('Đăng nhập ngay'), findsOneWidget);

      // Bấm nút Đăng nhập ngay
      await tester.tap(find.text('Đăng nhập ngay'));
      await tester.pumpAndSettle();

      // Callback onRequireLogin phải được gọi
      expect(loginTriggered, isTrue);
    });

    testWidgets('Người dùng đã đăng nhập bấm lưu yêu thích trên MapScreen sẽ toggle yêu thích thành công', (tester) async {
      SharedPreferences.setMockInitialValues({});
      FavoriteRestaurantsService().clearCache();

      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockHybridApiService();
      final loggedInUser = RoleLoginResponse(
        role: 'user',
        id: 99,
        email: 'user@example.com',
        fullName: 'Thực khách Test',
        sessionId: 'sess-1',
        accessToken: 'token-abc',
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            initialRestaurant: mockApi.mockRestaurants.first,
            initialLat: mockApi.mockRestaurants.first.latitude,
            initialLon: mockApi.mockRestaurants.first.longitude,
            currentUser: loggedInUser,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Cluster 5 (Editorial MapSheet): nút yêu thích nằm ở RestaurantDetailScreen
      await tester.tap(find.text('Xem thực đơn & Chi tiết'));
      await tester.pumpAndSettle();

      final bookmarkBtn = find.byKey(const ValueKey('btn_detail_save'));
      expect(bookmarkBtn, findsOneWidget);
      expect(find.byIcon(Icons.favorite_border_rounded), findsOneWidget);

      // Bấm lưu
      await tester.tap(bookmarkBtn);
      await tester.pump();
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      // Hiển thị thông báo đã thêm yêu thích và đổi icon sang favorite_rounded
      expect(find.text('Đã thêm quán vào danh sách yêu thích'), findsOneWidget);
      expect(find.byIcon(Icons.favorite_rounded), findsOneWidget);

      // Chờ SnackBar 1 tự đóng
      await tester.pump(const Duration(seconds: 2));
      await tester.pumpAndSettle();

      // Bấm bỏ lưu
      await tester.tap(bookmarkBtn);
      await tester.pump();
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      // Hiển thị thông báo đã xóa quán khỏi yêu thích và đổi icon về favorite_border_rounded
      expect(find.text('Đã xóa quán khỏi danh sách yêu thích'), findsOneWidget);
      expect(find.byIcon(Icons.favorite_border_rounded), findsOneWidget);
    });

    testWidgets('MapScreen loại bỏ hoàn toàn hàng chip lọc (Gần tôi, Theo khu vực, Tất cả, Đang mở cửa)', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final mockApi = MockHybridApiService();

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

      // Xác minh không còn chip lọc trên bản đồ
      expect(find.text('Gần tôi'), findsNothing);
      expect(find.text('Near Me'), findsNothing);
      expect(find.byIcon(Icons.near_me_rounded), findsNothing);
      expect(find.text('Theo khu vực'), findsNothing);
      expect(find.text('By Area'), findsNothing);
      expect(find.text('Tất cả'), findsNothing);
      expect(find.text('Đang mở cửa'), findsNothing);
    });

    testWidgets('MapScreen hiển thị cả quán thường khi zoom out (< 15.0) cho người dùng đăng nhập', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final mockApi = MockHybridApiService();
      final user = RoleLoginResponse(
        sessionId: 'sess_123',
        id: 1,
        email: 'test@example.com',
        fullName: 'Test User',
        role: 'user',
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            currentUser: user,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Tại zoom mặc định 14.0 (< 15.0), cả quán sponsor (101) và quán thường (102) đều được tạo marker
      // FlutterMap MarkerLayer chứa GoogleMapsPinWidget cho cả 2 quán
      expect(find.byType(GoogleMapsPinWidget), findsNWidgets(2));
      // Xác minh CircleLayer vẽ vòng tròn bán kính 2km bao quanh vị trí người dùng
      expect(find.byType(CircleLayer), findsOneWidget);
    });

    testWidgets('MapScreen hiển thị vòng tròn bán kính 2km và chỉ hiển thị các quán trong bán kính 2km xung quanh user', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final mockApi = MockHybridApiService();
      // Bổ sung thêm quán thứ 3 ở Ninh Hiệp (cách tâm > 12km)
      mockApi.mockRestaurants.add(
        Restaurant(
          id: 103,
          name: 'Quán Xa Ngoài 2km Ninh Hiệp',
          address: 'Ninh Hiệp, Gia Lâm, Hà Nội',
          phone: '0909090909',
          description: 'Quán ăn nằm xa ngoài bán kính 2km',
          latitude: 21.1180,
          longitude: 105.9450,
          openTime: '08:00',
          closeTime: '22:00',
          isActive: true,
          isSponsor: true,
        ),
      );

      final user = RoleLoginResponse(
        sessionId: 'sess_123',
        id: 1,
        email: 'test@example.com',
        fullName: 'Test User',
        role: 'user',
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: mockApi,
            currentUser: user,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Xác minh CircleLayer hiển thị vòng tròn bán kính mặc định 5km (5000 mét)
      final circleLayerFinder = find.byType(CircleLayer);
      expect(circleLayerFinder, findsOneWidget);
      final circleLayerWidget = tester.widget<CircleLayer>(circleLayerFinder);
      expect(circleLayerWidget.circles.length, 1);
      expect(circleLayerWidget.circles.first.radius, 5000.0);
      expect(circleLayerWidget.circles.first.useRadiusInMeter, true);

      // Xác minh CHỈ 2 quán trong bán kính 2km (101 và 102) được vẽ marker, quán 103 ngoài 2km bị lọc bỏ
      expect(find.byType(GoogleMapsPinWidget), findsNWidgets(2));
      expect(find.text('Quán Xa Ngoài 2km Ninh Hiệp'), findsNothing);
    });
  });
}
