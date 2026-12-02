import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/auth_form_modal.dart';
import 'package:mobile/widgets/edit_profile_sheet.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';

class _FakeUiTestApi extends ApiService {
  _FakeUiTestApi({this.profile});

  UserProfile? profile;
  bool failLogin = false;
  bool failCategories = false;
  bool failAllergens = false;
  bool failUpdateProfile = false;
  Completer<UserProfile>? updateCompleter;
  int loginCalls = 0;
  int registerCalls = 0;
  int updateProfileCalls = 0;
  Map<String, dynamic>? lastRegisterPayload;
  Map<String, dynamic>? lastUpdatePayload;

  @override
  Future<RoleLoginResponse> loginUser(String email, String password) async {
    loginCalls++;
    if (failLogin) {
      throw Exception('401 Incorrect email or password');
    }
    return RoleLoginResponse(
      role: 'user',
      id: 1,
      email: email,
      fullName: 'Nguyễn Văn A',
      sessionId: 'sess-1',
    );
  }

  @override
  Future<RoleLoginResponse> registerUser(
    String email,
    String password, [
    String? fullName,
    String? phone,
    String? confirmPassword,
  ]) async {
    registerCalls++;
    lastRegisterPayload = {
      'email': email,
      'full_name': fullName,
      'phone': phone,
    };
    return RoleLoginResponse(
      role: 'user',
      id: 2,
      email: email,
      fullName: fullName ?? 'User mới',
      sessionId: 'sess-2',
    );
  }

  @override
  Future<List<Category>> getAllCategories({
    bool isActiveOnly = true,
    bool forceRefresh = false,
  }) async {
    if (failCategories) throw Exception('Category API down');
    return [
      Category(id: 1, name: 'Phở, Bún & Món nước', displayOrder: 1, isActive: true),
      Category(id: 2, name: 'Cơm & Xôi', displayOrder: 2, isActive: true),
    ];
  }

  @override
  Future<List<String>> getAllergens({bool forceRefresh = false}) async {
    if (failAllergens) throw Exception('Allergen API down');
    return ['Hải sản', 'Đậu phộng', 'Sữa'];
  }

  @override
  Future<List<String>> getDishTags({bool forceRefresh = false}) async => ['#thanh_đạm'];

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    return profile ?? UserProfile(id: 1, userId: userId, fullName: 'Nguyễn Văn A');
  }

  @override
  Future<UserProfile> updateUserProfile(int userId, Map<String, dynamic> payload) async {
    updateProfileCalls++;
    lastUpdatePayload = Map<String, dynamic>.from(payload);
    if (updateCompleter != null) {
      return updateCompleter!.future;
    }
    if (failUpdateProfile) {
      throw Exception('Update profile failed');
    }
    return UserProfile(
      id: 1,
      userId: userId,
      fullName: (payload['full_name'] as String?) ?? 'Nguyễn Văn A',
      phone: payload['phone'] as String?,
      gender: payload['gender'] as String?,
      birthYear: payload['birth_year'] as int?,
      heightCm: (payload['height_cm'] as num?)?.toDouble(),
      weightKg: (payload['weight_kg'] as num?)?.toDouble(),
      isOnboarded: (payload['complete_onboarding'] as bool?) ?? true,
    );
  }
}

void _setPhoneViewport(
  WidgetTester tester, {
  double width = 360,
  double height = 640,
  double keyboardBottom = 0,
}) {
  final dpr = tester.view.devicePixelRatio;
  tester.view.physicalSize = Size(width * dpr, height * dpr);
  tester.view.viewInsets = FakeViewPadding(bottom: keyboardBottom * dpr);
  addTearDown(() {
    tester.view.resetPhysicalSize();
    tester.view.resetViewInsets();
  });
}

