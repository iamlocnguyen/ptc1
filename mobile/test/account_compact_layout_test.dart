import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:mobile/widgets/app_header.dart';
import 'package:mobile/widgets/student_preferences_sheet.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _MinimalStubApi extends ApiService {
  final Map<int, UserProfile> profilesByUser;
  int getUserProfileCalls = 0;

  _MinimalStubApi({Map<int, UserProfile>? profilesByUser}) : profilesByUser = profilesByUser ?? {};

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    getUserProfileCalls += 1;
    return profilesByUser[userId] ?? UserProfile(id: userId, userId: userId, isOnboarded: false);
  }

  @override
  Future<List<String>> getDishTags({bool forceRefresh = false}) async {
    return const ['#cơm_bình_dân', '#thanh_đạm'];
  }

  @override
  Future<List<UserHistoryItem>> getUserHistory({
    required int userId,
    String? actionType,
    int skip = 0,
    int limit = 50,
  }) async {
    return const [];
  }
}

class _OverflowFavoriteRestaurantsService extends ChangeNotifier implements FavoriteRestaurantsService {
  final int fixedCount;
  _OverflowFavoriteRestaurantsService(this.fixedCount);

  @override
  Future<List<Restaurant>> getFavorites(int userId, {ApiService? api}) async {
    return List.generate(
      fixedCount,
      (i) => Restaurant(
        id: i + 1,
        name: 'Quán $i',
        latitude: 21.0,
        longitude: 105.8,
      ),
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

RoleLoginResponse _user(
  int id, {
  String name = 'Trần Minh Khang',
  String email = 'khang@ptc1.vn',
  String? avatarUrl,
}) =>
    RoleLoginResponse(
      role: 'user',
      id: id,
      email: email,
      fullName: name,
      avatarUrl: avatarUrl,
      sessionId: 'sess-$id',
    );

UserHistoryItem _historyItem(int id, int userId, String actionType) => UserHistoryItem(
      id: id,
      userId: userId,
      restaurantId: 100 + id,
      actionType: actionType,
      createdAt: '2026-12-05T12:00:00Z',
      restaurantName: 'Quán Ngon Số $id',
      restaurantRating: 4.6,
    );

void main() {
  setUp(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    AppLanguage.instance.setLocale(const Locale('vi'));
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    FavoriteRestaurantsService()
      ..setMockPrefs(prefs)
      ..clearCache();
    FavoriteDishesService()
      ..setMockPrefs(prefs)
      ..clearCache();
  });

  tearDown(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
  });

  group('REQ-128 — Editorial AccountScreen (96dp Centered Hero Avatar + Health & Taste Card + 2-Col Activity + 2-Row Utility)', () {
    testWidgets(
        'Happy path 390x844: 96dp centered avatar hero, warm Health & Taste card, 2-col activity, 2-row utility, zero SaaS/bell & hit targets >= 44dp',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _MinimalStubApi(
        profilesByUser: {
          1: UserProfile(
            id: 1,
            userId: 1,
            fullName: 'Trần Minh Khang',
            heightCm: 172,
            weightKg: 65,
            bmi: 22.0,
            bmiCategory: 'normal',
            birthYear: 2002,
            gender: 'male',
            activityLevel: 'moderate',
            targetGoal: 'maintain',
            isOnboarded: true,
          ),
        },
      );

      final controller = ScrollController();
      addTearDown(controller.dispose);

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _user(1),
            scrollController: controller,
            historyLoader: (userId, {int limit = 50}) async => [
              _historyItem(1, userId, 'view'),
              _historyItem(2, userId, 'click_route'),
            ],
            preferencesLoader: () async => const AccountPreferencesSnapshot(
              radiusKm: 3.0,
              maxBudget: 50000,
              favoriteTags: ['#món_cuốn'],
            ),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // 1. Centered 96dp Editorial Hero Avatar + Display Name + Email + single Edit Profile pill (no SaaS status pill, no bell)
      final avatarSize = tester.getSize(find.byKey(const ValueKey('account_hero_avatar_container')));
      expect(avatarSize, const Size(96, 96));
      expect(find.byKey(const ValueKey('account_editorial_profile_card')), findsOneWidget);
      expect(find.byKey(const ValueKey('account_saas_status_complete')), findsNothing);
      expect(find.byKey(const ValueKey('account_edit_profile_link')), findsOneWidget);
      expect(find.byType(AppNotificationBell), findsNothing);
      expect(find.byKey(const ValueKey('account_notification_bell_hit_area')), findsNothing);
      expect(find.text('Trần Minh Khang'), findsOneWidget);
      expect(find.text('khang@ptc1.vn'), findsOneWidget);

      // 2. Compact Read-Only Warm Health Summary Pill + 2-column Activity Quick Strip (no redundant eyebrows)
      expect(find.byKey(const ValueKey('account_editorial_health_bento')), findsOneWidget);
      expect(find.byKey(const ValueKey('account_daily_kcal_value')), findsOneWidget);
      expect(find.text('BMI'), findsOneWidget);
      expect(find.text('kcal/ngày'), findsOneWidget);
      expect(find.text('Đã lưu'), findsOneWidget);
      expect(find.text('Lịch sử'), findsOneWidget);
      expect(find.byKey(const ValueKey('account_kpi_bmi')), findsNothing);
      expect(find.byKey(const ValueKey('account_saas_taste_summary')), findsNothing);
      expect(find.text('Sáng'), findsNothing);
      expect(find.text('Trưa'), findsNothing);
      expect(find.text('Tối'), findsNothing);
      expect(find.byKey(const ValueKey('account_editorial_activity_strip')), findsNothing);
      expect(find.byKey(const ValueKey('account_recent_history_strip')), findsNothing);

      // 3. Single 5-row utility list (Edit Profile, Taste & Budget, Nutrition Profile, Support, App Version) — zero eyebrows, zero duplicates
      expect(find.byIcon(Icons.edit_outlined), findsNothing);
      expect(find.text('Sửa thông tin'), findsOneWidget);
      expect(find.text('Khẩu vị & Ngân sách'), findsOneWidget);
      expect(find.textContaining('≤ 50.000đ'), findsOneWidget);
      expect(find.text('Đã thiết lập'), findsOneWidget);
      expect(find.text('Tài khoản & Hỗ trợ'), findsNothing);
      expect(find.text('HOẠT ĐỘNG CỦA BẠN'), findsNothing);
      expect(find.byKey(const ValueKey('account_app_version_row')), findsOneWidget);
      expect(find.text('Phiên bản ứng dụng'), findsOneWidget);
      expect(find.text('v1.0.0'), findsOneWidget);
      expect(find.text('Phiên bản ứng dụng · v1.0.0'), findsNothing);
      expect(tester.takeException(), isNull);

      // 3b. Compact height on 390x844
      final scrollState = tester.state<ScrollableState>(find.byType(Scrollable).first);
      expect(scrollState.position.maxScrollExtent, lessThanOrEqualTo(120.0));

      // 4. All interactive targets >= 44dp
      for (final keyName in const [
        'account_avatar_edit_hit_area',
        'account_edit_profile_link',
        'account_taste_preferences_link',
        'account_favourites_link',
        'account_history_link',
        'account_nutrition_profile_link',
        'account_support_link',
      ]) {
        final size = tester.getSize(find.byKey(ValueKey(keyName)));
        expect(size.width, greaterThanOrEqualTo(44.0), reason: '$keyName width >= 44');
        expect(size.height, greaterThanOrEqualTo(44.0), reason: '$keyName height >= 44');
      }

      // 5. Tapping Khẩu vị & Ngân sách opens StudentPreferencesSheet
      await tester.ensureVisible(find.byKey(const ValueKey('account_taste_preferences_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_taste_preferences_link')));
      await tester.pumpAndSettle();
      expect(find.byType(StudentPreferencesSheet), findsOneWidget);
    });

    testWidgets(
        'S1/S2: Missing BMI, missing gender/birthYear, BMI < 18.5 maintenance protection, and malicious avatar fallback',
        (tester) async {
      // 1. Missing BMI + javascript: avatar -> monogram fallback, '--', 'Chưa nhập', 'Chưa chọn', 'Chưa tính'
      final apiMissingBmi = _MinimalStubApi(
        profilesByUser: {
          1: UserProfile(
            id: 1,
            userId: 1,
            avatarUrl: 'javascript:alert(1)',
            isOnboarded: false,
          ),
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: apiMissingBmi,
            currentUser: _user(1, avatarUrl: 'javascript:alert(1)'),
            historyLoader: (_, {int limit = 50}) async => const [],
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('account_editorial_monogram_avatar')), findsOneWidget);
      expect(find.byType(Image), findsNothing);
      expect(find.text('--'), findsOneWidget);
      expect(find.text('Chưa nhập'), findsOneWidget);
      expect(find.text('Chưa tính'), findsOneWidget);
      expect(find.textContaining('26.4'), findsNothing);

      // 2. Has BMI, missing gender/birthYear -> real BMI shown, Kcal 'Chưa tính'
      final apiNoDemographics = _MinimalStubApi(
        profilesByUser: {
          2: UserProfile(
            id: 2,
            userId: 2,
            heightCm: 170,
            weightKg: 62,
            bmi: 21.5,
            targetGoal: 'maintain',
            isOnboarded: true,
          ),
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: apiNoDemographics,
            currentUser: _user(2),
            historyLoader: (_, {int limit = 50}) async => const [],
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('21.5'), findsOneWidget);
      expect(find.text('Chưa tính'), findsOneWidget);

      // 3. BMI < 18.5 + lose_weight keeps maintenance kcal (no deficit applied)
      final underweightProfile = UserProfile(
        id: 3,
        userId: 3,
        heightCm: 170,
        weightKg: 49.1,
        bmi: 17.0,
        birthYear: 2001,
        gender: 'female',
        targetGoal: 'lose_weight',
        isOnboarded: true,
      );
      final plan = AccountInsightsHelper.calculateNutritionPlan(underweightProfile)!;
      expect(plan.protectedFromDeficit, isTrue);

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: _MinimalStubApi(profilesByUser: {3: underweightProfile}),
            currentUser: _user(3),
            historyLoader: (_, {int limit = 50}) async => const [],
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('${plan.dailyKcal}'), findsOneWidget);
    });

    testWidgets(
        'S2/S9: 360x640 textScale 1.3 shrinks avatar to 80dp, wraps 80-char name/email, caps 999+, and Đăng xuất works',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _MinimalStubApi(
        profilesByUser: {
          5: UserProfile(
            id: 5,
            userId: 5,
            fullName: 'Nguyễn Thị Hoàng Anh Phương Thảo Minh Ngọc Quỳnh Trang Siêu Dài Không Dấu Cách 1234567890',
            heightCm: 165,
            weightKg: 58,
            bmi: 21.3,
            birthYear: 2000,
            gender: 'female',
            targetGoal: 'maintain',
            isOnboarded: true,
          ),
        },
      );

      var loggedOut = false;
      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: AccountScreen(
              api: api,
              currentUser: _user(
                5,
                email: 'super_long_student_email_address_without_spaces_1234567890@university.edu.vn',
              ),
              favoriteRestaurantsService: _OverflowFavoriteRestaurantsService(1200),
              historyLoader: (userId, {int limit = 50}) async =>
                  List.generate(50, (i) => _historyItem(i + 1, userId, 'view')),
              preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
              onLoginSuccess: (_) {},
              onLogout: () => loggedOut = true,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final avatarSize = tester.getSize(find.byKey(const ValueKey('account_hero_avatar_container')));
      expect(avatarSize, const Size(80, 80));
      final editSize = tester.getSize(find.byKey(const ValueKey('account_edit_profile_link')));
      expect(editSize.width, greaterThanOrEqualTo(44.0));
      expect(editSize.height, greaterThanOrEqualTo(44.0));
      expect(find.text('999+'), findsOneWidget);
      expect(find.text('50+'), findsOneWidget);
      expect(tester.takeException(), isNull);

      final logoutFinder = find.text('Đăng xuất');
      await tester.ensureVisible(logoutFinder);
      await tester.pumpAndSettle();
      await tester.tap(logoutFinder);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Đăng xuất').last);
      await tester.pumpAndSettle();
      expect(loggedOut, isTrue);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S6/S1: Lịch sử lỗi hiện — không SnackBar, Guest mode giữ nguyên không gọi profile API',
        (tester) async {
      final api = _MinimalStubApi(
        profilesByUser: {
          6: UserProfile(id: 6, userId: 6, bmi: 22.0, isOnboarded: true),
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _user(6),
            historyLoader: (_, {int limit = 50}) async => throw Exception('500'),
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('—'), findsOneWidget);
      expect(find.byType(SnackBar), findsNothing);

      // Guest mode giữ nguyên 0 API cá nhân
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

      await tester.scrollUntilVisible(
        find.byKey(const ValueKey('account_guest_benefits_card')),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.byKey(const ValueKey('account_guest_benefits_card')), findsOneWidget);
      expect(api.getUserProfileCalls, 1);
    });
  });
}
