import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';

class _StubApiService extends ApiService {
  @override
  Future<UserProfile> getUserProfile(int userId) async => UserProfile(
        id: 1,
        userId: userId,
        fullName: 'Thực Khách Test',
      );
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

  testWidgets('Guest (chưa đăng nhập) không hiển thị phần Cài đặt và các mục cài đặt', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: AccountScreen(
            api: _StubApiService(),
            currentUser: null,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Khách'), findsOneWidget);
    expect(find.text('Đăng nhập / Đăng ký'), findsOneWidget);

    expect(find.text('Cài đặt'), findsNothing);
    expect(find.text('Settings'), findsNothing);
    expect(find.text('Quyền vị trí'), findsNothing);
    expect(find.text('Ngôn ngữ'), findsNothing);
    expect(find.text('Chính sách bảo mật'), findsNothing);
    expect(find.text('Phiên bản ứng dụng'), findsNothing);
    expect(find.text('Danh sách yêu thích'), findsNothing);
    expect(find.text('Saved Favourites'), findsNothing);

    AppLanguage.instance.setLocale(const Locale('en'));
    await tester.pumpAndSettle();

    expect(find.text('Settings'), findsNothing);
    expect(find.text('Language'), findsNothing);
  });

  testWidgets('User đã đăng nhập thấy Danh sách yêu thích và mở được khi bấm', (tester) async {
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

    final favTile = find.text('Danh sách yêu thích');
    expect(find.text('Cài đặt'), findsOneWidget);
    expect(find.text('Ngôn ngữ'), findsOneWidget);
    expect(favTile, findsOneWidget);
    expect(find.text('Cá nhân hóa'), findsNothing);
    expect(find.text('Personalization'), findsNothing);
    expect(find.byKey(const ValueKey('account_edit_profile_link')), findsOneWidget);
    expect(find.byKey(const ValueKey('account_nutrition_profile_link')), findsOneWidget);

    await tester.ensureVisible(favTile);
    await tester.pumpAndSettle();
    await tester.tap(favTile);
    await tester.pumpAndSettle();

    expect(openedFavourites, isTrue);
  });
}
