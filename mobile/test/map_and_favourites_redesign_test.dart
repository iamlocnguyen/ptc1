import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MockFavRedesignApiService extends ApiService {
  final List<Restaurant> mockRestaurants = [
    Restaurant(
      id: 101,
      name: 'Nhà Hàng Phố Nướng Trâu Quỳ Siêu Dài Để Kiểm Tra Text Overflow Của Widget',
      address: 'Đường Trâu Quỳ, Thị Trấn Trâu Quỳ, Gia Lâm, Hà Nội',
      latitude: 21.0046,
      longitude: 105.9387,
      rating: 4.8,
      openTime: '08:00',
      closeTime: '23:00',
      isSponsor: true,
      rawImageUrl: 'https://example.com/res1.jpg',
    ),
  ];

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 500}) async => mockRestaurants;

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async => mockRestaurants;

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async => mockRestaurants;

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => [];

  @override
  Future<void> removeFavourite(int userId, int favId) async {}

  @override
  Future<void> removeFavouriteDish(int userId, int dishId) async {}
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  group('TASK-072: Bản đồ MapScreen không còn BottomSheet Quán ăn quanh bạn khi chưa chọn quán', () {
    testWidgets('MapScreen: Khi chưa chọn quán (_selectedRestaurant == null), bản đồ full và không có sheet Quán ăn quanh bạn', (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockFavRedesignApiService();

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

      // Xác thực KHÔNG có chữ 'Quán ăn quanh bạn' che nửa màn hình
      expect(find.text('Quán ăn quanh bạn'), findsNothing);
      expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsNothing);

      // Nút định vị GPS và Chú thích marker vẫn hiển thị nổi trên bản đồ
      expect(find.byIcon(Icons.my_location), findsOneWidget);
      expect(find.byIcon(Icons.info_outline), findsOneWidget);
    });

    testWidgets('MapScreen: Khi bấm vào marker hoặc mở quán, sheet chi tiết hiển thị; bấm X thì đóng sheet về full map', (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockFavRedesignApiService();
      final targetRes = mockApi.mockRestaurants.first;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: MapScreen(
              api: mockApi,
              currentUser: null,
              initialLat: targetRes.latitude,
              initialLon: targetRes.longitude,
              initialRestaurant: targetRes,
              onRequireLogin: () {},
            ),
          ),
        ),
      );

      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));

      // Khi có initialRestaurant được chọn, Sheet chi tiết quán mở ra
      expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsOneWidget);

      // Bấm nút đóng (X) trên sheet chi tiết quán
      final closeBtn = find.byIcon(Icons.close_rounded);
      expect(closeBtn, findsOneWidget);
      await tester.tap(closeBtn);
      await tester.pumpAndSettle();

      // Sheet chi tiết quán biến mất, trở lại full map không có sheet Quán ăn quanh bạn
      expect(find.byKey(const ValueKey('restaurant_details_sheet')), findsNothing);
      expect(find.text('Quán ăn quanh bạn'), findsNothing);
    });
  });

  group('TASK-072: Màn hình FavouritesScreen thiết kế lại hiện đại & kiểm thử toàn diện', () {
    final loggedInUser = RoleLoginResponse(
      role: 'user',
      id: 777,
      email: 'foodie@ptc1.vn',
      fullName: 'Phạm Thực Khách',
      sessionId: 'sess-777',
      accessToken: 'token-777',
    );

    testWidgets('FavouritesScreen: Hiển thị Header, Stats Pill, Tab Món ăn và Quán ăn với số lượng chính xác', (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final mockApi = MockFavRedesignApiService();
      final testRes = mockApi.mockRestaurants.first;

      // Lưu 1 quán yêu thích
      await FavoriteRestaurantsService().toggleFavorite(loggedInUser.id, testRes);

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: mockApi,
            currentUser: loggedInUser,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // 1. Tiêu đề chính
      expect(find.text('Yêu thích'), findsOneWidget);

      // 2. Stats Pill Badge
      expect(find.text('0 món • 1 quán'), findsOneWidget);
      expect(find.byIcon(Icons.auto_awesome), findsOneWidget);

      // 3. Tab bar với icon
      expect(find.byIcon(Icons.restaurant_menu_rounded), findsOneWidget);
      expect(find.byIcon(Icons.storefront_rounded), findsOneWidget);
      expect(find.text('Món ăn'), findsOneWidget);
      expect(find.text('Quán ăn'), findsOneWidget);

      // Chuyển sang Tab Quán ăn
      await tester.tap(find.text('Quán ăn'));
      await tester.pumpAndSettle();

      // Thẻ quán hiển thị thông tin
      expect(find.text(testRes.name), findsOneWidget);
      expect(find.text(testRes.address!), findsOneWidget);

      // Nút bookmark
      expect(find.byIcon(Icons.bookmark_rounded), findsOneWidget);
    });

    testWidgets('FavouritesScreen (Case SAI S1): Khách vãng lai hiển thị Guest Auth Gate với nút Đăng nhập', (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      bool loginRequested = false;
      final mockApi = MockFavRedesignApiService();

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: mockApi,
            currentUser: null,
            onRequireLogin: () {
              loginRequested = true;
            },
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Hiển thị trạng thái yêu cầu đăng nhập
      expect(find.text('Đăng nhập để xem món yêu thích'), findsOneWidget);
      expect(find.byIcon(Icons.favorite_border_rounded), findsOneWidget);
      expect(find.text('Đăng nhập ngay'), findsOneWidget);

      // Bấm nút Đăng nhập ngay
      await tester.tap(find.text('Đăng nhập ngay'));
      await tester.pumpAndSettle();
      expect(loginRequested, isTrue);
    });

    testWidgets('FavouritesScreen (Case SAI S1 & S6): Khi danh sách rỗng, hiển thị Empty State với CTA Khám phá', (WidgetTester tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      bool exploreRequested = false;
      final mockApi = MockFavRedesignApiService();

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: mockApi,
            currentUser: loggedInUser,
            onRequireLogin: () {},
            onExplore: () {
              exploreRequested = true;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Mặc định ở tab Món ăn và chưa có món nào
      expect(find.text('Chưa có món yêu thích nào'), findsOneWidget);
      expect(find.text('Khám phá món ngon'), findsOneWidget);

      // Bấm CTA Khám phá món ngon
      await tester.tap(find.text('Khám phá món ngon'));
      await tester.pumpAndSettle();
      expect(exploreRequested, isTrue);

      // Chuyển sang tab Quán ăn (cũng rỗng)
      exploreRequested = false;
      await tester.tap(find.text('Quán ăn'));
      await tester.pumpAndSettle();

      expect(find.text('Chưa có quán ăn yêu thích'), findsOneWidget);
      expect(find.text('Khám phá quán ngay'), findsOneWidget);

      // Bấm CTA Khám phá quán ngay
      await tester.tap(find.text('Khám phá quán ngay'));
      await tester.pumpAndSettle();
      expect(exploreRequested, isTrue);
    });
  });
}
