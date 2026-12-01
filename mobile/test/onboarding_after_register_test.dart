import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/shell/main_shell.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';

class _FakeOnboardingApi extends ApiService {
  _FakeOnboardingApi();

  bool failCategories = false;
  bool registerCalled = false;
  Completer<UserProfile>? saveCompleter;
  int updateProfileCallCount = 0;
  Map<String, dynamic>? lastSavedPayload;

  @override
  Future<RoleLoginResponse> registerUser(
    String email,
    String password, [
    String? fullName,
    String? phone,
    String? confirmPassword,
  ]) async {
    registerCalled = true;
    return RoleLoginResponse(
      role: 'user',
      id: 99,
      email: email,
      fullName: fullName ?? 'Người dùng mới',
      sessionId: 'reg-session-99',
    );
  }

  @override
  Future<RoleLoginResponse> loginUser(String email, String password) async {
    return RoleLoginResponse(
      role: 'user',
      id: 50,
      email: email,
      fullName: 'Người dùng cũ',
      sessionId: 'login-session-50',
    );
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    return UserProfile(
      id: 1,
      userId: userId,
      fullName: 'Người dùng $userId',
      isOnboarded: false,
    );
  }

  @override
  Future<UserProfile> updateUserProfile(int userId, Map<String, dynamic> payload) async {
    updateProfileCallCount++;
    lastSavedPayload = Map<String, dynamic>.from(payload);
    if (saveCompleter != null) {
      return saveCompleter!.future;
    }
    return UserProfile(
      id: 1,
      userId: userId,
      fullName: 'Người dùng $userId',
      favoriteCategoryIds: (payload['favorite_category_ids'] as List<dynamic>? ?? [])
          .map((e) => (e as num).toInt())
          .toList(),
      isOnboarded: true,
    );
  }

  @override
  Future<List<Category>> getAllCategories({
    bool isActiveOnly = true,
    bool forceRefresh = false,
  }) async {
    if (failCategories) {
      throw Exception('Network error');
    }
    return [
      Category(id: 1, name: 'Phở, Bún & Món nước', displayOrder: 1, isActive: true),
      Category(id: 2, name: 'Cơm & Xôi', displayOrder: 2, isActive: true),
      Category(id: 5, name: 'Lẩu & Nướng', displayOrder: 5, isActive: true),
    ];
  }

