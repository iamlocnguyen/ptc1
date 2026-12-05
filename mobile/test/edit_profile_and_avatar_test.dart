import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:image_picker/image_picker.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';

class _FakeApiService extends ApiService {
  UserProfile profile;
  int updateCallCount = 0;
  int uploadCallCount = 0;
  Map<String, dynamic>? lastUpdatePayload;
  Uint8List? lastUploadedBytes;
  String? lastUploadedFilename;
  bool shouldFailUpdate = false;

  _FakeApiService({required this.profile}) : super(client: MockClient((_) async => http.Response('{}', 200)));

  @override
  Future<UserProfile> getUserProfile(int userId) async => profile;

  @override
  Future<UserProfile> updateUserProfile(int userId, Map<String, dynamic> data) async {
    updateCallCount++;
    lastUpdatePayload = Map<String, dynamic>.from(data);
    if (shouldFailUpdate) {
      throw Exception('Server 500');
    }
    profile = UserProfile(
      id: profile.id,
      userId: userId,
      fullName: data.containsKey('full_name') ? data['full_name'] as String? : profile.fullName,
      phone: data.containsKey('phone') ? data['phone'] as String? : profile.phone,
      avatarUrl: data.containsKey('avatar_url') ? data['avatar_url'] as String? : profile.avatarUrl,
      heightCm: data.containsKey('height_cm') ? (data['height_cm'] as num?)?.toDouble() : profile.heightCm,
      weightKg: data.containsKey('weight_kg') ? (data['weight_kg'] as num?)?.toDouble() : profile.weightKg,
      gender: data.containsKey('gender') ? data['gender'] as String? : profile.gender,
      birthYear: data.containsKey('birth_year') ? data['birth_year'] as int? : profile.birthYear,
      isOnboarded: profile.isOnboarded,
    );
    return profile;
  }

  @override
  Future<UserProfile> uploadUserAvatar(
    int userId,
    Uint8List bytes, {
    required String filename,
    String? mimeType,
    String? token,
  }) async {
    uploadCallCount++;
    lastUploadedBytes = bytes;
    lastUploadedFilename = filename;
    profile = UserProfile(
      id: profile.id,
      userId: userId,
      fullName: profile.fullName,
      phone: profile.phone,
      avatarUrl: 'https://cdn.example.com/avatars/user_$userId.webp',
      heightCm: profile.heightCm,
      weightKg: profile.weightKg,
      gender: profile.gender,
      birthYear: profile.birthYear,
      isOnboarded: profile.isOnboarded,
    );
    return profile;
  }
}

class _FakeImagePicker extends ImagePicker {
  XFile? nextFile;
  PlatformException? nextException;

  @override
  Future<XFile?> pickImage({
    required ImageSource source,
    double? maxWidth,
    double? maxHeight,
    int? imageQuality,
    CameraDevice preferredCameraDevice = CameraDevice.rear,
    bool requestFullMetadata = true,
  }) async {
    if (nextException != null) {
      throw nextException!;
    }
    return nextFile;
  }
}

RoleLoginResponse _sampleUser() => RoleLoginResponse(
      role: 'user',
      id: 7,
      email: 'khach@ptc1.vn',
      fullName: 'Nguyễn Văn A',
      phone: '0912345678',
      sessionId: 'tok_test',
    );

UserProfile _sampleProfile() => UserProfile(
      id: 7,
      userId: 7,
      fullName: 'Nguyễn Văn A',
      phone: '0912345678',
      heightCm: 170,
      weightKg: 65,
      gender: 'male',
      birthYear: 1998,
      isOnboarded: true,
    );

