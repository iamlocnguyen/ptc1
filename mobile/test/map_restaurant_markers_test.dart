import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _MockGiaLamApiService extends ApiService {
  final List<Restaurant> dbRestaurants = [
    Restaurant(
      id: 1,
      name: 'Phở Gia Truyền HVNN',
      latitude: 21.0063,
      longitude: 105.9324,
      address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
      rating: 4.8,
      isSponsor: true,
    ),
    Restaurant(
      id: 2,
      name: 'Cơm Tấm Cửu Việt',
      latitude: 21.0075,
      longitude: 105.9345,
      address: 'Cửu Việt, Trâu Quỳ, Gia Lâm, Hà Nội',
      rating: 4.5,
      isSponsor: false,
    ),
  ];

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return dbRestaurants;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({
    String? hub,
    int limit = 100,
  }) async {
    return dbRestaurants;
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    // Chỉ có quán quanh Gia Lâm; nội thành Hà Nội (lon < 105.89) trả về rỗng
    if (lon < 105.89) {
      return [];
    }
    return dbRestaurants;
  }

  @override
  Future<String> reverseMap(double lat, double lon) async => 'Hà Nội';
}

RoleLoginResponse _fakeUser() => RoleLoginResponse(
      role: 'user',
      id: 99,
      email: 'tester@ptc1.vn',
      fullName: 'Tester',
      sessionId: 'sess-1',
      accessToken: 'tok-1',
    );

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  testWidgets(
    'Happy path: GPS ở nội thành Hà Nội (<18km) nhưng map mở ở HVNN vẫn hiển thị đủ quán trong DB khi đã đăng nhập',
    (WidgetTester tester) async {
      // Giả lập GPS tại Hoàn Kiếm (trong Hà Nội, cách HVNN ~8.4km < 18km)
      LocationService.debugProvider = () async => {
            'lat': 21.0285,
            'lon': 105.8542,
          };

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: _MockGiaLamApiService(),
            currentUser: _fakeUser(),
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 300));
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byKey(const ValueKey('marker_rating_1')), findsOneWidget);
      expect(find.byKey(const ValueKey('marker_rating_2')), findsOneWidget);
    },
  );

  testWidgets(
    'S4 (Guest): Chưa đăng nhập với GPS nội thành vẫn hiển thị quán sponsor quanh HVNN và ẩn quán thường',
    (WidgetTester tester) async {
      LocationService.debugProvider = () async => {
            'lat': 21.0285,
            'lon': 105.8542,
          };

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: _MockGiaLamApiService(),
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 300));
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byKey(const ValueKey('marker_rating_1')), findsOneWidget);
      expect(find.byKey(const ValueKey('marker_rating_2')), findsNothing);
    },
  );

  testWidgets(
    'S2 (Ngoài vùng >18km): GPS ở rất xa vẫn fallback hiển thị quán quanh HVNN',
    (WidgetTester tester) async {
      LocationService.debugProvider = () async => {
            'lat': 37.4219,
            'lon': -122.0840,
          };

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: _MockGiaLamApiService(),
            currentUser: _fakeUser(),
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 300));
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byKey(const ValueKey('marker_rating_1')), findsOneWidget);
      expect(find.byKey(const ValueKey('marker_rating_2')), findsOneWidget);
    },
  );
}
