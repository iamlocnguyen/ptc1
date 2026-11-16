import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/widgets/app_header.dart';
import 'package:mobile/widgets/app_top_bar.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MockFavAccApiService extends ApiService {
  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async => [];

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    return UserProfile(
      id: 1,
      userId: userId,
      heightCm: 170,
      weightKg: 65,
      dietaryPreferences: const ['Bình thường'],
    );
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
  });

  testWidgets('FavouritesScreen không còn chứa AppTopBar / AppHeader và không hiển thị MapFood trên đầu', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockFavAccApiService();
    final user = RoleLoginResponse(
      role: 'user',
      id: 1,
      email: 'test@ptc1.vn',
      fullName: 'Nguyen Van A',
      sessionId: 'sess-1',
      accessToken: 'token-1',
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

    // Xác nhận không còn AppTopBar hoặc AppHeader
    expect(find.byType(AppTopBar), findsNothing);
    expect(find.byType(AppHeader), findsNothing);
    // Xác nhận không còn chữ 'MapFood' trên AppTopBar
    expect(find.text('MapFood'), findsNothing);
    // Xác nhận tiêu đề chính 'Yêu thích' vẫn hiển thị ở nội dung trang
    expect(find.text('Yêu thích'), findsWidgets);
  });

  testWidgets('AccountScreen (Đã đăng nhập) không còn chứa AppTopBar / AppHeader và không hiển thị MapFood trên đầu', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockFavAccApiService();
    final user = RoleLoginResponse(
      role: 'user',
      id: 1,
      email: 'test@ptc1.vn',
      fullName: 'Nguyen Van A',
      sessionId: 'sess-1',
      accessToken: 'token-1',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: AccountScreen(
          api: api,
          currentUser: user,
          onLoginSuccess: (_) {},
          onLogout: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Xác nhận không còn AppTopBar hoặc AppHeader
    expect(find.byType(AppTopBar), findsNothing);
    expect(find.byType(AppHeader), findsNothing);
    // Xác nhận tiêu đề chính của thành viên vẫn hiển thị
    expect(find.text('Tài khoản thực khách'), findsOneWidget);
  });

  testWidgets('AccountScreen (Khách vãng lai) không có AppTopBar / AppHeader', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockFavAccApiService();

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

    // Xác nhận không còn AppTopBar hoặc AppHeader
    expect(find.byType(AppTopBar), findsNothing);
    expect(find.byType(AppHeader), findsNothing);
  });
}
