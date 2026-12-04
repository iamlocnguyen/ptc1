import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('isValidAvatarUrl (S1/S2)', () {
    test('chấp nhận URL http/https hợp lệ và chặn URL độc hại/sai biên', () {
      expect(isValidAvatarUrl('https://res.cloudinary.com/demo/a.webp'), isTrue);
      expect(isValidAvatarUrl('http://localhost:8001/uploads/avatars/u1.webp'), isTrue);

      // S1/S2 invalid cases
      expect(isValidAvatarUrl(null), isFalse);
      expect(isValidAvatarUrl(''), isFalse);
      expect(isValidAvatarUrl('   '), isFalse);
      expect(isValidAvatarUrl('javascript:alert(1)'), isFalse);
      expect(isValidAvatarUrl('JaVaScRiPt:alert(1)'), isFalse);
      expect(isValidAvatarUrl('data:image/png;base64,abc'), isFalse);
      expect(isValidAvatarUrl('file:///etc/passwd'), isFalse);
      expect(isValidAvatarUrl('ftp://example.com/a.png'), isFalse);
      expect(isValidAvatarUrl('https://good.com@evil.com/a.png'), isFalse);
      expect(isValidAvatarUrl('https://example.com/a b.png'), isFalse);
      expect(isValidAvatarUrl('https://example.com/${'a' * 1000}'), isFalse);
    });
  });

  group('Model serialization & backward compatibility', () {
    test('RoleLoginResponse parse avatar_url và tương thích payload cũ không có avatar_url', () {
      final legacy = RoleLoginResponse.fromJson({
        'role': 'user',
        'session_id': 'sid-1',
        'data': {'id': 1, 'email': 'u1@example.com', 'full_name': 'User 1'},
      });
      expect(legacy.avatarUrl, isNull);

      final withAvatar = RoleLoginResponse.fromJson({
        'role': 'user',
        'session_id': 'sid-2',
        'data': {
          'id': 2,
          'email': 'u2@example.com',
          'avatar_url': 'https://cdn.example.com/u2.webp',
        },
      });
      expect(withAvatar.avatarUrl, 'https://cdn.example.com/u2.webp');
      expect(withAvatar.toJson()['avatar_url'], 'https://cdn.example.com/u2.webp');

      final cleared = withAvatar.copyWith(clearAvatarUrl: true);
      expect(cleared.avatarUrl, isNull);
    });

    test('UserProfile parse avatar_url và toJson mặc định không ghi đè avatar_url', () {
      final profile = UserProfile.fromJson({
        'id': 3,
        'user_id': 3,
        'avatar_url': 'https://cdn.example.com/u3.webp',
        'height_cm': 170.0,
        'weight_kg': 60.0,
        'is_onboarded': true,
      });
      expect(profile.avatarUrl, 'https://cdn.example.com/u3.webp');
      expect(profile.toJson().containsKey('avatar_url'), isFalse);
    });
  });

  group('AccountScreen avatar rendering & editor', () {
    testWidgets('Fallback về UserAvatarArt khi avatar_url null hoặc scheme cấm', (tester) async {
      final mockClient = MockClient((req) async {
        return http.Response(
          '{"id":1,"user_id":1,"avatar_url":"javascript:alert(1)","is_onboarded":true}',
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final api = ApiService(client: mockClient);
      final user = RoleLoginResponse(
        role: 'user',
        id: 1,
        email: 'user@example.com',
        fullName: 'Test User',
        avatarUrl: 'javascript:alert(1)',
        sessionId: 'sess-1',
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

      // Cluster 6 (REQ-113 Editorial): Monogram avatar thay thế UserAvatarArt
      expect(find.byKey(const ValueKey('account_editorial_monogram_avatar')), findsOneWidget);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('Bấm avatar mở editor và chặn URL sai định dạng không gọi PUT API', (tester) async {
      int putCalls = 0;
      final mockClient = MockClient((req) async {
        if (req.method == 'PUT') {
          putCalls++;
          return http.Response(
            '{"id":1,"user_id":1,"avatar_url":"https://cdn.example.com/ok.webp","is_onboarded":true}',
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response(
          '{"id":1,"user_id":1,"avatar_url":null,"is_onboarded":true}',
          200,
          headers: {'content-type': 'application/json'},
        );
      });
      final api = ApiService(client: mockClient);
      final user = RoleLoginResponse(
        role: 'user',
        id: 1,
        email: 'user@example.com',
        fullName: 'Test User',
        sessionId: 'sess-1',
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

      await tester.tap(find.byKey(const ValueKey('account_editorial_monogram_avatar')));
      await tester.pumpAndSettle();

      expect(find.byType(TextField), findsOneWidget);

      // Nhập URL cấm javascript: → phải báo lỗi và không gọi PUT
      await tester.enterText(find.byType(TextField), 'javascript:alert(1)');
      await tester.tap(find.byType(FilledButton).last);
      await tester.pumpAndSettle();
      expect(putCalls, 0);
    });
  });
}
