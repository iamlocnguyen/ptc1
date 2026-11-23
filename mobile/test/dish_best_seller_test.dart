import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/restaurant_menu_widget.dart';

class _FakeBestSellerMenuApi extends Fake implements ApiService {
  final List<Dish> dishes;
  _FakeBestSellerMenuApi(this.dishes);

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    if (categoryId != null) {
      return dishes.where((d) => d.categoryId == categoryId).toList();
    }
    return dishes;
  }

  @override
  Future<List<Category>> getRestaurantCategories(int restaurantId) async {
    return [
      Category(id: 1, name: 'Phở & Bún', displayOrder: 1),
    ];
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Dish & FeaturedDish best_seller JSON parsing', () {
    test('Dish.fromJson parses true, false, missing, null, and invalid types safely', () {
      final dishTrue = Dish.fromJson({
        'id': 1,
        'restaurant_id': 10,
        'name': 'Phở Đặc Biệt',
        'price': 55000,
        'best_seller': true,
      });
      expect(dishTrue.bestSeller, isTrue);
      expect(dishTrue.toJson()['best_seller'], isTrue);

      final dishFalse = Dish.fromJson({
        'id': 2,
        'restaurant_id': 10,
        'name': 'Phở Tái',
        'price': 45000,
        'best_seller': false,
      });
      expect(dishFalse.bestSeller, isFalse);

      final dishMissing = Dish.fromJson({
        'id': 3,
        'restaurant_id': 10,
        'name': 'Trà Đá',
        'price': 5000,
      });
      expect(dishMissing.bestSeller, isFalse);

      final dishNull = Dish.fromJson({
        'id': 4,
        'restaurant_id': 10,
        'name': 'Quẩy',
        'price': 10000,
        'best_seller': null,
      });
      expect(dishNull.bestSeller, isFalse);

      final dishWrongType = Dish.fromJson({
        'id': 5,
        'restaurant_id': 10,
        'name': 'Bún Chả',
        'price': 40000,
        'best_seller': 'true',
      });
      expect(dishWrongType.bestSeller, isFalse);
    });

    test('FeaturedDish.fromJson parses best_seller safely', () {
      final featuredTrue = FeaturedDish.fromJson({
        'id': 10,
        'name': 'Bún Bò Huế',
        'price': 50000,
        'best_seller': true,
      });
      expect(featuredTrue.bestSeller, isTrue);
      expect(featuredTrue.toJson()['best_seller'], isTrue);

      final featuredMissing = FeaturedDish.fromJson({
        'id': 11,
        'name': 'Cơm Tấm',
        'price': 45000,
      });
      expect(featuredMissing.bestSeller, isFalse);
    });
  });

  group('RestaurantMenuWidget best_seller badge rendering (S6)', () {
    final testRestaurant = Restaurant(
      id: 100,
      name: 'Quán Phở Test',
      address: 'Gia Lâm, Hà Nội',
      latitude: 21.0062,
      longitude: 105.9325,
      isActive: true,
    );

    testWidgets('shows bestseller badge only on dish with bestSeller=true, not hardcoded index 0', (tester) async {
      final dishes = [
        Dish(
          id: 1,
          restaurantId: 100,
          name: 'Món Đầu Không Bán Chạy',
          price: 35000,
          categoryId: 1,
          bestSeller: false,
        ),
        Dish(
          id: 2,
          restaurantId: 100,
          name: 'Món Thứ Hai Bán Chạy',
          price: 55000,
          categoryId: 1,
          bestSeller: true,
        ),
      ];

      final scrollController = ScrollController();
      addTearDown(scrollController.dispose);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              api: _FakeBestSellerMenuApi(dishes),
              restaurant: testRestaurant,
              scrollController: scrollController,
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('dish-bestseller-badge-1')), findsNothing);
      expect(find.byKey(const ValueKey('dish-bestseller-badge-2')), findsOneWidget);
    });

    testWidgets('shows no bestseller badge when restaurant has 0 best_seller dishes', (tester) async {
      final dishes = [
        Dish(
          id: 11,
          restaurantId: 100,
          name: 'Món Thường 1',
          price: 30000,
          categoryId: 1,
          bestSeller: false,
        ),
        Dish(
          id: 12,
          restaurantId: 100,
          name: 'Món Thường 2',
          price: 40000,
          categoryId: 1,
          bestSeller: false,
        ),
      ];

      final scrollController = ScrollController();
      addTearDown(scrollController.dispose);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              api: _FakeBestSellerMenuApi(dishes),
              restaurant: testRestaurant,
              scrollController: scrollController,
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('dish-bestseller-badge-11')), findsNothing);
      expect(find.byKey(const ValueKey('dish-bestseller-badge-12')), findsNothing);
    });
  });
}