Widget _wrapApp(Widget child, {double textScale = 1.0}) {
  return MaterialApp(
    builder: (context, widget) => MediaQuery(
      data: MediaQuery.of(context).copyWith(
        textScaler: TextScaler.linear(textScale),
      ),
      child: widget!,
    ),
    home: Scaffold(body: child),
  );
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('AuthFormModal — Quên mật khẩu & Editorial UI (REQ-101)', () {
    testWidgets('Happy path: Quên mật khẩu? nằm dưới ô mật khẩu đối diện Ghi nhớ, >= 44px & không màu Teal cũ', (tester) async {
      _setPhoneViewport(tester);
      final api = _FakeUiTestApi();

      await tester.pumpWidget(_wrapApp(AuthFormModal(api: api, onSuccess: (_) {}), textScale: 1.3));
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);

      final pwdLabelRect = tester.getRect(find.text(tr('label_password')));
      final pwdFieldRect = tester.getRect(find.byType(TextField).at(1));
      final rememberRect = tester.getRect(find.text(tr('remember_login')));
      final forgotFinder = find.byKey(const ValueKey('auth_forgot_password_btn'));
      final forgotRect = tester.getRect(forgotFinder);
      final forgotSize = tester.getSize(forgotFinder);

      // Nằm dưới ô mật khẩu và dưới nhãn Mật khẩu, cùng hàng bên phải Ghi nhớ đăng nhập
      expect(forgotRect.top, greaterThanOrEqualTo(pwdFieldRect.bottom));
      expect(forgotRect.top, greaterThan(pwdLabelRect.bottom));
      expect(forgotRect.left, greaterThan(rememberRect.right));
      expect(forgotSize.width, greaterThanOrEqualTo(44));
      expect(forgotSize.height, greaterThanOrEqualTo(44));

      // Không còn màu xanh Teal / xám-xanh cũ 0xFF0D9488, 0xFFF8FAF8, 0xFF064E3B
      const legacyColors = {0xFF0D9488, 0xFFF8FAF8, 0xFF064E3B};
      for (final widget in tester.allWidgets) {
        if (widget is Container && widget.decoration is BoxDecoration) {
          final dec = widget.decoration as BoxDecoration;
          if (dec.color != null) {
            expect(legacyColors.contains(dec.color!.toARGB32()), isFalse);
          }
        }
        if (widget is Text && widget.style?.color != null) {
          expect(legacyColors.contains(widget.style!.color!.toARGB32()), isFalse);
        }
      }
    });

    testWidgets('Dialog Quên mật khẩu copy email vào Clipboard & S10 nút Đóng không ghi Clipboard', (tester) async {
      _setPhoneViewport(tester);
      final api = _FakeUiTestApi();
      final clipboardWrites = <String>[];

      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        (call) async {
          if (call.method == 'Clipboard.setData') {
            final args = call.arguments as Map<dynamic, dynamic>;
            clipboardWrites.add('${args['text']}');
          }
          return null;
        },
      );
      addTearDown(() {
        tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, null);
      });

      await tester.pumpWidget(_wrapApp(AuthFormModal(api: api, onSuccess: (_) {})));
      await tester.pumpAndSettle();

      // Mở dialog rồi bấm Đóng -> S10 không ghi clipboard
      await tester.tap(find.byKey(const ValueKey('auth_forgot_password_btn')));
      await tester.pumpAndSettle();
      expect(find.text('hotro@ptc1.vn'), findsOneWidget);
      await tester.tap(find.text(tr('close')).last);
      await tester.pumpAndSettle();
      expect(clipboardWrites, isEmpty);

      // Mở lại rồi bấm sao chép -> ghi đúng hotro@ptc1.vn và hiện SnackBar
      await tester.tap(find.byKey(const ValueKey('auth_forgot_password_btn')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('forgot_pwd_copy_email_btn')));
      await tester.pumpAndSettle();
      expect(clipboardWrites, ['hotro@ptc1.vn']);
      expect(find.text(tr('email_copied')), findsOneWidget);
    });

    testWidgets('S1 + S3 + S4 + S6: Rỗng, XSS email, lỗi đăng nhập 401 & chuyển tab xóa lỗi cũ', (tester) async {
      _setPhoneViewport(tester);
      final api = _FakeUiTestApi()..failLogin = true;
      var successCalled = false;

      await tester.pumpWidget(_wrapApp(AuthFormModal(api: api, onSuccess: (_) => successCalled = true)));
      await tester.pumpAndSettle();

      // S1: Submit rỗng
      await tester.tap(find.widgetWithText(FilledButton, tr('btn_submit_login')));
      await tester.pumpAndSettle();
      expect(find.text(tr('err_email_empty')), findsOneWidget);
      expect(find.text(tr('err_pwd_empty')), findsOneWidget);
      expect(api.loginCalls, 0);

      // S3: Nhập XSS payload vào email
      await tester.enterText(find.byType(TextField).at(0), '<script>alert(1)</script>');
      await tester.enterText(find.byType(TextField).at(1), 'Abc12345');
      await tester.tap(find.widgetWithText(FilledButton, tr('btn_submit_login')));
      await tester.pumpAndSettle();
      expect(find.text(tr('err_email_invalid')), findsOneWidget);
      expect(api.loginCalls, 0);

      // S4: Sai mật khẩu -> báo lỗi thân thiện, không gọi onSuccess
      await tester.enterText(find.byType(TextField).at(0), 'user@ptc1.vn');
      await tester.enterText(find.byType(TextField).at(1), 'wrongpass');
      await tester.tap(find.widgetWithText(FilledButton, tr('btn_submit_login')));
      await tester.pumpAndSettle();
      expect(api.loginCalls, 1);
      expect(successCalled, isFalse);
      expect(find.textContaining(tr('err_login_credentials')), findsOneWidget);

      // S6: Chuyển sang tab Đăng ký -> xóa sạch thông báo lỗi cũ
      await tester.tap(find.text(tr('tab_btn_register')));
      await tester.pumpAndSettle();
      expect(find.textContaining(tr('err_login_credentials')), findsNothing);
      expect(find.byKey(const ValueKey('auth_forgot_password_btn')), findsNothing);
    });
  });

  group('OnboardingSurveyDialog — Editorial Stepper, BMI Preview & S1-S10', () {
    testWidgets('Happy path: 360x640 scale 1.3 không overflow, nút Tiếp tục 1->2->3, BMI live & chip dị ứng Editorial', (tester) async {
      _setPhoneViewport(tester);
      final api = _FakeUiTestApi();
      var completed = false;

      await tester.pumpWidget(
        _wrapApp(
          OnboardingSurveyDialog(
            api: api,
            userId: 1,
            onCompleted: () => completed = true,
          ),
          textScale: 1.3,
        ),
      );
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      final dialog = tester.widget<Dialog>(find.byType(Dialog));
      expect(dialog.backgroundColor, kScaffoldBg);
      expect(find.byKey(const ValueKey('onboarding_save_btn')), findsOneWidget);
      expect(find.byKey(const ValueKey('onboarding_next_step_btn')), findsOneWidget);

      // Bước 1 -> Bước 2 bằng nút Tiếp tục
      await tester.tap(find.byKey(const ValueKey('onboarding_next_step_btn')));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      // Giữ nguyên TextField.at(0) là ô chiều cao & có đơn vị cm/kg
      final heightField = tester.widget<TextField>(find.byType(TextField).at(0));
      expect(heightField.decoration?.suffixText, 'cm');
      final weightField = tester.widget<TextField>(find.byType(TextField).at(1));
      expect(weightField.decoration?.suffixText, 'kg');

      // Live BMI preview (chuỗi gộp giữ find.text('Bình thường') == 1)
      await tester.enterText(find.byType(TextField).at(0), '170');
      await tester.enterText(find.byType(TextField).at(1), '65');
      await tester.pump();
      expect(find.text('BMI 22.5 · Bình thường'), findsOneWidget);

      await tester.drag(find.byType(ListView).first, const Offset(0, -240));
      await tester.pumpAndSettle();
      expect(find.text('Bình thường'), findsOneWidget);

      await tester.drag(find.byType(ListView).first, const Offset(0, 240));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).at(1), '90');
      await tester.pump();
      expect(find.text('BMI 31.1 · Béo phì'), findsOneWidget);

      // Bước 2 -> Bước 3 bằng nút Tiếp tục (ẩn nút Tiếp tục ở Bước 3)
      await tester.tap(find.byKey(const ValueKey('onboarding_next_step_btn')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('onboarding_next_step_btn')), findsNothing);
      expect(find.text('3 / 3'), findsOneWidget);

      // Chọn chip dị ứng đổi màu sang kPrimary (cuộn lên nếu đang bị che bởi footer trên màn nhỏ)
      await tester.ensureVisible(find.text('Hải sản'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Hải sản'));
      await tester.pumpAndSettle();
      final chipBox = tester.widget<AnimatedContainer>(
        find.ancestor(of: find.text('Hải sản'), matching: find.byType(AnimatedContainer)).first,
      );
      expect((chipBox.decoration as BoxDecoration).color, kPrimary);

      await tester.tap(find.byKey(const ValueKey('onboarding_save_btn')));
      await tester.pumpAndSettle();
      expect(api.updateProfileCalls, 1);
      expect(completed, isTrue);
      // S5: payload không tự gán role/is_admin
      expect(api.lastUpdatePayload?.containsKey('role'), isFalse);
      expect(api.lastUpdatePayload?.containsKey('is_admin'), isFalse);
    });

    testWidgets('S2 + S7 + S8 + S9 + S10: Nhập biên/sai BMI không NaN, bàn phím không overflow, double-tap chỉ gọi 1 API, Để sau không lưu', (tester) async {
      _setPhoneViewport(tester);
      final completer = Completer<UserProfile>();
      final api = _FakeUiTestApi()
        ..failCategories = true
        ..failAllergens = true
        ..updateCompleter = completer;
      var completed = false;

      await tester.pumpWidget(
        _wrapApp(
          Builder(
            builder: (ctx) => ElevatedButton(
              onPressed: () => showDialog<void>(
                context: ctx,
                builder: (_) => OnboardingSurveyDialog(
                  api: api,
                  userId: 10,
                  onCompleted: () => completed = true,
                ),
              ),
              child: const Text('Mở khảo sát'),
            ),
          ),
        ),
      );
      await tester.tap(find.text('Mở khảo sát'));
      await tester.pumpAndSettle();

      // S8: API danh mục lỗi vẫn render fallback
      expect(find.text('Phở, Bún & Món nước'), findsOneWidget);

      // S10: Bấm Để sau khi chưa sửa gì -> đóng thẳng qua Navigator, không gọi updateUserProfile
      await tester.tap(find.text(tr('maybe_later')));
      await tester.pumpAndSettle();
      expect(find.byType(OnboardingSurveyDialog), findsNothing);
      expect(api.updateProfileCalls, 0);
      expect(completed, isFalse);

      // Mở lại để test S2, S9 & S7
      await tester.tap(find.text('Mở khảo sát'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('2. Thể Chất'));
      await tester.pumpAndSettle();

      // S9: Mở bàn phím ảo (viewInsets.bottom = 260) không gây RenderFlex overflow
      _setPhoneViewport(tester, width: 360, height: 640, keyboardBottom: 260);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      _setPhoneViewport(tester, width: 360, height: 640);
      await tester.pumpAndSettle();

      // S2: Nhập chiều cao 0 / âm -> BMI preview hiển thị empty hint an toàn, không NaN/Infinity
      await tester.enterText(find.byType(TextField).at(0), '0');
      await tester.enterText(find.byType(TextField).at(1), '-5');
      await tester.pump();
      expect(find.text(tr('bmi_preview_empty')), findsOneWidget);
      expect(find.textContaining('NaN'), findsNothing);
      expect(find.textContaining('Infinity'), findsNothing);

      await tester.tap(find.byKey(const ValueKey('onboarding_save_btn')));
      await tester.pumpAndSettle();
      expect(api.updateProfileCalls, 0);
      expect(find.text(tr('msg_height_err')), findsOneWidget);

      // Sửa lại hợp lệ rồi test S7 double-tap
      await tester.enterText(find.byType(TextField).at(0), '168');
      await tester.enterText(find.byType(TextField).at(1), '60');
      await tester.pump();

      await tester.tap(find.byKey(const ValueKey('onboarding_save_btn')));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('onboarding_save_btn')));
      await tester.pump();
      expect(api.updateProfileCalls, 1);

      completer.complete(UserProfile(id: 1, userId: 10, isOnboarded: true));
      await tester.pumpAndSettle();
      expect(completed, isTrue);
    });
  });

  group('EditProfileSheet — Card Grouping, Header X, PopScope & Keyboard (REQ-101)', () {
    RoleLoginResponse sampleUser() => RoleLoginResponse(
          role: 'user',
          id: 7,
          email: 'khach@ptc1.vn',
          fullName: 'Trần Minh A',
          phone: '0912345678',
          sessionId: 's-7',
        );

    UserProfile sampleProfile() => UserProfile(
          id: 1,
          userId: 7,
          fullName: 'Trần Minh A',
          phone: '0912345678',
          gender: 'male',
          birthYear: 2000,
          heightCm: 170,
          weightKg: 65,
          isOnboarded: true,
        );

    testWidgets('Happy path + S6 + S9: Hiển thị 2 nhóm card, BMI preview, PopScope khi bấm X & không overflow khi mở bàn phím', (tester) async {
      _setPhoneViewport(tester, width: 360, height: 640);
      final api = _FakeUiTestApi(profile: sampleProfile());

      await tester.pumpWidget(
        _wrapApp(
          Builder(
            builder: (ctx) => ElevatedButton(
              onPressed: () => EditProfileSheet.show(
                ctx,
                api: api,
                user: sampleUser(),
                initialProfile: sampleProfile(),
              ),
              child: const Text('OpenProfile'),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('OpenProfile'));
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(find.text(tr('profile_section_personal')), findsOneWidget);
      expect(find.text(tr('profile_section_body')), findsOneWidget);
      expect(find.text('BMI 22.5 · Bình thường'), findsOneWidget);
      expect(find.byKey(const ValueKey('edit_profile_close_btn')), findsOneWidget);

      // S6: Chưa sửa gì bấm X -> đóng ngay không hỏi
      await tester.tap(find.byKey(const ValueKey('edit_profile_close_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(EditProfileSheet), findsNothing);

      // Mở lại, sửa tên -> dirty -> bấm X hiện xác nhận bỏ thay đổi
      await tester.tap(find.text('OpenProfile'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('edit_profile_name_field')), 'Tên Đã Sửa');
      await tester.pump();

      await tester.tap(find.byKey(const ValueKey('edit_profile_close_btn')));
      await tester.pumpAndSettle();
      expect(find.text(tr('discard_changes_title')), findsOneWidget);

      // Chọn Tiếp tục sửa -> giữ nguyên tên đang nhập
      await tester.tap(find.text(tr('keep_editing')));
      await tester.pumpAndSettle();
      expect(find.byType(EditProfileSheet), findsOneWidget);
      expect(find.text('Tên Đã Sửa'), findsOneWidget);

      // Sửa lại về giá trị ban đầu -> không còn dirty -> bấm X đóng thẳng
      await tester.enterText(find.byKey(const ValueKey('edit_profile_name_field')), 'Trần Minh A');
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('edit_profile_close_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(EditProfileSheet), findsNothing);

      // S9: Mở lại với bàn phím 280px -> không overflow, nút Lưu vẫn nằm trong khung hình
      await tester.tap(find.text('OpenProfile'));
      await tester.pumpAndSettle();
      final dpr = tester.view.devicePixelRatio;
      tester.view.viewInsets = FakeViewPadding(bottom: 280 * dpr);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      final saveRect = tester.getRect(find.byKey(const ValueKey('edit_profile_save_btn')));
      expect(saveRect.bottom, lessThanOrEqualTo(640 - 280 + 1));
    });

    testWidgets('S1 + S7 + S8: Tên khoảng trắng không gọi API, double-tap Lưu chỉ gọi 1 lần, API lỗi giữ nguyên sheet', (tester) async {
      _setPhoneViewport(tester);
      final completer = Completer<UserProfile>();
      final api = _FakeUiTestApi(profile: sampleProfile())..updateCompleter = completer;

      await tester.pumpWidget(
        _wrapApp(
          EditProfileSheet(
            api: api,
            user: sampleUser(),
            initialProfile: sampleProfile(),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // S1: Tên toàn khoảng trắng -> báo lỗi, không gọi API
      await tester.enterText(find.byKey(const ValueKey('edit_profile_name_field')), '   ');
      await tester.tap(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.pumpAndSettle();
      expect(find.text(tr('profile_full_name_err')), findsOneWidget);
      expect(api.updateProfileCalls, 0);

      // Khôi phục tên hợp lệ và double-tap Lưu (S7)
      await tester.enterText(find.byKey(const ValueKey('edit_profile_name_field')), 'Trần Minh B');
      await tester.tap(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('edit_profile_save_btn')));
      await tester.pump();
      expect(api.updateProfileCalls, 1);

      // S8: Hoàn thành bằng lỗi -> hiện thông báo lỗi và giữ sheet
      completer.completeError(Exception('500 Server Error'));
      await tester.pumpAndSettle();
      expect(find.text(tr('profile_update_err')), findsOneWidget);
      expect(find.byType(EditProfileSheet), findsOneWidget);
    });
  });

  group('AccountScreen — Guest bỏ chữ Cần đăng nhập, chạm mới thông báo', () {
    testWidgets('Happy path + S1/S6/S10: Khách không thấy chữ Cần đăng nhập, chạm Bento & Cài đặt mới hiện SnackBar', (tester) async {
      _setPhoneViewport(tester);
      final api = _FakeUiTestApi();
      var openedFavourites = false;

      await tester.pumpWidget(
        _wrapApp(
          AccountScreen(
            api: api,
            currentUser: null,
            onLoginSuccess: (_) {},
            onLogout: () {},
            onNavigateToFavourites: () => openedFavourites = true,
          ),
          textScale: 1.3,
        ),
      );
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(find.text('Cần đăng nhập'), findsNothing);
      expect(find.text('Login required'), findsNothing);
      expect(find.text('Đăng nhập để sử dụng tính năng này'), findsNothing);

      // Chạm thẻ Bento -> hiện thông báo yêu cầu đăng nhập
      await tester.tap(find.text('Chỉ số BMI'));
      await tester.pumpAndSettle();
      expect(find.text('Đăng nhập để sử dụng tính năng này'), findsOneWidget);
      expect(find.text('Đăng nhập'), findsOneWidget);

      // Chạm từng dòng cài đặt cá nhân -> đều bật thông báo mới, không điều hướng & không mở form
      for (final keyName in const [
        'account_edit_profile_link',
        'account_nutrition_profile_link',
        'account_favourites_link',
        'account_history_link',
      ]) {
        ScaffoldMessenger.of(
          tester.element(find.byType(AccountScreen)),
        ).clearSnackBars();
        await tester.pumpAndSettle();

        final target = find.byKey(ValueKey(keyName));
        await tester.ensureVisible(target);
        await tester.pumpAndSettle();
        await tester.tap(target);
        await tester.pumpAndSettle();
        expect(find.text('Đăng nhập để sử dụng tính năng này'), findsOneWidget);
        expect(openedFavourites, isFalse);
      }

      // Chạm nút Đăng nhập trên SnackBar -> mở AuthFormModal
      await tester.tap(find.text('Đăng nhập').last);
      await tester.pumpAndSettle();
      expect(find.byType(AuthFormModal), findsOneWidget);
    });

    testWidgets('S6 control: Người dùng đã đăng nhập vẫn giữ trạng thái Bento & Đã thiết lập', (tester) async {
      _setPhoneViewport(tester);
      final profile = UserProfile(
        id: 1,
        userId: 7,
        fullName: 'Trần Minh A',
        gender: 'male',
        birthYear: 2000,
        heightCm: 170,
        weightKg: 65,
        targetGoal: 'maintain',
        isOnboarded: true,
      );
      final api = _FakeUiTestApi(profile: profile);
      final user = RoleLoginResponse(
        role: 'user',
        id: 7,
        email: 'khach@ptc1.vn',
        fullName: 'Trần Minh A',
        sessionId: 's-7',
      );

      await tester.pumpWidget(
        _wrapApp(
          AccountScreen(
            api: api,
            currentUser: user,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Cần đăng nhập'), findsNothing);
      expect(find.text('Bình thường'), findsOneWidget);
      expect(find.text('Đã thiết lập'), findsOneWidget);
    });
  });
}
