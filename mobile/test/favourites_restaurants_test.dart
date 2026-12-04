import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class FakeFavApiService extends ApiService {
  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => [];

  @override
  Future<void> removeFavourite(int userId, int favId) async {}

  @override
  Future<void> removeFavouriteDish(int userId, int dishId) async {}
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
  });

  testWidgets('FavouritesScreen hiển thị danh sách quán ăn yêu thích khi chuyển sang tab Quán ăn', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final loggedInUser = RoleLoginResponse(
      role: 'user',
      id: 99,
      email: 'user@example.com',
      fullName: 'Thực khách Test',
      sessionId: 'sess-1',
      accessToken: 'token-abc',
    );

    final testRestaurant = Restaurant(
      id: 101,
      name: 'Nhà Hàng Phố Nướng Trâu Quỳ',
      address: 'Đường Trâu Quỳ, Gia Lâm, Hà Nội',
      latitude: 21.0046,
      longitude: 105.9387,
      rating: 4.8,
      openTime: '08:00',
      closeTime: '23:00',
    );

    // Lưu trước 1 quán vào danh sách yêu thích của người dùng 99
    await FavoriteRestaurantsService().toggleFavorite(loggedInUser.id, testRestaurant);

    final api = FakeFavApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: FavouritesScreen(
          api: api,
          currentUser: loggedInUser,
          onRequireLogin: () {},
          onExplore: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Chuyển sang Tab Quán ăn
    await tester.tap(find.text('Quán ăn'));
    await tester.pumpAndSettle();

    // Tên quán ăn yêu thích phải hiển thị trên màn hình
    expect(find.text('Nhà Hàng Phố Nướng Trâu Quỳ'), findsOneWidget);
    expect(find.text('Đường Trâu Quỳ, Gia Lâm, Hà Nội'), findsOneWidget);

    // Nhấn nút bỏ lưu trên card quán ăn (REQ-113 Editorial redesign dùng EditorialFavoriteButton)
    final removeBtn = find.byKey(const ValueKey('fav_restaurant_remove_101'));
    expect(removeBtn, findsOneWidget);
    await tester.tap(removeBtn);
    await tester.pumpAndSettle();

    // Sau khi xóa, hiển thị trạng thái rỗng
    expect(find.text('Chưa có quán ăn yêu thích'), findsOneWidget);
  });

  testWidgets('FavouritesScreen hiển thị món ăn yêu thích và xóa món thành công', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final loggedInUser = RoleLoginResponse(
      role: 'user',
      id: 99,
      email: 'user@example.com',
      fullName: 'Thực khách Test',
      sessionId: 'sess-1',
      accessToken: 'token-abc',
    );

    final testDish = Dish(
      id: 1181,
      restaurantId: 326,
      name: 'Sườn non heo rim mắm tỏi đậm đà',
      price: 95000,
      calories: 490,
      imageUrl: 'https://example.com/suon.jpg',
    );

    // Lưu món ăn vào FavoriteDishesService
    await FavoriteDishesService().toggleFavorite(loggedInUser.id, testDish);

    final api = FakeFavApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: FavouritesScreen(
          api: api,
          currentUser: loggedInUser,
          onRequireLogin: () {},
          onExplore: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Chuyển sang Tab Món ăn (vì mặc định đang mở Tab Nhà hàng chuẩn thiết kế)
    await tester.tap(find.text('Món ăn'));
    await tester.pumpAndSettle();

    // Món ăn yêu thích hiển thị trên màn hình
    expect(find.text('Sườn non heo rim mắm tỏi đậm đà'), findsOneWidget);

    // Bấm nút xóa món yêu thích (icon favorite_rounded màu đỏ trên card món)
    final removeHeart = find.byIcon(Icons.favorite_rounded);
    expect(removeHeart, findsWidgets);
    await tester.tap(removeHeart.first);
    await tester.pumpAndSettle();

    // Sau khi xóa, hiển thị trạng thái rỗng
    expect(find.text('Chưa có món yêu thích nào'), findsOneWidget);
  });
}
