import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/preference_tracker.dart';
import 'package:mobile/widgets/restaurant_reviews_section.dart';

class _FakeApiService extends ApiService {
  final List<String> calls = [];
  List<Restaurant> remoteFavs = [];
  RestaurantReviewsData reviewsData = const RestaurantReviewsData(
    restaurantId: 1,
    averageRating: 4.5,
    reviewsCount: 10,
    userReviewsCount: 1,
    reviews: [
      RestaurantReview(
        id: 1,
        userId: 99,
        userName: 'Minh Anh',
        restaurantId: 1,
        rating: 5,
        comment: 'Phở ngon, nước dùng đậm đà',
        createdAt: '2026-11-22T10:00:00Z',
        updatedAt: '2026-11-22T10:00:00Z',
      ),
    ],
  );

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    return [];
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    return [];
  }

  @override
  Future<void> trackUserInteraction({int? userId, int? categoryId}) async {
    calls.add('track:$userId:$categoryId');
  }

  @override
  Future<Opinion> incrementUserOpinion({
    required int userId,
    required int categoryId,
    int delta = 1,
    bool hide = false,
  }) async {
    calls.add('increment:$userId:$categoryId:$delta');
    return Opinion(
      id: 1,
      userId: userId,
      categoryId: categoryId,
      hide: hide,
      score: delta,
      createdAt: '',
      updatedAt: '',
    );
  }

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async {
    calls.add('getFavs:$userId');
    return remoteFavs;
  }

  @override
  Future<void> addFavouriteRestaurant(int userId, int restaurantId) async {
    calls.add('addFav:$userId:$restaurantId');
  }

  @override
  Future<void> removeFavouriteRestaurant(int userId, int restaurantId) async {
    calls.add('removeFav:$userId:$restaurantId');
  }

  @override
  Future<List<Restaurant>> syncFavouriteRestaurants(int userId, List<int> restaurantIds) async {
    calls.add('syncFavs:$userId:${restaurantIds.join(",")}');
    return remoteFavs;
  }

  @override
  Future<RestaurantReviewsData> getRestaurantReviews(int restaurantId, {int skip = 0, int limit = 20}) async {
    calls.add('getReviews:$restaurantId');
    return reviewsData;
  }

  @override
  Future<Map<String, dynamic>> submitRestaurantReview({
    required int restaurantId,
    required int userId,
    required int rating,
    String? comment,
  }) async {
    calls.add('submitReview:$restaurantId:$userId:$rating:${comment ?? ""}');
    return {
      'average_rating': 4.8,
      'reviews_count': 11,
      'message': 'OK',
    };
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('REQ-039 Mobile Completed Features', () {
    test('Dish.fromJson parses macro_estimate accurately and handles null', () {
      final dishWithMacro = Dish.fromJson({
        'id': 1,
        'restaurant_id': 10,
        'name': 'Phở bò tái',
        'price': 45000,
        'calories': 520,
        'macro_estimate': {
          'protein_g': 39,
          'carbs_g': 52,
          'fat_g': 17,
          'protein_pct': 30,
          'carbs_pct': 40,
          'fat_pct': 30,
          'source': 'ingredients',
        },
      });
      expect(dishWithMacro.macroEstimate, isNotNull);
      expect(dishWithMacro.macroEstimate!.proteinPct, 30);
      expect(dishWithMacro.macroEstimate!.carbsPct, 40);
      expect(dishWithMacro.macroEstimate!.source, 'ingredients');

      final dishNoMacro = Dish.fromJson({
        'id': 2,
        'restaurant_id': 10,
        'name': 'Trà đá',
        'price': 5000,
      });
      expect(dishNoMacro.macroEstimate, isNull);
    });

    test('PreferenceTracker syncs +1 immediately to backend on valid dish click when logged in', () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final tracker = PreferenceTracker.instance;
      await tracker.init(customPrefs: prefs);
      await tracker.resetScores();

      final fakeApi = _FakeApiService();
      final dish1 = Dish(id: 101, restaurantId: 1, categoryId: 1, name: 'Phở bò', price: 45000);
      final dish2 = Dish(id: 102, restaurantId: 1, categoryId: 1, name: 'Bún bò', price: 45000);

      // Click món 1 khi đã đăng nhập -> gọi incrementUserOpinion ngay (+1)
      final r1 = await tracker.recordDishClick(dish1, api: fakeApi, userId: 7);
      expect(r1, isTrue);
      expect(fakeApi.calls, contains('increment:7:1:1'));

      // Click lại cùng món 1 trong 30s cooldown -> bị chặn, không gọi thêm API
      final r1Cooldown = await tracker.recordDishClick(dish1, api: fakeApi, userId: 7);
      expect(r1Cooldown, isFalse);
      expect(fakeApi.calls.where((c) => c == 'increment:7:1:1').length, 1);

      // Click món 2 cùng category -> gọi thêm lần 2
      final r2 = await tracker.recordDishClick(dish2, api: fakeApi, userId: 7);
      expect(r2, isTrue);
      expect(fakeApi.calls.where((c) => c == 'increment:7:1:1').length, 2);

      // Guest (userId == null) -> không gọi API
      final dish4 = Dish(id: 104, restaurantId: 1, categoryId: 2, name: 'Cơm tấm', price: 40000);
      await tracker.recordDishClick(dish4, points: 1, api: fakeApi, userId: null);
      expect(fakeApi.calls.where((c) => c.startsWith('increment:null')), isEmpty);
    });

    test('FavoriteRestaurantsService syncs toggle with backend API', () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final service = FavoriteRestaurantsService();
      service.setMockPrefs(prefs);
      service.clearCache();

      final fakeApi = _FakeApiService();
      final r = Restaurant(id: 55, name: 'Quán Test', latitude: 21.0, longitude: 105.9);

      final added = await service.toggleFavorite(10, r, api: fakeApi);
      expect(added, isTrue);
      expect(fakeApi.calls, contains('addFav:10:55'));

      final removed = await service.toggleFavorite(10, r, api: fakeApi);
      expect(removed, isFalse);
      expect(fakeApi.calls, contains('removeFav:10:55'));
    });

    testWidgets('RestaurantReviewsSection shows reviews & allows logged-in user to submit', (tester) async {
      final fakeApi = _FakeApiService();
      final r = Restaurant(id: 1, name: 'Phở Gia Lâm', latitude: 21.0, longitude: 105.9, rating: 4.5, reviewsCount: 10);
      final user = RoleLoginResponse(role: 'user', id: 5, email: 'test@ptc1.vn', fullName: 'An', sessionId: 's1');

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: RestaurantReviewsSection(
                api: fakeApi,
                restaurant: r,
                currentUser: user,
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Minh Anh'), findsOneWidget);
      expect(find.text('Phở ngon, nước dùng đậm đà'), findsOneWidget);

      await tester.enterText(find.byType(TextField), 'Rất hài lòng!');
      await tester.tap(find.byType(FilledButton));
      await tester.pumpAndSettle();

      expect(fakeApi.calls.any((c) => c.startsWith('submitReview:1:5:5:Rất hài lòng!')), isTrue);
    });

    test('PreferenceTracker.switchUser isolates scores, cooldown & sync across users and handles corrupt JSON', () async {
      SharedPreferences.setMockInitialValues({
        '${PreferenceTracker.storageKey}_u_999': '{corrupt_json_payload',
      });
      final prefs = await SharedPreferences.getInstance();
      final tracker = PreferenceTracker.instance;
      final fakeApi = _FakeApiService();

      // User 1 tích lũy 3 điểm -> đồng bộ cho User 1
      await tracker.switchUser(1, customPrefs: prefs);
      expect(tracker.activeUserId, 1);
      final dish = Dish(id: 201, restaurantId: 1, categoryId: 5, name: 'Lẩu bò', price: 200000);
      await tracker.recordDishClick(dish, points: 3, api: fakeApi, userId: 1);
      expect(tracker.getScore(5), 3);
      expect(fakeApi.calls, contains('increment:1:5:3'));

      // Logout (switchUser(null)) -> về namespace guest, không thấy điểm của User 1
      await tracker.switchUser(null, customPrefs: prefs);
      expect(tracker.activeUserId, isNull);
      expect(tracker.getScore(5), 0);

      // Login User 2 -> điểm độc lập, không bị lẫn điểm User 1 và vẫn được sync riêng cho User 2
      await tracker.switchUser(2, customPrefs: prefs);
      expect(tracker.getScore(5), 0);
      await tracker.recordDishClick(dish, points: 3, api: fakeApi, userId: 2);
      expect(tracker.getScore(5), 3);
      expect(fakeApi.calls, contains('increment:2:5:3'));

      // Login lại User 1 -> vẫn giữ nguyên điểm đã lưu của User 1
      await tracker.switchUser(1, customPrefs: prefs);
      expect(tracker.getScore(5), 3);

      // Case SAI (S2): JSON hỏng ở namespace user 999 -> fallback map rỗng, không crash
      await tracker.switchUser(999, customPrefs: prefs);
      expect(tracker.allScores, isEmpty);

      // Case SAI (S1): Dish không xác định được category -> trả false, không ghi điểm
      final invalidDish = Dish(id: 202, restaurantId: 1, categoryId: null, name: '   ', price: 10000);
      final recorded = await tracker.recordDishClick(invalidDish, api: fakeApi, userId: 999);
      expect(recorded, isFalse);
      expect(tracker.allScores, isEmpty);

      // Đưa về guest để không ảnh hưởng test sau
      await tracker.switchUser(null, customPrefs: prefs);
    });

    test('FavoriteRestaurantsService & FavoriteDishesService clearCache resets session state for re-sync', () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final favResService = FavoriteRestaurantsService();
      final favDishService = FavoriteDishesService();
      favResService.setMockPrefs(prefs);
      favDishService.setMockPrefs(prefs);
      favResService.clearCache();
      favDishService.clearCache();

      final fakeApi = _FakeApiService();
      fakeApi.remoteFavs = [
        Restaurant(id: 88, name: 'Quán Sync', latitude: 21.01, longitude: 105.93),
      ];

      // Lần 1: gọi API đồng bộ
      final first = await favResService.getFavorites(42, api: fakeApi);
      expect(first.length, 1);
      expect(fakeApi.calls.where((c) => c == 'getFavs:42').length, 1);

      // Lần 2 trong cùng phiên: không gọi lại API
      await favResService.getFavorites(42, api: fakeApi);
      expect(fakeApi.calls.where((c) => c == 'getFavs:42').length, 1);

      // Logout -> clearCache -> lần đăng nhập lại phải gọi lại API để re-sync
      favResService.clearCache();
      favDishService.clearCache();
      await favResService.getFavorites(42, api: fakeApi);
      expect(fakeApi.calls.where((c) => c == 'getFavs:42').length, 2);
    });

    testWidgets('FavouritesScreen forwards onNavigateToMap to RestaurantDetailScreen and handles null safely', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final favResService = FavoriteRestaurantsService();
      favResService.setMockPrefs(prefs);
      favResService.clearCache();

      final fakeApi = _FakeApiService();
      final r = Restaurant(id: 77, name: 'Phở Hà Nội Test', address: 'Gia Lâm', latitude: 21.005, longitude: 105.938);
      fakeApi.remoteFavs = [r];
      final user = RoleLoginResponse(role: 'user', id: 12, email: 'u12@ptc1.vn', fullName: 'Bình', sessionId: 's12');

      double? navigatedLat;
      double? navigatedLon;
      Restaurant? navigatedRes;

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: fakeApi,
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
            onNavigateToMap: (lat, lon, [restaurant]) {
              navigatedLat = lat;
              navigatedLon = lon;
              navigatedRes = restaurant;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Chuyển sang tab Quán ăn yêu thích (index 1) và bấm mở chi tiết quán
      final placeTab = find.textContaining('Quán ăn');
      if (placeTab.evaluate().isNotEmpty) {
        await tester.tap(placeTab.first);
        await tester.pumpAndSettle();
      }
      expect(find.text('Phở Hà Nội Test'), findsOneWidget);
      await tester.tap(find.text('Phở Hà Nội Test'));
      await tester.pumpAndSettle();

      // Bấm nút Chỉ đường trên RestaurantDetailScreen -> phải gọi onNavigateToMap
      final dirBtn = find.byIcon(Icons.directions_rounded);
      expect(dirBtn, findsOneWidget);
      await tester.tap(dirBtn);
      await tester.pumpAndSettle();

      expect(navigatedLat, 21.005);
      expect(navigatedLon, 105.938);
      expect(navigatedRes?.id, 77);
    });

    testWidgets('RestaurantDetailScreen handles null onNavigateToMap gracefully with SnackBar', (tester) async {
      final fakeApi = _FakeApiService();
      final r = Restaurant(id: 77, name: 'Phở Hà Nội Test', address: 'Gia Lâm', latitude: 21.005, longitude: 105.938);
      final user = RoleLoginResponse(role: 'user', id: 12, email: 'u12@ptc1.vn', fullName: 'Bình', sessionId: 's12');

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: fakeApi,
            restaurant: r,
            currentUser: user,
            onNavigateToMap: null,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byIcon(Icons.directions_rounded));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      expect(find.byType(SnackBar), findsOneWidget);
    });
  });
}
