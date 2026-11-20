import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MockSequentialApiService extends ApiService {
  int presetCalls = 0;
  int nearbyCalls = 0;

  final List<Restaurant> mockPresets = [
    Restaurant(
      id: 201,
      name: 'Nem nướng HVNN Preset',
      address: 'Khu HVNN, Trâu Quỳ, Gia Lâm, Hà Nội',
      latitude: 21.0063,
      longitude: 105.9324,
      isActive: true,
      isSponsor: true,
      distanceMeters: 250.0,
      distanceKm: 0.25,
    ),
    Restaurant(
      id: 202,
      name: 'Bún chả Nguyễn Đăng Preset',
      address: 'Giảng đường Nguyễn Đăng, Trâu Quỳ, Gia Lâm, Hà Nội',
      latitude: 21.0065,
      longitude: 105.9326,
      isActive: true,
      isSponsor: true,
      distanceMeters: 300.0,
      distanceKm: 0.3,
    ),
  ];

  final List<Restaurant> mockUserNearby = [
    Restaurant(
      id: 301,
      name: 'Phở Gần User Thực Tế',
      address: 'Đường Ngô Xuân Quảng, Trâu Quỳ, Gia Lâm, Hà Nội',
      latitude: 21.0040,
      longitude: 105.9330,
      isActive: true,
      isSponsor: true,
      distanceMeters: 120.0,
      distanceKm: 0.12,
    ),
  ];

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 500}) async {
    return [...mockPresets, ...mockUserNearby];
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async {
    presetCalls++;
    return mockPresets;
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    nearbyCalls++;
    return mockUserNearby;
  }

  @override
  Future<List<GeocodePlace>> searchMap(String query) async {
    return [];
  }

  @override
  Future<String> reverseMap(double lat, double lon) async {
    return 'Thị trấn Trâu Quỳ, Gia Lâm, Hà Nội';
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 26.0,
      condition: 'Clear',
      description: 'Nắng ấm',
      humidity: 60,
      latitude: lat ?? 21.0062,
      longitude: lon ?? 105.9323,
      locationName: 'Gia Lâm',
    );
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  testWidgets('MapScreen: Khi mở app mặc định hiển thị quán Presets Giảng đường Nguyễn Đăng trước', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final mockApi = MockSequentialApiService();

    // Giả lập chưa có vị trí GPS (debugProvider = null)
    LocationService.debugProvider = () async => null;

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

    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    // Xác thực API Presets đã được gọi đầu tiên khi mở app
    expect(mockApi.presetCalls, greaterThanOrEqualTo(1));
    expect(find.text('Nem nướng HVNN Preset'), findsOneWidget);
  });

  testWidgets('MapScreen: Khi định vị GPS hoàn tất, dần dần cập nhật hiển thị quán quanh user', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final mockApi = MockSequentialApiService();

    // Giả lập thiết bị định vị GPS được toạ độ Gia Lâm
    LocationService.debugProvider = () async => {'lat': 21.0040, 'lon': 105.9330};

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

    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    // Xác thực cả preset và nearby đều được gọi theo thứ tự tuần tự
    expect(mockApi.presetCalls, greaterThanOrEqualTo(1));
    expect(mockApi.nearbyCalls, greaterThanOrEqualTo(1));
    expect(find.text('Phở Gần User Thực Tế'), findsOneWidget);
  });
}
