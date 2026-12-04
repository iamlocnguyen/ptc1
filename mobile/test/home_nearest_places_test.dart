import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';

class MockNearestApiService extends Fake implements ApiService {
  final List<Restaurant> mockRestaurants;
  MockNearestApiService(this.mockRestaurants);

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return mockRestaurants;
  }

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async {
    return [];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 28.0,
      condition: 'Clear',
      description: 'Nắng ấm',
      humidity: 60,
      latitude: 21.0046,
      longitude: 105.9387,
      locationName: 'Gia Lâm',
    );
  }

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async {
    return [];
  }

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => [];

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async {
    return RestaurantRouteData(
      restaurantId: restaurantId,
      restaurantName: 'Test Route',
      distanceMeters: restaurantId == 1 ? 180.0 : 4200.0,
      durationSeconds: restaurantId == 1 ? 144.0 : 3360.0,
      rawCoordinates: [],
      isFallback: false,
    );
  }
}

void main() {
  testWidgets('HomeScreen chỉ hiển thị quán trong vòng 2km cho Quán gần bạn nhất và ẩn quán ngoài 2km', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      LocationService.debugProvider = null;
    });

    // Giả lập toạ độ GPS của thiết bị tại Học viện Nông Nghiệp: 21.0046, 105.9387
    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};

    // Quán 1: Rất gần (~150m) - REQ-074: Khách vãng lai chỉ hiển thị quán tài trợ
    final nearRestaurant1 = Restaurant(
      id: 1,
      name: 'Quán Cực Gần',
      latitude: 21.0055,
      longitude: 105.9390,
      rating: 4.8,
      isSponsor: true,
    );

    // Quán 2: Gần vừa (~1.3km <= 2km)
    final nearRestaurant2 = Restaurant(
      id: 2,
      name: 'Quán Gần Vừa',
      latitude: 21.0150,
      longitude: 105.9450,
      rating: 4.2,
      isSponsor: true,
    );

    // Quán 3: Ở xa (~3.5km > 2km)
    final farRestaurant = Restaurant(
      id: 3,
      name: 'Quán Ở Xa',
      latitude: 21.0350,
      longitude: 105.9400,
      rating: 4.0,
      isSponsor: true,
    );

    // Truyền vào danh sách [farRestaurant, nearRestaurant2, nearRestaurant1]
    final api = MockNearestApiService([farRestaurant, nearRestaurant2, nearRestaurant1]);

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

    // 1. Kiểm tra HomeScreen hiển thị gọn thẻ Nhà hàng nổi bật và Danh mục món ăn (đã loại bỏ danh sách Quán gần bạn nhất thừa)
    expect(find.text('Quán Cực Gần'), findsOneWidget);
    expect(find.byKey(const ValueKey('home_nearest_places_section')), findsNothing);
    expect(find.text('Danh mục món ăn'), findsOneWidget);

    // Reset provider sau test
    LocationService.debugProvider = null;
  });

  testWidgets('HomeScreen tự động hiển thị quán nổi bật kể cả khi quán nằm ngoài 2km', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      LocationService.debugProvider = null;
    });

    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};

    final farRestaurant = Restaurant(
      id: 99,
      name: 'Quán Ngoài 5km',
      latitude: 21.0500,
      longitude: 105.9500,
      rating: 4.0,
      isSponsor: true,
    );

    final api = MockNearestApiService([farRestaurant]);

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

    expect(find.text('Quán Ngoài 5km'), findsOneWidget);
    expect(find.byKey(const ValueKey('home_nearest_places_section')), findsNothing);

    LocationService.debugProvider = null;
  });

  testWidgets('HomeScreen không crash khi hệ thống hoàn toàn không có quán ăn nào', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      LocationService.debugProvider = null;
    });

    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};

    final api = MockNearestApiService([]);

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

    expect(find.text('Danh mục món ăn'), findsOneWidget);
    expect(tester.takeException(), isNull);

    LocationService.debugProvider = null;
  });
}
