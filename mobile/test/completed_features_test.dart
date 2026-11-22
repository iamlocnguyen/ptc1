import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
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
  Future<void> trackUserInteraction({int? userId, int? categoryId}) async {
    calls.add('track:$userId:$categoryId');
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

    test('PreferenceTracker syncs implicit preference to backend only when score >= 3 and logged in', () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final tracker = PreferenceTracker.instance;
      await tracker.init(customPrefs: prefs);
      await tracker.resetScores();

      final fakeApi = _FakeApiService();
      final dish1 = Dish(id: 101, restaurantId: 1, categoryId: 1, name: 'Phở bò', price: 45000);
      final dish2 = Dish(id: 102, restaurantId: 1, categoryId: 1, name: 'Bún bò', price: 45000);
      final dish3 = Dish(id: 103, restaurantId: 1, categoryId: 1, name: 'Miến gà', price: 45000);

      // Click 1 & 2 -> score 2 < 3 -> chưa gọi API
      await tracker.recordDishClick(dish1, api: fakeApi, userId: 7);
      await tracker.recordDishClick(dish2, api: fakeApi, userId: 7);
      expect(fakeApi.calls, isEmpty);

      // Click 3 -> score 3 >= 3 -> tự động gọi trackUserInteraction 1 lần
      await tracker.recordDishClick(dish3, api: fakeApi, userId: 7);
      expect(fakeApi.calls, contains('track:7:1'));

      // Guest (userId == null) -> không gọi API
      final dish4 = Dish(id: 104, restaurantId: 1, categoryId: 2, name: 'Cơm tấm', price: 40000);
      await tracker.recordDishClick(dish4, points: 5, api: fakeApi, userId: null);
      expect(fakeApi.calls.where((c) => c.startsWith('track:null')), isEmpty);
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
  });
}
