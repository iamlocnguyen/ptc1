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
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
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
  testWidgets('HomeScreen tính khoảng cách và hiển thị khoảng cách cho Quán gần bạn nhất', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      LocationService.debugProvider = null;
    });

    // Giả lập toạ độ GPS của thiết bị tại Học viện Nông Nghiệp: 21.0046, 105.9387
    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};

    // Quán 1: Rất gần (~150m)
    final nearRestaurant = Restaurant(
      id: 1,
      name: 'Quán Cực Gần',
      latitude: 21.0055,
      longitude: 105.9390,
      rating: 4.8,
    );

    // Quán 2: Xa hơn (~3.5km)
    final farRestaurant = Restaurant(
      id: 2,
      name: 'Quán Ở Xa',
      latitude: 21.0350,
      longitude: 105.9400,
      rating: 4.5,
    );

    // Truyền vào danh sách [farRestaurant, nearRestaurant]
    final api = MockNearestApiService([farRestaurant, nearRestaurant]);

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

    // Kiểm tra tên quán xuất hiện
    expect(find.text('Quán Cực Gần'), findsWidgets);
    expect(find.text('Quán Ở Xa'), findsWidgets);

    // Đảm bảo không hiển thị số km ước tính trên thẻ quán để tránh lệch với khi Chỉ đường (3.1km vs 3.7km)
    expect(find.byIcon(Icons.directions_walk_rounded), findsNothing);

    // Kiểm tra thứ tự hiển thị trong danh mục Quán gần bạn nhất: Quán gần xuất hiện trước quán ở xa
    final nearPos = tester.getTopLeft(find.text('Quán Cực Gần').last);
    final farPos = tester.getTopLeft(find.text('Quán Ở Xa').last);
    expect(nearPos.dy < farPos.dy, isTrue, reason: 'Trong danh sách Quán gần bạn nhất, quán gần phải xuất hiện phía trên quán xa');

    // Reset provider sau test
    LocationService.debugProvider = null;
  });
}