  @override
  Future<List<String>> getAllergens({bool forceRefresh = false}) async =>
      ['Hải sản', 'Đậu phộng'];

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async =>
      const [];

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async =>
      const [];

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async =>
      const [];

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    throw Exception('Weather unavailable in test');
  }

  @override
  Future<CuratedHubResponse?> getCuratedHub({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async =>
      null;
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  testWidgets(
      'Đăng ký xong tự đăng nhập và tự mở OnboardingSurveyDialog để tick opinion thể loại',
      (WidgetTester tester) async {
    final api = _FakeOnboardingApi();

    await tester.pumpWidget(
      MaterialApp(
        home: MainShell(apiService: api, initialIndex: 3),
      ),
    );
    await tester.pumpAndSettle();

    // Mở modal đăng nhập/đăng ký từ AccountScreen
    await tester.tap(find.text(tr('btn_login_register')));
    await tester.pumpAndSettle();

    // Chuyển sang tab Đăng ký
    await tester.tap(find.text(tr('tab_btn_register')));
    await tester.pumpAndSettle();

    // Điền form đăng ký hợp lệ
    final textFields = find.byType(TextField);
    await tester.enterText(textFields.at(0), 'Nguyễn Văn Mới');
    await tester.enterText(textFields.at(1), 'newuser@ptc1.vn');
    await tester.enterText(textFields.at(2), '0987654321');
    await tester.enterText(textFields.at(3), 'Abc12345!');
    await tester.enterText(textFields.at(4), 'Abc12345!');
    await tester.pump();

    // Bấm Đăng ký ngay
    final registerBtn = find.widgetWithText(FilledButton, tr('btn_submit_register'));
    await tester.ensureVisible(registerBtn);
    await tester.tap(registerBtn);
    await tester.pumpAndSettle();

    expect(api.registerCalled, isTrue);
    // Kỳ vọng: OnboardingSurveyDialog tự động mở ngay sau khi đăng ký
    expect(find.byType(OnboardingSurveyDialog), findsOneWidget);
    // Không còn tick mặc định {4, 5}
    expect(find.text('Chưa chọn thể loại nào'), findsOneWidget);

    // Chọn thể loại Phở, Bún & Món nước (id=1)
    await tester.tap(find.text('Phở, Bún & Món nước'));
    await tester.pumpAndSettle();
    expect(find.text('Đã chọn 1 thể loại'), findsOneWidget);

    // Bấm Lưu & Hoàn tất
    await tester.tap(find.text(tr('btn_save_complete')));
    await tester.pumpAndSettle();

    expect(api.updateProfileCallCount, 1);
    expect(api.lastSavedPayload?['favorite_category_ids'], [1]);
    expect(find.byType(OnboardingSurveyDialog), findsNothing);
  });

  testWidgets('Đăng nhập thường KHÔNG tự mở OnboardingSurveyDialog',
      (WidgetTester tester) async {
    final api = _FakeOnboardingApi();

    await tester.pumpWidget(
      MaterialApp(
        home: MainShell(apiService: api, initialIndex: 3),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text(tr('btn_login_register')));
    await tester.pumpAndSettle();

    final textFields = find.byType(TextField);
    await tester.enterText(textFields.at(0), 'olduser@ptc1.vn');
    await tester.enterText(textFields.at(1), 'Abc12345!');
    await tester.pump();

    final loginBtn = find.widgetWithText(FilledButton, tr('btn_submit_login'));
    await tester.ensureVisible(loginBtn);
    await tester.tap(loginBtn);
    await tester.pumpAndSettle();

    expect(find.byType(OnboardingSurveyDialog), findsNothing);
  });

  testWidgets(
      'S1 + S5 + S10: Dialog dùng màu mới, không tick sẵn, fallback khi API lỗi & chống double-tap Lưu',
      (WidgetTester tester) async {
    final api = _FakeOnboardingApi()
      ..failCategories = true
      ..saveCompleter = Completer<UserProfile>();

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: OnboardingSurveyDialog(
            api: api,
            userId: 10,
            onCompleted: () {},
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Kiểm tra vibe màu mới kScaffoldBg trên Dialog
    final dialog = tester.widget<Dialog>(find.byType(Dialog));
    expect(dialog.backgroundColor, kScaffoldBg);

    // S10: Khi getAllCategories lỗi vẫn fallback danh mục mặc định và chưa chọn gì
    expect(find.text('Chưa chọn thể loại nào'), findsOneWidget);
    expect(find.text('Phở, Bún & Món nước'), findsOneWidget);

    // S5: Double-tap nút Lưu khi đang chờ API chỉ gửi 1 request
    final saveBtn = find.text(tr('btn_save_complete'));
    await tester.tap(saveBtn);
    await tester.pump();
    await tester.tap(find.byType(CircularProgressIndicator));
    await tester.pump();

    expect(api.updateProfileCallCount, 1);
    expect(api.lastSavedPayload?['favorite_category_ids'], isEmpty);
    expect(api.lastSavedPayload?['allergies'], isEmpty);

    api.saveCompleter!.complete(
      UserProfile(id: 1, userId: 10, isOnboarded: true),
    );
    await tester.pumpAndSettle();
  });

  testWidgets('Đóng OnboardingSurveyDialog khi đã sửa sẽ hỏi xác nhận bỏ thay đổi',
      (WidgetTester tester) async {
    final api = _FakeOnboardingApi();

    await tester.pumpWidget(
      MaterialApp(
        home: MainShell(apiService: api, initialIndex: 3),
      ),
    );
    await tester.pumpAndSettle();

    // Đăng ký để mở OnboardingSurveyDialog
    await tester.tap(find.text(tr('btn_login_register')));
    await tester.pumpAndSettle();
    await tester.tap(find.text(tr('tab_btn_register')));
    await tester.pumpAndSettle();
    final textFields = find.byType(TextField);
    await tester.enterText(textFields.at(0), 'Test User');
    await tester.enterText(textFields.at(1), 'dirty@ptc1.vn');
    await tester.enterText(textFields.at(2), '0987654321');
    await tester.enterText(textFields.at(3), 'Abc12345!');
    await tester.enterText(textFields.at(4), 'Abc12345!');
    await tester.pump();
    final registerBtn = find.widgetWithText(FilledButton, tr('btn_submit_register'));
    await tester.ensureVisible(registerBtn);
    await tester.tap(registerBtn);
    await tester.pumpAndSettle();

    expect(find.byType(OnboardingSurveyDialog), findsOneWidget);

    // Chọn 1 thể loại -> form trở thành dirty
    await tester.tap(find.text('Phở, Bún & Món nước'));
    await tester.pumpAndSettle();

    // Bấm "Để sau" -> phải hiện dialog xác nhận bỏ thay đổi
    await tester.tap(find.text(tr('maybe_later')));
    await tester.pumpAndSettle();
    expect(find.text(tr('discard_changes_title')), findsOneWidget);

    // Chọn "Tiếp tục sửa" -> giữ nguyên OnboardingSurveyDialog
    await tester.tap(find.text(tr('keep_editing')));
    await tester.pumpAndSettle();
    expect(find.byType(OnboardingSurveyDialog), findsOneWidget);
    expect(find.text('Đã chọn 1 thể loại'), findsOneWidget);

    // Bấm "Để sau" lần nữa rồi chọn "Bỏ thay đổi" -> đóng dialog
    await tester.tap(find.text(tr('maybe_later')));
    await tester.pumpAndSettle();
    await tester.tap(find.text(tr('discard_changes_btn')));
    await tester.pumpAndSettle();
    expect(find.byType(OnboardingSurveyDialog), findsNothing);
  });
}
