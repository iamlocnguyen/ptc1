import 'dart:ui' show Tristate;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _TravelModeTestApi extends ApiService {
  final List<Restaurant> restaurants;
  int routeCallCount = 0;

  _TravelModeTestApi({required this.restaurants});

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async {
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
  Future<String> reverseMap(double lat, double lon) async => 'Gia Lâm, Hà Nội';

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async {
    routeCallCount++;
    return super.getRestaurantWalkingRoute(
      restaurantId: restaurantId,
      userLat: userLat,
      userLon: userLon,
      mode: mode,
    );
  }
}

Restaurant _makeRestaurant({
  required int id,
  required String name,
  required double lat,
  required double lon,
  bool isSponsor = true,
}) {
  return Restaurant(
    id: id,
    name: name,
    address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
    latitude: lat,
    longitude: lon,
    rating: 4.6,
    reviewsCount: 42,
    isSponsor: isSponsor,
  );
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => const {
          'lat': 21.006256,
          'lon': 105.932365,
        };
    FavoriteRestaurantsService().clearCache();
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  testWidgets('Happy path (VI): ấn vào quán trên bản đồ hiện số km, chọn phương tiện (Đi bộ/Xe máy/Ô tô) và đóng sheet', (tester) async {
    final target = _makeRestaurant(
      id: 1,
      name: 'Phở Gia Lâm',
      lat: 21.0063,
      lon: 105.9324,
    );
    final api = _TravelModeTestApi(restaurants: [target]);

    await tester.pumpWidget(
      MaterialApp(
        home: MapScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    await tester.tap(find.byKey(const ValueKey('marker_rating_1')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsOneWidget);
    expect(find.text('Phở Gia Lâm'), findsWidgets);

    final distTextWidget = tester.widget<Text>(find.byKey(const ValueKey('restaurant_distance_km_text')));
    expect(distTextWidget.data, matches(RegExp(r'^Khoảng cách: (\d+ m|\d+\.\d km)$')));

    expect(find.text('Di chuyển bằng:'), findsOneWidget);
    expect(find.text('Đi bộ'), findsOneWidget);
    expect(find.text('Xe máy'), findsOneWidget);
    expect(find.text('Ô tô'), findsOneWidget);

    // Hiển thị các nút hành động trên Bottom Sheet
    expect(find.text('Chỉ đường'), findsOneWidget);
    expect(find.text('Xem thực đơn & Chi tiết'), findsOneWidget);
    expect(find.byKey(const ValueKey('restaurant_bookmark_btn')), findsNothing);

    // Mặc định chọn Đi bộ
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_walk'))).flagsCollection.isSelected, Tristate.isTrue);
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_motorbike'))).flagsCollection.isSelected, Tristate.isFalse);
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_car'))).flagsCollection.isSelected, Tristate.isFalse);

    // Chọn Xe máy
    await tester.tap(find.byKey(const ValueKey('travel_mode_motorbike')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_walk'))).flagsCollection.isSelected, Tristate.isFalse);
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_motorbike'))).flagsCollection.isSelected, Tristate.isTrue);
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_car'))).flagsCollection.isSelected, Tristate.isFalse);

    // Chọn Ô tô
    await tester.tap(find.byKey(const ValueKey('travel_mode_car')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));
    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_car'))).flagsCollection.isSelected, Tristate.isTrue);
    expect(api.routeCallCount, 0);

    // Đóng sheet
    await tester.tap(find.byKey(const ValueKey('restaurant_sheet_close_btn')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsNothing);
  });

  testWidgets('Ngôn ngữ Tiếng Việt: hiển thị Khoảng cách km và Đi bộ/Xe máy/Ô tô (REQ-070)', (tester) async {
    final target = _makeRestaurant(
      id: 2,
      name: 'Bun Cha Ha Noi',
      lat: 21.0063,
      lon: 105.9324,
    );
    final api = _TravelModeTestApi(restaurants: [target]);

    await tester.pumpWidget(
      MaterialApp(
        home: MapScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    await tester.tap(find.byKey(const ValueKey('marker_rating_2')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    final distTextWidget = tester.widget<Text>(find.byKey(const ValueKey('restaurant_distance_km_text')));
    expect(distTextWidget.data, matches(RegExp(r'^Khoảng cách: (\d+ m|\d+\.\d km)$')));
    expect(find.text('Di chuyển bằng:'), findsOneWidget);
    expect(find.text('Đi bộ'), findsOneWidget);
    expect(find.text('Xe máy'), findsOneWidget);
    expect(find.text('Ô tô'), findsOneWidget);
  });

  testWidgets('S1/S2 biên: tọa độ trùng vị trí người dùng hiển thị 0.0 km và tap lặp không lỗi/không gọi API route', (tester) async {
    final target = _makeRestaurant(
      id: 3,
      name: 'Quán Ngay Đây',
      lat: 21.006256,
      lon: 105.932365,
    );
    final api = _TravelModeTestApi(restaurants: [target]);

    await tester.pumpWidget(
      MaterialApp(
        home: MapScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    await tester.tap(find.byKey(const ValueKey('marker_rating_3')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    final distTextWidget = tester.widget<Text>(find.byKey(const ValueKey('restaurant_distance_km_text')));
    expect(distTextWidget.data, 'Khoảng cách: 0 m');

    // S3: bấm lặp lại nhiều lần vào cùng chip và đổi qua lại
    await tester.tap(find.byKey(const ValueKey('travel_mode_walk')));
    await tester.tap(find.byKey(const ValueKey('travel_mode_motorbike')));
    await tester.tap(find.byKey(const ValueKey('travel_mode_motorbike')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));

    expect(tester.getSemantics(find.byKey(const ValueKey('travel_mode_motorbike'))).flagsCollection.isSelected, Tristate.isTrue);
    expect(api.routeCallCount, 0);
  });

  testWidgets('S7 phân quyền: Guest không tự mở sheet cho quán không tài trợ', (tester) async {
    final nonSponsor = _makeRestaurant(
      id: 4,
      name: 'Quán Thường',
      lat: 21.010256,
      lon: 105.932365,
      isSponsor: false,
    );
    final api = _TravelModeTestApi(restaurants: [nonSponsor]);

    await tester.pumpWidget(
      MaterialApp(
        home: MapScreen(
          api: api,
          onRequireLogin: () {},
          currentUser: null,
          initialRestaurant: nonSponsor,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsNothing);
  });
}
