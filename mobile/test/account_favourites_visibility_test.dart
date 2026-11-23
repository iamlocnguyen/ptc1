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

  testWidgets('Guest (chưa đăng nhập) không thấy Danh sách yêu thích nhưng vẫn có chọn Tiếng Việt / English', (tester) async {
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

    expect(find.text('Danh sách yêu thích'), findsNothing);
    expect(find.text('Saved Favourites'), findsNothing);

    await tester.drag(find.byType(ListView), const Offset(0, -300));
    await tester.pumpAndSettle();

    expect(find.text('Ngôn ngữ'), findsOneWidget);
    await tester.tap(find.text('Ngôn ngữ'));
    await tester.pumpAndSettle();

    expect(find.text('Tiếng Việt'), findsWidgets);
    expect(find.text('English'), findsOneWidget);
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
    expect(favTile, findsOneWidget);

    await tester.ensureVisible(favTile);
    await tester.pumpAndSettle();
    await tester.tap(favTile);
    await tester.pumpAndSettle();

    expect(openedFavourites, isTrue);
  });
}
