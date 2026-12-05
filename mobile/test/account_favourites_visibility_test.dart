import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';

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

  testWidgets('Guest (chưa đăng nhập) hiển thị đầy đủ bố cục như đăng nhập và yêu cầu đăng nhập khi chạm tính năng cá nhân', (tester) async {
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
    expect(find.text('Mục tiêu'), findsOneWidget);
    expect(find.text('Dị ứng'), findsOneWidget);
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

  testWidgets('User đã đăng nhập mở Yêu thích qua Hoạt động của bạn và Cài đặt gọn 2 mục không trùng lặp', (tester) async {
    var openedFavourites = false;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: AccountScreen(
            api: _StubApiService(),
            currentUser: _sampleUser(),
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

    expect(find.text('Cài đặt'), findsOneWidget);
    expect(find.byKey(const ValueKey('account_editorial_activity_strip')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_activity_saved_restaurants')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_activity_saved_dishes')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_activity_history')), findsOneWidget);

    // Không lặp dòng Danh sách yêu thích / Lịch sử trong Cài đặt
    expect(find.byKey(const ValueKey('account_favourites_link')), findsNothing);
    expect(find.byKey(const ValueKey('account_history_link')), findsNothing);
    expect(find.text('Cá nhân hóa'), findsNothing);
    expect(find.text('Personalization'), findsNothing);
    expect(find.byKey(const ValueKey('account_edit_profile_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_nutrition_profile_link')), findsOneWidget);

    final favTile = find.byKey(const ValueKey('account_activity_saved_restaurants'));
    await tester.ensureVisible(favTile);
    await tester.pumpAndSettle();
    await tester.tap(favTile);
    await tester.pumpAndSettle();

    expect(openedFavourites, isTrue);
  });
}
