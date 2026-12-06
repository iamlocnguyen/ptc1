import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/utils/display_format.dart';
import 'package:mobile/widgets/restaurant_menu_widget.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _MenuCaloriesMockApi extends Fake implements ApiService {
  final List<Dish> dishes;

  _MenuCaloriesMockApi({required this.dishes});

  @override
  Future<List<Category>> getRestaurantCategories(int restaurantId) async => [];

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => dishes;

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async => [];

  @override
  Future<RestaurantReviewsData> getRestaurantReviews(int restaurantId, {int skip = 0, int limit = 20}) async =>
      RestaurantReviewsData(restaurantId: restaurantId);

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => [];

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async => [];

  @override
  Future<void> recordUserHistory({
    required int userId,
    required int restaurantId,
    required String actionType,
    String? weatherLabel,
  }) async {}

  @override
  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async {
    return RestaurantRouteData(
      restaurantId: restaurantId,
      restaurantName: 'Quán Test Calo',
      distanceMeters: 450,
      durationSeconds: 300,
      rawCoordinates: const [],
      isFallback: false,
    );
  }
}

Restaurant _sampleRestaurant() {
  return Restaurant(
    id: 10,
    name: 'Quán Test Calo',
    address: '10 Trâu Quỳ, Gia Lâm, Hà Nội',
    latitude: 21.0062,
    longitude: 105.9324,
    rating: 4.7,
    reviewsCount: 25,
  );
}

Dish _dish({required int id, required String name, int? calories}) {
  return Dish(
    id: id,
    restaurantId: 10,
    name: name,
    description: 'Mô tả $name',
    price: 45000,
    calories: calories,
  );
}

void main() {
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    FavoriteDishesService().clearCache();
    FavoriteRestaurantsService().clearCache();
  });

  group('DisplayFormat.caloriesDisplay boundaries (S1, S2)', () {
    test('rejects null, <= 0, and > 5000; accepts 1..5000', () {
      expect(DisplayFormat.caloriesDisplay(null), isNull);
      expect(DisplayFormat.caloriesDisplay(-10), isNull);
      expect(DisplayFormat.caloriesDisplay(0), isNull);
      expect(DisplayFormat.caloriesDisplay(1), '1 kcal');
      expect(DisplayFormat.caloriesDisplay(520), '520 kcal');
      expect(DisplayFormat.caloriesDisplay(5000), '5000 kcal');
      expect(DisplayFormat.caloriesDisplay(5001), isNull);
    });
  });

  group('RestaurantMenuWidget calories visibility (REQ-127)', () {
    testWidgets('hides kcal on menu list and shows valid kcal only after opening dish detail sheet', (tester) async {
      final api = _MenuCaloriesMockApi(dishes: [
        _dish(id: 1, name: 'Bún Bò Huế', calories: 520),
        _dish(id: 2, name: 'Chả Giò Biên', calories: 1),
        _dish(id: 3, name: 'Lẩu Siêu To', calories: 5000),
      ]);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              api: api,
              restaurant: _sampleRestaurant(),
              scrollController: ScrollController(),
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Bún Bò Huế'), findsOneWidget);
      expect(find.text('520 kcal'), findsNothing);
      expect(find.text('1 kcal'), findsNothing);
      expect(find.text('5000 kcal'), findsNothing);
      expect(find.textContaining('kcal'), findsNothing);

      await tester.ensureVisible(find.byKey(const ValueKey('dish-card-1')));
      await tester.tap(find.byKey(const ValueKey('dish-card-1')));
      await tester.pumpAndSettle();
      expect(find.text('520 kcal'), findsOneWidget);

      await tester.tap(find.byIcon(Icons.close_rounded).last);
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('dish-card-2')));
      await tester.tap(find.byKey(const ValueKey('dish-card-2')));
      await tester.pumpAndSettle();
      expect(find.text('1 kcal'), findsOneWidget);

      await tester.tap(find.byIcon(Icons.close_rounded).last);
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('dish-card-3')));
      await tester.tap(find.byKey(const ValueKey('dish-card-3')));
      await tester.pumpAndSettle();
      expect(find.text('5000 kcal'), findsOneWidget);
    });

    testWidgets('hides kcal both on menu list and detail sheet when calories is null, 0, -5, or 5001 (S1, S2)',
        (tester) async {
      final api = _MenuCaloriesMockApi(dishes: [
        _dish(id: 10, name: 'Món Null', calories: null),
        _dish(id: 11, name: 'Món Zero', calories: 0),
        _dish(id: 12, name: 'Món Negative', calories: -5),
        _dish(id: 13, name: 'Món OverMax', calories: 5001),
      ]);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              api: api,
              restaurant: _sampleRestaurant(),
              scrollController: ScrollController(),
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('kcal'), findsNothing);

      for (final id in [10, 11, 12, 13]) {
        final card = find.byKey(ValueKey('dish-card-$id'));
        await tester.ensureVisible(card);
        await tester.tap(card);
        await tester.pumpAndSettle();

        expect(find.textContaining('kcal'), findsNothing);

        await tester.tap(find.byIcon(Icons.close_rounded).last);
        await tester.pumpAndSettle();
      }
    });
  });

  group('RestaurantDetailScreen menu calories visibility (REQ-127)', () {
    testWidgets('hides kcal on _buildMenuItem list at 360x780 & 390x844, shows in modal on tap (S11)', (tester) async {
      for (final size in const [Size(360, 780), Size(390, 844)]) {
        tester.view.physicalSize = size;
        tester.view.devicePixelRatio = 1.0;

        final api = _MenuCaloriesMockApi(dishes: [
          _dish(id: 20, name: 'Cơm Gà Xối Mỡ', calories: 640),
          _dish(id: 21, name: 'Canh Chua Thiếu Calo', calories: null),
        ]);

        await tester.pumpWidget(
          MaterialApp(
            home: RestaurantDetailScreen(
              api: api,
              restaurant: _sampleRestaurant(),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('Cơm Gà Xối Mỡ'), findsOneWidget);
        expect(find.text('Canh Chua Thiếu Calo'), findsOneWidget);
        expect(find.text('640 kcal'), findsNothing);
        expect(find.text('320 kcal'), findsNothing);

        await tester.ensureVisible(find.text('Cơm Gà Xối Mỡ'));
        await tester.tap(find.text('Cơm Gà Xối Mỡ'));
        await tester.pumpAndSettle();

        expect(find.byKey(const ValueKey('detail_dish_calories_badge')), findsOneWidget);
        expect(find.text('640 kcal'), findsOneWidget);

        await tester.tapAt(const Offset(10, 10));
        await tester.pumpAndSettle();

        await tester.ensureVisible(find.text('Canh Chua Thiếu Calo'));
        await tester.tap(find.text('Canh Chua Thiếu Calo'));
        await tester.pumpAndSettle();

        expect(find.byKey(const ValueKey('detail_dish_calories_badge')), findsNothing);
        expect(find.text('320 kcal'), findsNothing);
        expect(tester.takeException(), isNull);

        await tester.pumpWidget(const SizedBox.shrink());
        await tester.pump();
      }

      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });
    });
  });
}