void main() {
  setUp(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('ApiService.uploadUserAvatar (S1/S2 & Multipart)', () {
    test('Gửi multipart POST tới /users/{id}/avatar và parse UserProfile', () async {
      String? capturedMethod;
      String? capturedPath;
      String? capturedBody;

      final mockClient = MockClient((request) async {
        capturedMethod = request.method;
        capturedPath = request.url.path;
        capturedBody = utf8.decode(request.bodyBytes, allowMalformed: true);
        return http.Response.bytes(
          utf8.encode(
            jsonEncode({
              'id': 7,
              'user_id': 7,
              'full_name': 'Nguyễn Văn A',
              'avatar_url': 'https://cdn.example.com/u7.webp',
            }),
          ),
          200,
        );
      });

      final api = ApiService(client: mockClient);
      final bytes = Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0]);
      final res = await api.uploadUserAvatar(
        7,
        bytes,
        filename: 'photo.jpg',
        mimeType: 'image/jpeg',
        token: 'abc',
      );

      expect(capturedMethod, 'POST');
      expect(capturedPath, endsWith('/users/7/avatar'));
      expect(capturedBody, contains('name="file"'));
      expect(res.avatarUrl, 'https://cdn.example.com/u7.webp');
    });

    test('S1/S2: Từ chối file rỗng, > 10MB, hoặc sai định dạng mà không gọi HTTP', () async {
      int httpCalls = 0;
      final api = ApiService(
        client: MockClient((_) async {
          httpCalls++;
          return http.Response('{}', 200);
        }),
      );

      await expectLater(
        () => api.uploadUserAvatar(7, Uint8List(0), filename: 'a.jpg'),
        throwsException,
      );
      await expectLater(
        () => api.uploadUserAvatar(
          7,
          Uint8List(ApiService.maxAvatarBytes + 1),
          filename: 'big.jpg',
          mimeType: 'image/jpeg',
        ),
        throwsException,
      );
      await expectLater(
        () => api.uploadUserAvatar(
          7,
          Uint8List.fromList([1, 2, 3]),
          filename: 'doc.pdf',
          mimeType: 'application/pdf',
        ),
        throwsException,
      );

      expect(httpCalls, 0);
    });
  });

  group('EditProfileSheet & AccountScreen Widget Tests (S1-S5)', () {
    testWidgets('Happy path: Sửa thông tin cá nhân cập nhật UI và đồng bộ onUserUpdated', (tester) async {
      final api = _FakeApiService(profile: _sampleProfile());
      RoleLoginResponse? syncedUser;

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _sampleUser(),
            onLoginSuccess: (_) {},
            onUserUpdated: (u) => syncedUser = u,
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('account_edit_profile_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_edit_profile_link')));
      await tester.pumpAndSettle();

      await tester.enterText(find.byKey(const ValueKey('edit_profile_name_field')), 'Trần Minh B');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_phone_field')), '0987654321');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_height_field')), '172,5');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_weight_field')), '68.5');

      await tester.ensureVisible(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.tap(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.pumpAndSettle();

      expect(api.updateCallCount, 1);
      expect(api.lastUpdatePayload?['full_name'], 'Trần Minh B');
      expect(api.lastUpdatePayload?['phone'], '0987654321');
      expect(api.lastUpdatePayload?['height_cm'], 172.5);
      expect(api.lastUpdatePayload?['weight_kg'], 68.5);
      expect(syncedUser?.fullName, 'Trần Minh B');
      expect(find.text('Trần Minh B'), findsOneWidget);
    });

    testWidgets('S1/S2: Tên rỗng, SĐT sai, chiều cao/cân nặng/năm sinh ngoài biên không gọi API', (tester) async {
      final api = _FakeApiService(profile: _sampleProfile());

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _sampleUser(),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('account_edit_profile_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_edit_profile_link')));
      await tester.pumpAndSettle();

      await tester.enterText(find.byKey(const ValueKey('edit_profile_name_field')), '   ');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_phone_field')), 'abc');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_birth_year_field')), '1919');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_height_field')), '49.9');
      await tester.enterText(find.byKey(const ValueKey('edit_profile_weight_field')), '500.1');

      await tester.ensureVisible(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.tap(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.pumpAndSettle();

      expect(api.updateCallCount, 0);
      expect(find.text(tr('profile_full_name_err')), findsOneWidget);
      expect(find.text(tr('profile_phone_err')), findsOneWidget);
      expect(find.text(tr('profile_birth_year_err')), findsOneWidget);
      expect(find.text(tr('profile_height_err')), findsOneWidget);
      expect(find.text(tr('profile_weight_err')), findsOneWidget);
    });

    testWidgets('S5: API lỗi khi lưu thông tin -> hiện lỗi, không đồng bộ onUserUpdated', (tester) async {
      final api = _FakeApiService(profile: _sampleProfile())..shouldFailUpdate = true;
      RoleLoginResponse? syncedUser;

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _sampleUser(),
            onLoginSuccess: (_) {},
            onUserUpdated: (u) => syncedUser = u,
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('account_edit_profile_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_edit_profile_link')));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.tap(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.pumpAndSettle();

      expect(api.updateCallCount, 1);
      expect(syncedUser, isNull);
      expect(find.text(tr('profile_update_err')), findsOneWidget);
    });

    testWidgets('Avatar từ thiết bị: Happy path, hủy chọn (null) và từ chối quyền', (tester) async {
      final api = _FakeApiService(profile: _sampleProfile());
      final picker = _FakeImagePicker();
      RoleLoginResponse? syncedUser;

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _sampleUser(),
            imagePicker: picker,
            onLoginSuccess: (_) {},
            onUserUpdated: (u) => syncedUser = u,
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Mở bottom sheet sửa avatar
      await tester.tap(find.byKey(const ValueKey('account_editorial_monogram_avatar')));
      await tester.pumpAndSettle();

      // 1. User hủy chọn ảnh -> không gọi upload
      picker.nextFile = null;
      await tester.tap(find.byKey(const ValueKey('avatar_pick_gallery_btn')));
      await tester.pumpAndSettle();
      expect(api.uploadCallCount, 0);

      // 2. Quyền bị từ chối -> hiện thông báo lỗi quyền, không gọi upload
      picker.nextException = PlatformException(code: 'photo_access_denied');
      await tester.tap(find.byKey(const ValueKey('avatar_pick_gallery_btn')));
      await tester.pumpAndSettle();
      expect(api.uploadCallCount, 0);
      expect(find.text(tr('avatar_permission_denied')), findsOneWidget);

      // 3. Chọn ảnh hợp lệ -> upload thành công & đồng bộ onUserUpdated
      picker.nextException = null;
      picker.nextFile = XFile.fromData(
        Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0]),
        name: 'avatar.jpg',
        mimeType: 'image/jpeg',
      );
      await tester.tap(find.byKey(const ValueKey('avatar_pick_gallery_btn')));
      await tester.pumpAndSettle();

      expect(api.uploadCallCount, 1);
      expect(api.lastUploadedFilename, 'avatar.jpg');
      expect(syncedUser?.avatarUrl, 'https://cdn.example.com/avatars/user_7.webp');
    });

    testWidgets('S4: Guest (chưa đăng nhập) bấm sửa hồ sơ -> hiện yêu cầu đăng nhập, không mở form sửa', (tester) async {
      final api = _FakeApiService(profile: _sampleProfile());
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

      final editLink = find.byKey(const ValueKey('account_edit_profile_link'));
      expect(editLink, findsOneWidget);
      await tester.ensureVisible(editLink);
      await tester.pumpAndSettle();
      await tester.tap(editLink);
      await tester.pumpAndSettle();

      expect(find.text('Đăng nhập để sử dụng tính năng này'), findsOneWidget);
      expect(find.byType(TextField), findsNothing);
    });
  });
}
