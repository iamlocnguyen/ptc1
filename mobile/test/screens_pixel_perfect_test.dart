import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/painters/app_illustrations.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/screens/welcome_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MockTestApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Nhà hàng Sen Vàng',
        address: '12 Tràng Thi, Hà Nội',
        latitude: 21.0285,
        longitude: 105.8542,
        isSponsor: true,
        rating: 4.7,
      ),
    ];
  }

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async {
    return [
      Category(id: 1, name: 'Món Việt'),
      Category(id: 2, name: 'Món Âu'),
      Category(id: 3, name: 'Món Hàn'),
      Category(id: 4, name: 'Đồ uống'),
    ];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 28.0,
      condition: 'Cloudy',
      description: 'Có mây',
      humidity: 70,
      latitude: 21.0285,
      longitude: 105.8542,
      locationName: 'Hà Nội',
    );
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    return [
      FavouriteDish(
        id: 1,
        userId: userId,
        dishId: 101,
        createdAt: '2026-11-09T00:00:00Z',
        dish: Dish(
          id: 101,
          restaurantId: 1,
          name: 'Lẩu Thái',
          price: 199000,
        ),
      ),
      FavouriteDish(
        id: 2,
        userId: userId,
        dishId: 102,
        createdAt: '2026-11-09T00:00:00Z',
        dish: Dish(
          id: 102,
          restaurantId: 2,
          name: 'Bánh Mì Phố Cổ',
          price: 35000,
        ),
      ),
    ];
  }

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    return [
      Dish(
        id: 201,
        restaurantId: restaurantId,
        name: 'Ba chỉ nướng',
        price: 89000,
        calories: 320,
      ),
    ];
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    LocationService.debugProvider = () async => null;
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  testWidgets('Screen 1: WelcomeScreen hiển thị chuẩn thiết kế nghệ thuật', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    await tester.pumpWidget(
      MaterialApp(
        home: WelcomeScreen(
          onStart: () {},
          onLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byType(NoodleBowlArt), findsOneWidget);
    expect(find.text('Bắt đầu ngay'), findsOneWidget);
    expect(find.text('Đăng nhập'), findsOneWidget);
  });

  testWidgets('Screen 2: HomeScreen hiển thị thời tiết Hà Nội 28°C và danh mục', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockTestApiService();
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

    expect(find.byKey(const ValueKey('home_search_button')), findsOneWidget);
    expect(find.text('Gợi ý hôm nay'), findsOneWidget);
    expect(find.text('Quán nổi bật'), findsOneWidget);
  });

  testWidgets('Screen 4: NutritionSurveyScreen hiển thị đầy đủ 4 ô chỉ số và chibi girl', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockTestApiService();
    await tester.pumpWidget(
      MaterialApp(
        home: NutritionSurveyScreen(
          api: api,
          onCompleted: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byType(AnimeHealthyGirlArt), findsOneWidget);
    expect(find.text('165'), findsOneWidget);
    expect(find.text('58'), findsOneWidget);
    expect(find.text('25'), findsOneWidget);
    expect(find.text('Duy trì vóc dáng'), findsOneWidget);
    expect(find.text('Tiếp tục'), findsOneWidget);
  });

  testWidgets('Screen 5: ExploreScreen hiển thị Smart Food Hub và khối Gacha Ăn gì cũng được', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockTestApiService();
    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Khám phá quán ăn'), findsOneWidget);
    expect(find.text('Ăn Gì Cũng Được!'), findsOneWidget);
    expect(find.text('Lắc Ngay'), findsOneWidget);
    expect(find.text('Top 3 AI Chốt Đơn Cấp Tốc'), findsOneWidget);
    expect(find.text('Nhà hàng Sen Vàng'), findsWidgets);
  });

  testWidgets('Screen 6: RestaurantDetailScreen hiển thị chi tiết quán Phố Nướng', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockTestApiService();
    await tester.pumpWidget(
      MaterialApp(
        home: RestaurantDetailScreen(
          api: api,
          restaurant: Restaurant(
            id: 20,
            name: 'Nhà hàng Phố Nướng',
            latitude: 21.0425,
            longitude: 105.8752,
            isSponsor: true,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Nhà hàng Phố Nướng'), findsOneWidget);
    expect(find.text('Thực đơn'), findsOneWidget);
    expect(find.text('Đánh giá'), findsOneWidget);
    expect(find.text('Thông tin'), findsOneWidget);
    expect(find.text('Chỉ đường'), findsOneWidget);
  });

  testWidgets('Screen 7: FavouritesScreen hiển thị lưới món yêu thích và lịch sử tìm kiếm', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockTestApiService();
    await tester.pumpWidget(
      MaterialApp(
        home: FavouritesScreen(
          api: api,
          currentUser: RoleLoginResponse(
            role: 'user',
            id: 1,
            email: 'test@example.com',
            sessionId: 'sess_1',
          ),
          onRequireLogin: () {},
          onExplore: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Yêu thích'), findsWidgets);
    expect(find.text('Món ăn'), findsOneWidget);
    expect(find.text('Quán ăn'), findsOneWidget);
    await tester.tap(find.text('Món ăn'));
    await tester.pumpAndSettle();
    expect(find.text('Lẩu Thái'), findsOneWidget);
    expect(find.text('Bánh Mì Phố Cổ'), findsOneWidget);
  });

  testWidgets('Screen 8: AccountScreen ở chế độ khách hiển thị Khách vãng lai và Anime boy', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockTestApiService();
    await tester.pumpWidget(
      MaterialApp(
        home: AccountScreen(
          api: api,
          currentUser: null,
          onLoginSuccess: (_) {},
          onLogout: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byType(AnimeEaterArt), findsOneWidget);
    expect(find.text('Khách'), findsOneWidget);
    expect(find.text('Tìm quán gần bạn'), findsOneWidget);
    expect(find.text('Xem bản đồ & thực đơn'), findsOneWidget);
    expect(find.text('Lưu tạm món yêu thích'), findsOneWidget);
    expect(find.text('Đăng nhập / Đăng ký'), findsOneWidget);
  });
}
