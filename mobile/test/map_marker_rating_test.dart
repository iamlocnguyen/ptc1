import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _MapMarkerTestApi extends ApiService {
  final List<Restaurant> restaurants;

  _MapMarkerTestApi({required this.restaurants});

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
}

Restaurant _makeRestaurant({
  required int id,
  required String name,
  required double lat,
  required double lon,
  double? rating,
  bool isSponsor = false,
}) {
  return Restaurant(
    id: id,
    name: name,
    address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
    latitude: lat,
    longitude: lon,
    rating: rating,
    reviewsCount: rating != null && rating > 0 ? 25 : 0,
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
  });

  group('MarkerRating.format (Unit tests — Happy path + S1/S2)', () {
    test('định dạng đúng các giá trị rating hợp lệ (0, 5.0]', () {
      expect(MarkerRating.format(0.1), '0.1');
      expect(MarkerRating.format(3.5), '3.5');
      expect(MarkerRating.format(4.44), '4.4');
      expect(MarkerRating.format(4.5), '4.5');
      expect(MarkerRating.format(4.96), '5.0');
      expect(MarkerRating.format(5.0), '5.0');
    });

    test('S1 & S2: trả về null khi null, <= 0, làm tròn về 0.0, > 5.0, NaN hoặc Infinity', () {
      expect(MarkerRating.format(null), isNull);
      expect(MarkerRating.format(0.0), isNull);
      expect(MarkerRating.format(-0.0), isNull);
      expect(MarkerRating.format(-1.0), isNull);
      expect(MarkerRating.format(0.04), isNull);
      expect(MarkerRating.format(5.01), isNull);
      expect(MarkerRating.format(7.3), isNull);
      expect(MarkerRating.format(double.nan), isNull);
      expect(MarkerRating.format(double.infinity), isNull);
      expect(MarkerRating.format(double.negativeInfinity), isNull);
    });
  });

  group('MarkerGeometry.compute (Unit tests — Bất biến hình học & S6)', () {
    test('bảo toàn bất biến tipY == pinH trên toàn bộ 16 tổ hợp trạng thái', () {
      for (final isSelected in [false, true]) {
        for (final isSponsor in [false, true]) {
          for (final showLabel in [false, true]) {
            for (final hasRating in [false, true]) {
              final g = MarkerGeometry.compute(
                isSelected: isSelected,
                isSponsor: isSponsor,
                showLabel: showLabel,
                hasRating: hasRating,
              );
              final tipY = (g.totalH / 2.0) * (1.0 - g.alignY);
              expect(tipY, closeTo(g.pinH, 1e-9));
              expect(g.alignY, greaterThanOrEqualTo(-1.0));
              expect(g.alignY, lessThan(1.0));
              expect(g.totalW, greaterThanOrEqualTo(g.pinW));
              expect(g.totalH, greaterThanOrEqualTo(g.pinH));
            }
          }
        }
      }
    });

    test('tính đúng kích thước cho quán thường & sponsor khi showLabel=false', () {
      final regWithStar = MarkerGeometry.compute(
        isSelected: false,
        isSponsor: false,
        showLabel: false,
        hasRating: true,
      );
      expect(regWithStar.showStarBadge, isTrue);
      expect(regWithStar.totalW, MarkerGeometry.kStarBadgeW);
      expect(regWithStar.totalH, 33.0 + 18.0);

      final regNoStar = MarkerGeometry.compute(
        isSelected: false,
        isSponsor: false,
        showLabel: false,
        hasRating: false,
      );
      expect(regNoStar.showStarBadge, isFalse);
      expect(regNoStar.totalW, 26.0);
      expect(regNoStar.totalH, 33.0);
      expect(regNoStar.alignY, closeTo(-1.0, 1e-9));

      final sponsorWithStar = MarkerGeometry.compute(
        isSelected: false,
        isSponsor: true,
        showLabel: false,
        hasRating: true,
      );
      expect(sponsorWithStar.showStarBadge, isTrue);
      expect(sponsorWithStar.totalH, 35.0 + 18.0);
    });

    test('S6: khi showLabel=true thì showStarBadge=false và không cộng thừa chiều cao', () {
      final g = MarkerGeometry.compute(
        isSelected: true,
        isSponsor: true,
        showLabel: true,
        hasRating: true,
      );
      expect(g.showStarBadge, isFalse);
      expect(g.totalH, g.pinH + MarkerGeometry.kLabelExtraH);
    });
  });

  group('MapScreen Widget tests (Bản đồ chỉ Nhà hàng + Badge số sao)', () {
    final loggedInUser = RoleLoginResponse(
      role: 'user',
      id: 7,
      email: 'diner@example.com',
      fullName: 'Thực Khách Test',
      sessionId: 'test-session-7',
    );

    testWidgets('bỏ thanh 3 tab và luôn hiển thị badge số sao trên quán thường ở zoom mặc định', (tester) async {
      tester.view.physicalSize = const Size(412, 915);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final rValid = _makeRestaurant(
        id: 101,
        name: 'Phở Bò Gia Lâm',
        lat: 21.0065,
        lon: 105.9325,
        rating: 4.6,
        isSponsor: false,
      );
      final rNull = _makeRestaurant(
        id: 102,
        name: 'Quán Mới Chưa Đánh Giá',
        lat: 21.0072,
        lon: 105.9332,
        rating: null,
        isSponsor: false,
      );
      final rInvalid = _makeRestaurant(
        id: 103,
        name: 'Quán Lỗi Rating',
        lat: 21.0058,
        lon: 105.9318,
        rating: 6.5,
        isSponsor: false,
      );

      final api = _MapMarkerTestApi(restaurants: [rValid, rNull, rInvalid]);

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            currentUser: loggedInUser,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      // Không còn thanh 3 tab Món ăn / Đánh giá
      expect(find.byKey(const ValueKey('map_top_segmented_bar')), findsNothing);
      expect(find.byKey(const ValueKey('map_search_bar')), findsOneWidget);
      expect(find.text('Món ăn'), findsNothing);
      expect(find.text('Đánh giá'), findsNothing);

      // Quán có rating hợp lệ hiển thị đúng 1 badge sao ngay ở zoom mặc định
      expect(find.byKey(const ValueKey('marker_rating_101')), findsOneWidget);
      expect(find.text('★ 4.6'), findsOneWidget);

      // S1/S2: Quán rating null hoặc > 5.0 không hiển thị badge sao
      expect(find.byKey(const ValueKey('marker_rating_102')), findsNothing);
      expect(find.byKey(const ValueKey('marker_rating_103')), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('chạm badge sao mở preview & quán đang chọn không lặp 2 lần badge sao', (tester) async {
      tester.view.physicalSize = const Size(412, 915);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final r = _makeRestaurant(
        id: 201,
        name: 'Bún Chả Hồ Gươm',
        lat: 21.0063,
        lon: 105.9324,
        rating: 4.8,
        isSponsor: true,
      );

      final api = _MapMarkerTestApi(restaurants: [r]);

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            currentUser: loggedInUser,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      await tester.tap(find.byKey(const ValueKey('marker_rating_201')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      // Chỉ có đúng 1 badge sao cho marker 201 dù đang ở trạng thái selected (showLabel=true)
      expect(find.byKey(const ValueKey('marker_rating_201')), findsOneWidget);
      expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S2/S6: không overflow trên màn hình hẹp 360x640 với TextScaler 2.0 và Guest chỉ thấy quán sponsor', (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final rSponsor = _makeRestaurant(
        id: 301,
        name: 'Lẩu Nướng Tài Trợ',
        lat: 21.0063,
        lon: 105.9324,
        rating: 4.9,
        isSponsor: true,
      );
      final rRegular = _makeRestaurant(
        id: 302,
        name: 'Cơm Bình Dân',
        lat: 21.0069,
        lon: 105.9330,
        rating: 4.2,
        isSponsor: false,
      );

      final api = _MapMarkerTestApi(restaurants: [rSponsor, rRegular]);

      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(
              size: Size(360, 640),
              textScaler: TextScaler.linear(2.0),
            ),
            child: MapScreen(
              api: api,
              currentUser: null, // Chế độ Khách vãng lai
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byKey(const ValueKey('marker_rating_301')), findsOneWidget);
      expect(find.byKey(const ValueKey('marker_rating_302')), findsNothing);
      expect(tester.takeException(), isNull);
    });
  });
}
