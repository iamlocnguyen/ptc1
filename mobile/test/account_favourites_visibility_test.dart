import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _StubApiService extends ApiService {
  int getUserProfileCalls = 0;

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    getUserProfileCalls += 1;
    return UserProfile(
      id: 1,
      userId: userId,
      fullName: 'Thực Khách Test',
    );
  }
}

RoleLoginResponse _sampleUser() => RoleLoginResponse(
      id: 1,
      email: 'user@example.com',
      fullName: 'Thực Khách Test',
      role: 'user',
      sessionId: 'test-session',
    );

void main() {
  setUp(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  tearDown(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  testWidgets(
      'Guest (chưa đăng nhập) hiển thị đầy đủ bố cục như đăng nhập và yêu cầu đăng nhập khi chạm tính năng cá nhân',
      (tester) async {
    final api = _StubApiService();
    var openedFavourites = false;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: AccountScreen(
            api: api,
            currentUser: null,
            onLoginSuccess: (_) {},
            onLogout: () {},
            onNavigateToFavourites: () {
              openedFavourites = true;
            },
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Khách'), findsOneWidget);
    expect(find.text('Đăng nhập / Đăng ký'), findsOneWidget);
    expect(find.byKey(const ValueKey('account_editorial_health_bento')), findsOneWidget);
    expect(find.text('Chỉ số BMI'), findsOneWidget);
    expect(find.text('Kcal / ngày'), findsOneWidget);
    expect(find.text('Đã lưu'), findsOneWidget);
    expect(find.text('Lịch sử'), findsOneWidget);
    expect(find.text('Cài đặt'), findsOneWidget);
    expect(find.byKey(const ValueKey('account_edit_profile_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_nutrition_profile_link')), findsOneWidget);
    expect(find.text('Danh sách yêu thích'), findsOneWidget);
    expect(find.text('Phiên bản ứng dụng'), findsOneWidget);
    expect(find.text('Đăng xuất'), findsNothing);

    // Chạm mục không phải cá nhân (Phiên bản ứng dụng) -> không hiện thông báo đăng nhập
    await tester.ensureVisible(find.text('Phiên bản ứng dụng'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Phiên bản ứng dụng'));
    await tester.pumpAndSettle();
    expect(find.text('Đăng nhập để sử dụng tính năng này'), findsNothing);

    // Chạm chức năng cá nhân (Danh sách yêu thích) -> hiện thông báo yêu cầu đăng nhập, không điều hướng & không gọi API
    await tester.ensureVisible(find.byKey(const ValueKey('account_favourites_link')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('account_favourites_link')));
    await tester.pumpAndSettle();

    expect(find.text('Đăng nhập để sử dụng tính năng này'), findsOneWidget);
    expect(openedFavourites, isFalse);
    expect(api.getUserProfileCalls, 0);

    // Chạm nút Đăng nhập trên SnackBar -> mở modal đăng nhập khách hàng
    await tester.tap(find.text('Đăng nhập').last);
    await tester.pumpAndSettle();
    expect(find.text('Đăng nhập khách hàng'), findsOneWidget);
  });

  testWidgets(
      'User đã đăng nhập mở Yêu thích từ nhóm Hoạt động & Khẩu vị với tổng số lượng và Cài đặt 2 nhóm 3+3 gọn sạch',
      (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final favRest = FavoriteRestaurantsService()
      ..setMockPrefs(prefs)
      ..clearCache();
    final favDish = FavoriteDishesService()
      ..setMockPrefs(prefs)
      ..clearCache();
    for (var i = 1; i <= 3; i++) {
      await favRest.toggleFavorite(
        1,
        Restaurant(id: i, name: 'Quán $i', latitude: 21.0, longitude: 105.8),
      );
    }
    await favDish.toggleFavorite(
      1,
      Dish(id: 50, restaurantId: 1, name: 'Phở bò', price: 45000),
    );

    var openedFavourites = false;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: AccountScreen(
            api: _StubApiService(),
            currentUser: _sampleUser(),
            favoriteRestaurantsService: favRest,
            favoriteDishesService: favDish,
            onLoginSuccess: (_) {},
            onLogout: () {},
            onNavigateToFavourites: () {
              openedFavourites = true;
            },
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Tài khoản & Hỗ trợ'), findsOneWidget);
    expect(find.byKey(const ValueKey('account_editorial_activity_strip')), findsNothing);
    expect(find.byKey(const ValueKey('account_favourites_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_history_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_taste_preferences_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_edit_profile_link')), findsOneWidget);
    expect(find.text('Chỉnh sửa hồ sơ'), findsNothing);
    expect(find.byKey(const ValueKey('account_nutrition_profile_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_support_link')), findsOneWidget);
    expect(find.text('4'), findsOneWidget); // 3 quán + 1 món

    final favTile = find.byKey(const ValueKey('account_favourites_link'));
    await tester.ensureVisible(favTile);
    await tester.pumpAndSettle();
    await tester.tap(favTile);
    await tester.pumpAndSettle();

    expect(openedFavourites, isTrue);
  });
}
