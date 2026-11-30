import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/widgets/restaurant_image.dart';

// 1x1 transparent PNG
final _valid1x1Png = Uint8List.fromList([
  0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
  0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
  0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
  0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4,
  0x89, 0x00, 0x00, 0x00, 0x0A, 0x49, 0x44, 0x41,
  0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
  0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00,
  0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE,
  0x42, 0x60, 0x82,
]);

Restaurant _makeRestaurant({
  String? rawImageUrl,
  String? dishImageUrl,
}) {
  return Restaurant(
    id: 1,
    name: 'Quán Phở Test',
    address: 'Trâu Quỳ, Gia Lâm',
    latitude: 21.0055,
    longitude: 105.9325,
    rawImageUrl: rawImageUrl,
    recommendation: dishImageUrl == null
        ? null
        : RestaurantRecommendation(
            featuredDish: FeaturedDish(
              id: 10,
              name: 'Phở bò tái',
              price: 45000,
              imageUrl: dishImageUrl,
            ),
            score: 8.5,
          ),
  );
}

void main() {
  test('isValidImageUrl và Restaurant.imageSource phân biệt chính xác 3 nhánh', () {
    expect(isValidImageUrl('https://cdn.example.com/store.webp'), isTrue);
    expect(isValidImageUrl('  http://localhost:8001/uploads/restaurants/r1.webp  '), isTrue);
    expect(isValidImageUrl('javascript:alert(1)'), isFalse);
    expect(isValidImageUrl('https://u:p@evil.com/a.webp'), isFalse);
    expect(isValidImageUrl('https://example.com/a b.webp'), isFalse);
    expect(isValidImageUrl('https://example.com/${'a' * 1000}'), isFalse);

    final storeRest = _makeRestaurant(
      rawImageUrl: 'https://cdn.example.com/store.webp',
      dishImageUrl: 'https://cdn.example.com/dish.webp',
    );
    expect(storeRest.hasStoreImage, isTrue);
    expect(storeRest.imageSource, RestaurantImageSource.store);
    expect(storeRest.imageUrl, 'https://cdn.example.com/store.webp');

    final dishOnlyRest = _makeRestaurant(
      rawImageUrl: 'javascript:alert(1)',
      dishImageUrl: 'https://cdn.example.com/dish.webp',
    );
    expect(dishOnlyRest.hasStoreImage, isFalse);
    expect(dishOnlyRest.imageSource, RestaurantImageSource.dish);
    expect(dishOnlyRest.imageUrl, 'https://cdn.example.com/dish.webp');

    final noneRest = _makeRestaurant(rawImageUrl: null, dishImageUrl: null);
    expect(noneRest.hasStoreImage, isFalse);
    expect(noneRest.imageSource, RestaurantImageSource.none);
    expect(noneRest.imageUrl, isNull);
  });

  testWidgets('RestaurantImage hiển thị chip đúng theo nguồn ảnh (store / dish / none)', (tester) async {
    final storeRest = _makeRestaurant(rawImageUrl: 'https://cdn.example.com/store.webp');
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: RestaurantImage(
            restaurant: storeRest,
            height: 200,
            width: 300,
            showSourceBadge: true,
            storeImageProvider: MemoryImage(_valid1x1Png),
          ),
        ),
      ),
    );
    await tester.pump();
    expect(find.byKey(const ValueKey('restaurant_store_photo_chip')), findsOneWidget);
    expect(find.byKey(const ValueKey('restaurant_image_source_chip')), findsNothing);

    final dishRest = _makeRestaurant(dishImageUrl: 'https://cdn.example.com/dish.webp');
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: RestaurantImage(
            restaurant: dishRest,
            height: 200,
            width: 300,
            showSourceBadge: true,
            dishImageProvider: MemoryImage(_valid1x1Png),
          ),
        ),
      ),
    );
    await tester.pump();
    expect(find.byKey(const ValueKey('restaurant_image_source_chip')), findsOneWidget);
    expect(find.text('Ảnh minh họa món'), findsOneWidget);

    final noneRest = _makeRestaurant();
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: RestaurantImage(
            restaurant: noneRest,
            height: 200,
            width: 300,
            showSourceBadge: true,
          ),
        ),
      ),
    );
    await tester.pump();
    expect(find.byKey(const ValueKey('restaurant_image_fallback')), findsOneWidget);
    expect(find.byKey(const ValueKey('restaurant_image_source_chip')), findsNothing);
    expect(find.byKey(const ValueKey('restaurant_store_photo_chip')), findsNothing);
  });

  testWidgets('RestaurantImage fallback chain: ảnh quán lỗi -> ảnh món -> placeholder', (tester) async {
    final storeFailDishOk = _makeRestaurant(
      rawImageUrl: 'https://cdn.example.com/broken.webp',
      dishImageUrl: 'https://cdn.example.com/dish.webp',
    );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: RestaurantImage(
            restaurant: storeFailDishOk,
            height: 200,
            width: 300,
            storeImageProvider: MemoryImage(Uint8List.fromList([1, 2, 3])), // invalid image bytes
            dishImageProvider: MemoryImage(_valid1x1Png),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('restaurant_dish_fallback_image')), findsOneWidget);
    expect(find.byKey(const ValueKey('restaurant_image_fallback')), findsNothing);

    final bothFail = _makeRestaurant(
      rawImageUrl: 'https://cdn.example.com/broken.webp',
      dishImageUrl: 'https://cdn.example.com/broken_dish.webp',
    );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: RestaurantImage(
            restaurant: bothFail,
            height: 200,
            width: 300,
            storeImageProvider: MemoryImage(Uint8List.fromList([1, 2, 3])),
            dishImageProvider: MemoryImage(Uint8List.fromList([4, 5, 6])),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('restaurant_image_fallback')), findsOneWidget);
    expect(find.byIcon(Icons.storefront_outlined), findsOneWidget);
  });
}
