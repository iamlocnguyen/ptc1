import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/shell/main_shell.dart';
import 'package:mobile/utils/display_format.dart';
import 'package:mobile/widgets/editorial/editorial_image.dart';
import 'package:mobile/widgets/editorial/editorial_magazine_card.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _StandardTestApi extends ApiService {
  final List<Restaurant> restaurants;
  final List<FavouriteDish> favouriteDishes;
  final Map<int, List<Dish>> dishesByRestaurant;
  final CurrentWeather? weather;
  final UserProfile? profile;
  final bool shouldFail;

  _StandardTestApi({
    this.restaurants = const [],
    this.favouriteDishes = const [],
    this.dishesByRestaurant = const {},
    this.weather,
    this.profile,
    this.shouldFail = false,
  });

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    if (shouldFail) throw Exception('Dishes error');
    return dishesByRestaurant[restaurantId] ?? const [];
  }

  @override
  Future<RestaurantReviewsData> getRestaurantReviews(
    int restaurantId, {
    int skip = 0,
    int limit = 20,
  }) async =>
      RestaurantReviewsData(restaurantId: restaurantId);

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    if (shouldFail) throw Exception('Network error');
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async {
    if (shouldFail) throw Exception('Network error');
    return restaurants;
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    if (shouldFail) throw Exception('Network error');
    return restaurants;
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    if (shouldFail || weather == null) throw Exception('Weather unavailable');
    return weather!;
  }

  @override
  Future<CuratedHubResponse?> getCuratedHub({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async {
    if (shouldFail) throw Exception('Hub unavailable');
    return CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 14:00',
        weatherDesc: weather?.description ?? '',
        targetCaloriesDisplay: '500 - 700 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: restaurants.take(3).toList(),
      nutritionPicks: const [],
      criticPicks: const [],
      budgetPicks: const [],
    );
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    if (shouldFail) throw Exception('Fav error');
    return favouriteDishes;
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    if (shouldFail) throw Exception('Profile error');
    return profile ?? UserProfile(id: 1, userId: userId, isOnboarded: false);
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    LocationService.debugProvider = () async => {'lat': 21.00625592917445, 'lon': 105.93236514421855};
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  group('DisplayFormat S1/S2 edge cases', () {
    test('rating, reviewsSummary, caloriesDisplay, weatherSubline không bịa số ảo', () {
      expect(DisplayFormat.rating(null), isNull);
      expect(DisplayFormat.rating(0), isNull);
      expect(DisplayFormat.rating(-2.0), isNull);
      expect(DisplayFormat.rating(5.5), isNull);
      expect(DisplayFormat.rating(double.nan), isNull);
      expect(DisplayFormat.rating(4.5), '4.5');

      expect(DisplayFormat.reviewsSummary(null), isNull);
      expect(DisplayFormat.reviewsSummary(0), isNull);
      expect(DisplayFormat.reviewsSummary(-5), isNull);
      expect(DisplayFormat.reviewsSummary(42), '(42 đánh giá)');
      expect(DisplayFormat.reviewsSummary(1250), '(1.3k đánh giá)');

      expect(DisplayFormat.caloriesDisplay(null), isNull);
      expect(DisplayFormat.caloriesDisplay(0), isNull);
      expect(DisplayFormat.caloriesDisplay(-100), isNull);
      expect(DisplayFormat.caloriesDisplay(1), '1 kcal');
      expect(DisplayFormat.caloriesDisplay(480), '480 kcal');
      expect(DisplayFormat.caloriesDisplay(5000), '5000 kcal');
      expect(DisplayFormat.caloriesDisplay(5001), isNull);

      expect(DisplayFormat.weatherSubline(feelsLike: null, humidity: null), isNull);
      expect(DisplayFormat.weatherSubline(feelsLike: 30.2, humidity: 65), 'Cảm giác 30° • Độ ẩm 65%');
    });
  });

  group('MainShell & 5 Screens — Chuẩn UI & 100% Dữ liệu thật', () {
    testWidgets('MainShell dùng icon trái tim cho tab Yêu thích', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _StandardTestApi();
      await tester.pumpWidget(MaterialApp(home: MainShell(apiService: api)));
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byIcon(Icons.favorite_border_rounded), findsWidgets);
    });

    testWidgets('HomeScreen không mock Mai Lan, 1.2k, 24° - 32° và chặn guest lưu tim không side-effect',
        (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      bool loginPrompted = false;
      final res = Restaurant(
        id: 501,
        name: 'Bún Cá Thật Gia Lâm',
        address: '10 Ngô Xuân Quảng',
        latitude: 21.0065,
        longitude: 105.9325,
        isSponsor: true,
        rating: null,
        reviewsCount: 0,
      );
      final api = _StandardTestApi(restaurants: [res], weather: null);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () => loginPrompted = true,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('Mai Lan'), findsNothing);
      expect(find.textContaining('1.2k'), findsNothing);
      expect(find.textContaining('24° - 32°'), findsNothing);
      expect(find.text('Bún Cá Thật Gia Lâm'), findsWidgets);

      // Guest bấm tim -> gọi onRequireLogin, không ghi vào FavoriteRestaurantsService
      await tester.tap(find.byKey(const ValueKey('home_featured_fav_501')));
      await tester.pump();
      expect(loginPrompted, isTrue);
      final saved = await FavoriteRestaurantsService().getFavorites(0);
      expect(saved, isEmpty);
    });

    testWidgets('ExploreScreen không mock 2.8k đánh giá hay 520 kcal khi thiếu dữ liệu thật', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = Restaurant(
        id: 601,
        name: 'Cơm Tấm Thật',
        address: '25 Trâu Quỳ',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: true,
        rating: 4.5,
        reviewsCount: 18,
        recommendation: RestaurantRecommendation(
          score: 0.9,
          featuredDish: FeaturedDish(id: 701, name: 'Cơm Sườn Nướng', price: 45000, calories: null),
        ),
      );
      final api = _StandardTestApi(restaurants: [res]);

      await tester.pumpWidget(
        MaterialApp(
          home: ExploreScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('2.8k'), findsNothing);
      expect(find.textContaining('520 kcal'), findsNothing);
      expect(find.text('Cơm Tấm Thật'), findsOneWidget);
      expect(find.byIcon(Icons.star_rounded), findsOneWidget);
      expect(find.textContaining('4.5'), findsOneWidget);
      expect(find.textContaining('Gần bạn'), findsOneWidget);
      expect(find.text('45.000đ'), findsNothing);
      expect(find.text('Chuẩn Thể Trạng & Calo'), findsOneWidget);
    });

    testWidgets('MapScreen không mock Phở Xinh, 1.2k đánh giá hay 1.2 km', (tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = Restaurant(
        id: 801,
        name: 'Quán Lẩu Thật',
        address: '88 Cổ Bi, Gia Lâm',
        latitude: 21.010,
        longitude: 105.935,
        isSponsor: true,
        rating: 4.4,
        reviewsCount: 35,
        openTime: '09:00',
        closeTime: '22:00',
      );
      final api = _StandardTestApi(restaurants: [res]);

      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: api,
            currentUser: null,
            initialLat: res.latitude,
            initialLon: res.longitude,
            initialRestaurant: res,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.textContaining('Phở Xinh'), findsNothing);
      expect(find.textContaining('1.2k'), findsNothing);
      // Cluster 5 (Editorial MapSheet): hiển thị rating số thực '4.4' (không mock 1.2k/đánh giá thừa trên sheet map)
      expect(find.text('4.4'), findsWidgets);
    });

    testWidgets('FavouritesScreen tab Đã lưu gộp quán & món thật và không mock 1.2k', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final user = RoleLoginResponse(
        role: 'user',
        id: 88,
        email: 'thuckhach@ptc1.vn',
        fullName: 'Nguyễn Minh',
        sessionId: 'sess-88',
      );
      final res = Restaurant(
        id: 901,
        name: 'Quán Bún Đậu Thật',
        address: '15 Trâu Quỳ',
        latitude: 21.005,
        longitude: 105.932,
        rating: 4.6,
        reviewsCount: 12,
      );
      await FavoriteRestaurantsService().toggleFavorite(user.id, res);

      final api = _StandardTestApi(
        favouriteDishes: [
          FavouriteDish(
            id: 1,
            userId: user.id,
            dishId: 999,
            createdAt: '2026-11-22T00:00:00Z',
            dish: Dish(id: 999, restaurantId: 901, name: 'Bún Đậu Mắm Tôm', price: 40000),
          ),
        ],
      );

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: api,
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Đã lưu'));
      await tester.pumpAndSettle();

      expect(find.text('Quán Bún Đậu Thật'), findsOneWidget);
      expect(find.text('Bún Đậu Mắm Tôm'), findsOneWidget);
      expect(find.textContaining('1.2k'), findsNothing);
      expect(find.textContaining('12 đánh giá'), findsOneWidget);
    });

    testWidgets('AccountScreen không mock 1.250 điểm, Đơn hàng của tôi, Mai Lan và nối tab Yêu thích', (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      bool navigatedToFav = false;
      final user = RoleLoginResponse(
        role: 'user',
        id: 77,
        email: 'an.nguyen@ptc1.vn',
        fullName: 'Nguyễn An',
        sessionId: 'sess-77',
      );
      final api = _StandardTestApi(
        profile: UserProfile(
          id: 1,
          userId: 77,
          heightCm: 170,
          weightKg: 62,
          bmi: 21.5,
          bmiCategory: 'normal',
          targetGoal: 'maintain',
          isOnboarded: true,
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: user,
            onLoginSuccess: (_) {},
            onLogout: () {},
            onNavigateToFavourites: () => navigatedToFav = true,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Nguyễn An'), findsOneWidget);
      expect(find.text('an.nguyen@ptc1.vn'), findsOneWidget);
      expect(find.textContaining('BMI 21.5'), findsOneWidget);
      expect(find.textContaining('1.250 điểm'), findsNothing);
      expect(find.text('Đơn hàng của tôi'), findsNothing);
      expect(find.text('Mai Lan'), findsNothing);

      await tester.tap(find.text('Yêu thích'));
      await tester.pump();
      expect(navigatedToFav, isTrue);
    });

    testWidgets('S8: Khi API lỗi toàn bộ, HomeScreen và ExploreScreen không crash và không hiện dữ liệu mock',
        (tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final failingApi = _StandardTestApi(shouldFail: true);
      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: failingApi,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('Mai Lan'), findsNothing);
      expect(find.textContaining('1.2k'), findsNothing);
      expect(find.textContaining('24° - 32°'), findsNothing);
    });

    testWidgets(
        'REQ-126 HomeScreen và SearchScreen dùng ảnh quán thật hoặc placeholder, không lấy ảnh món hay Unsplash',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final noStoreRest = Restaurant(
        id: 901,
        name: 'Quán Phở Không Ảnh',
        address: '12 Trâu Quỳ',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: true,
        rawImageUrl: 'https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r901/d1.jpg',
        recommendation: RestaurantRecommendation(
          score: 90,
          featuredDish: FeaturedDish(
            id: 9010,
            name: 'Phở Tái Nạm',
            price: 45000,
            imageUrl: 'https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r901/d1.jpg',
          ),
        ),
      );
      final api = _StandardTestApi(restaurants: [noStoreRest]);

      // 1. HomeScreen: restaurant card shows fallback (imageUrl == null), dish chip keeps dish imageUrl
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

      final restaurantCardImages = tester
          .widgetList<EditorialImage>(
            find.byWidgetPredicate((w) => w is EditorialImage && w.width == 80 && w.height == 80),
          )
          .toList();
      expect(restaurantCardImages, hasLength(1));
      expect(restaurantCardImages.first.imageUrl, isNull);
      expect(restaurantCardImages.first.fallbackIcon, Icons.storefront_outlined);

      final dishCardImages = tester
          .widgetList<EditorialImage>(
            find.descendant(of: find.byType(EditorialMagazineCard), matching: find.byType(EditorialImage)),
          )
          .toList();
      expect(dishCardImages, isNotEmpty);
      expect(
        dishCardImages.first.imageUrl,
        'https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r901/d1.jpg',
      );
      expect(find.byKey(const ValueKey('editorial_image_fallback')), findsWidgets);

      // 2. SearchScreen: restaurant without store image shows neutral EditorialImage fallback, never Unsplash
      await tester.pumpWidget(
        MaterialApp(
          home: SearchScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () {},
            initialRestaurants: [noStoreRest],
            initialQuery: 'Phở',
          ),
        ),
      );
      await tester.pumpAndSettle();

      final searchImage = tester.widget<EditorialImage>(find.byType(EditorialImage).first);
      expect(searchImage.imageUrl, isNull);
      expect(find.byKey(const ValueKey('editorial_image_fallback')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'RestaurantDetailScreen dùng ảnh quán (hoặc placeholder quán) cho header và giữ ảnh món ăn (hoặc placeholder món) cho menu',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final rest = Restaurant(
        id: 902,
        name: 'Quán Chi Tiết',
        address: 'Trâu Quỳ, Gia Lâm',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: true,
        rawImageUrl: null,
      );
      final dishes = [
        Dish(
          id: 9021,
          restaurantId: 902,
          name: 'Phở Bò Có Ảnh',
          price: 45000,
          calories: 420,
          imageUrl: 'https://cdn.example.com/dish_9021.webp',
        ),
        Dish(
          id: 9022,
          restaurantId: 902,
          name: 'Phở Gà Chưa Có Ảnh',
          price: 40000,
          calories: 380,
          imageUrl: null,
        ),
      ];

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: _StandardTestApi(
              restaurants: [rest],
              dishesByRestaurant: {902: dishes},
            ),
            restaurant: rest,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Header uses restaurant_image_fallback (storefront)
      expect(find.byKey(const ValueKey('restaurant_image_fallback')), findsOneWidget);

      // Menu items use EditorialImage with dish imageUrl or ramen_dining_outlined fallback (never Unsplash)
      final menuDishImages = tester
          .widgetList<EditorialImage>(
            find.byWidgetPredicate((w) => w is EditorialImage && w.width == 68 && w.height == 68),
          )
          .toList();
      expect(menuDishImages, hasLength(2));
      expect(menuDishImages[0].imageUrl, 'https://cdn.example.com/dish_9021.webp');
      expect(menuDishImages[0].fallbackIcon, Icons.ramen_dining_outlined);
      expect(menuDishImages[1].imageUrl, isNull);
      expect(menuDishImages[1].fallbackIcon, Icons.ramen_dining_outlined);
      expect(tester.takeException(), isNull);
    });
  });
}
