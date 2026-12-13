import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/widgets/account/account_editorial_sections.dart';
import 'package:mobile/widgets/account/account_keys.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:mobile/widgets/app_header.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _EditorialStubApi extends ApiService {
  final Map<int, UserProfile> profiles;
  final bool Function(int callIndex)? shouldFail;
  final Completer<UserProfile>? pendingCompleter;
  int profileCalls = 0;

  _EditorialStubApi({
    Map<int, UserProfile>? profiles,
    this.shouldFail,
    this.pendingCompleter,
  }) : profiles = profiles ?? {};

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    profileCalls += 1;
    if (pendingCompleter != null) {
      return pendingCompleter!.future;
    }
    if (shouldFail != null && shouldFail!(profileCalls)) {
      throw Exception('Simulated 500 Internal Server Error');
    }
    return profiles[userId] ?? UserProfile(id: userId, userId: userId, isOnboarded: false);
  }

  @override
  Future<List<String>> getDishTags({bool forceRefresh = false}) async {
    return const ['#thanh_đạm', '#cơm_bình_dân'];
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

class _ErrorFavoriteRestaurantsService extends ChangeNotifier implements FavoriteRestaurantsService {
  @override
  Future<List<Restaurant>> getFavorites(int userId, {ApiService? api}) async {
    throw Exception('Disk read failed');
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

RoleLoginResponse _member(
  int id, {
  String name = 'Lê Minh Quân',
  String email = 'quan@ptc1.vn',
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

  group('REQ-128 — Editorial Culinary Passport Personal Tab (Happy + Edge + S1–S11)', () {
    testWidgets('Happy path: 96dp centered avatar hero + camera hit target at far corner + zero SaaS widgets',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      var avatarTapped = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Center(
              child: AccountPassportAvatar(
                size: 96,
                onEditTap: () => avatarTapped += 1,
                child: const SizedBox.expand(),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final avatarBox = tester.getSize(find.byKey(AccountKeys.heroAvatar));
      expect(avatarBox, const Size(96, 96));

      final hitRect = tester.getRect(find.byKey(AccountKeys.avatarEditHit));
      expect(hitRect.width, greaterThanOrEqualTo(44.0));
      expect(hitRect.height, greaterThanOrEqualTo(44.0));

      // Tap near the far bottom-right corner of the 44x44 camera badge hit area (S5/R3 guard)
      await tester.tapAt(Offset(hitRect.right - 2, hitRect.bottom - 2));
      await tester.pumpAndSettle();
      expect(avatarTapped, 1);
    });

    testWidgets('S1/S2/S8/S9: Missing/invalid BMI, out-of-range values, unsafe avatar URL, and Vietnamese/emoji name',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _EditorialStubApi(
        profiles: {
          1: UserProfile(
            id: 1,
            userId: 1,
            fullName: '🍜 Đặng Ánh Dương',
            heightCm: -10,
            weightKg: 0,
            bmi: double.nan,
            avatarUrl: 'javascript:alert(1)',
            isOnboarded: false,
          ),
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _member(1, name: '🍜 Đặng Ánh Dương', avatarUrl: 'javascript:alert(1)'),
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            historyLoader: (_, {int limit = 50}) async => const [],
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Malicious URL rejected -> monogram shown safely
      expect(find.byKey(AccountKeys.monogram), findsOneWidget);
      // Missing/invalid metrics -> '--', 'Chưa nhập', 'Chưa tính', never fabricated '320' or 'NaN'
      expect(find.text('--'), findsOneWidget);
      expect(find.text('Chưa nhập'), findsOneWidget);
      expect(find.text('Chưa tính'), findsOneWidget);
      expect(find.textContaining('NaN'), findsNothing);
      expect(find.textContaining('320'), findsNothing);
      expect(find.byKey(AccountKeys.dailyKcal), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S3/S7/S9: Profile error shows retry button without leaking raw exception and recovers on retry',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _EditorialStubApi(
        shouldFail: (callIndex) => callIndex == 1,
        profiles: {
          2: UserProfile(
            id: 2,
            userId: 2,
            fullName: 'Phạm Thu Hà',
            heightCm: 162,
            weightKg: 54,
            bmi: 20.6,
            birthYear: 2001,
            gender: 'female',
            activityLevel: 'moderate',
            targetGoal: 'maintain',
            isOnboarded: true,
          ),
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _member(2, name: 'Phạm Thu Hà', email: 'ha@ptc1.vn'),
            favoriteRestaurantsService: _ErrorFavoriteRestaurantsService(),
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            historyLoader: (_, {int limit = 50}) async => throw Exception('History timeout'),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Profile error shows friendly retry, no raw exception text
      expect(find.byKey(AccountKeys.profileRetry), findsOneWidget);
      expect(find.textContaining('Simulated 500'), findsNothing);
      // Both favorites & history errors show '—' instead of fake '0'
      expect(find.text('—'), findsNWidgets(2));

      // Retry profile -> recovers cleanly
      await tester.tap(find.byKey(AccountKeys.profileRetry));
      await tester.pumpAndSettle();

      expect(find.byKey(AccountKeys.profileRetry), findsNothing);
      expect(find.text('ha@ptc1.vn'), findsOneWidget);
      expect(find.text('20.6'), findsOneWidget);
      expect(find.byKey(AccountKeys.dailyKcal), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S3/S6/S10: Loading state respects disableAnimations and dispose cancels pending response',
        (tester) async {
      final completer = Completer<UserProfile>();
      final api = _EditorialStubApi(pendingCompleter: completer);

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(disableAnimations: true),
          child: MaterialApp(
            home: AccountScreen(
              api: api,
              currentUser: _member(3),
              onLoginSuccess: (_) {},
              onLogout: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(AccountKeys.healthCard), findsOneWidget);

      // Dispose before profile completes -> completing afterwards must not throw
      await tester.pumpWidget(const MaterialApp(home: SizedBox.shrink()));
      completer.complete(UserProfile(id: 3, userId: 3, fullName: 'Late User'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('S4/S11: Guest mode uses non-SaaS Editorial Hero, zero private API calls, and scrolls cleanly at 320x640 ts 2.0',
        (tester) async {
      tester.view.physicalSize = const Size(320, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _EditorialStubApi();
      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(textScaler: const TextScaler.linear(2.0)),
            child: child!,
          ),
          home: AccountScreen(
            api: api,
            currentUser: null,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull, reason: 'Guest initial render at 320x640 ts 2.0');

      expect(find.byKey(AccountKeys.guestLoginCta), findsOneWidget);
      expect(find.byKey(AccountKeys.healthCard), findsNothing);
      expect(find.byKey(AccountKeys.logoutButton), findsNothing);
      expect(find.byType(AppNotificationBell), findsNothing);
      expect(api.profileCalls, 0);

      // Scroll down to Guest settings and tap member row -> prompts sign-in
      await tester.scrollUntilVisible(
        find.byKey(AccountKeys.favourites),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.ensureVisible(find.byKey(AccountKeys.favourites));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(AccountKeys.favourites));
      await tester.pumpAndSettle();
      expect(find.text('Đăng nhập để sử dụng tính năng này'), findsOneWidget);
      expect(api.profileCalls, 0);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S5/S8/S11: Responsive matrix (320x640, 360x640, 390x844 x textScale 1.0/1.3/1.6/2.0) & EN locale zero overflow',
        (tester) async {
      final api = _EditorialStubApi(
        profiles: {
          4: UserProfile(
            id: 4,
            userId: 4,
            fullName: 'Nguyễn Hoàng Bảo Châu',
            heightCm: 170,
            weightKg: 64,
            bmi: 22.1,
            birthYear: 1999,
            gender: 'male',
            activityLevel: 'moderate',
            targetGoal: 'maintain',
            spicyTolerance: 'mild',
            budgetRange: 'moderate',
            dietaryPreferences: const ['clean_eating', 'high_protein'],
            isOnboarded: true,
          ),
        },
      );

      final matrix = <(Size, double, Locale)>[
        (const Size(390, 844), 1.0, const Locale('vi')),
        (const Size(360, 640), 1.3, const Locale('vi')),
        (const Size(320, 640), 1.6, const Locale('en')),
        (const Size(360, 640), 2.0, const Locale('vi')),
      ];

      for (final entry in matrix) {
        final (size, scale, locale) = entry;
        AppLanguage.instance.setLocale(locale);
        tester.view.physicalSize = size;
        tester.view.devicePixelRatio = 1.0;

        await tester.pumpWidget(
          MediaQuery(
            data: MediaQueryData(size: size, textScaler: TextScaler.linear(scale)),
            child: MaterialApp(
              home: AccountScreen(
                api: api,
                currentUser: _member(4, name: 'Nguyễn Hoàng Bảo Châu', email: 'chau@ptc1.vn'),
                preferencesLoader: () async => const AccountPreferencesSnapshot(
                  radiusKm: 2.5,
                  maxBudget: 60000,
                  favoriteTags: ['#ít_dầu', '#nhiều_rau', '#thanh_đạm', '#nhanh_gọn'],
                ),
                historyLoader: (_, {int limit = 50}) async => const [],
                onLoginSuccess: (_) {},
                onLogout: () {},
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        final expectedAvatar = (size.height < 700 || scale > 1.2) ? 80.0 : 96.0;
        expect(
          tester.getSize(find.byKey(AccountKeys.heroAvatar)),
          Size(expectedAvatar, expectedAvatar),
          reason: 'Avatar size at $size scale $scale',
        );

        // S11: every unique action/utility key appears strictly once
        for (final key in const [
          AccountKeys.editProfile,
          AccountKeys.tastePrefs,
          AccountKeys.favourites,
          AccountKeys.history,
          AccountKeys.nutritionSurvey,
          AccountKeys.support,
          AccountKeys.appVersion,
        ]) {
          expect(find.byKey(key), findsOneWidget, reason: '$key appears once at $size scale $scale');
        }
        expect(find.text('item_app_version'), findsNothing);
        expect(find.textContaining(AccountKeys.appVersionNumber), findsOneWidget);
        expect(tester.takeException(), isNull, reason: 'Zero overflow at $size scale $scale ($locale)');
      }

      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    testWidgets(
      'App version row matches Support utility row style, is non-interactive, never duplicated, and works in 320x640 ts 2.0 (VI & EN)',
      (tester) async {
        final api = _EditorialStubApi(
          profiles: {
            5: UserProfile(
              id: 5,
              userId: 5,
              fullName: 'Trần Minh Quân',
              heightCm: 172,
              weightKg: 66,
              bmi: 22.3,
              isOnboarded: true,
            ),
          },
        );

        await tester.pumpWidget(
          MaterialApp(
            home: AccountScreen(
              api: api,
              currentUser: _member(5, name: 'Trần Minh Quân', email: 'quan@ptc1.vn'),
              preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
              historyLoader: (_, {int limit = 50}) async => const [],
              onLoginSuccess: (_) {},
              onLogout: () {},
            ),
          ),
        );
        await tester.pumpAndSettle();

        // Version row sits inside AccountUtilityList alongside Support & Feedback (non-interactive, never duplicated)
        final utilityList = find.byType(AccountUtilityList);
        final footer = find.byType(AccountEditorialFooter);
        final versionRow = find.byKey(AccountKeys.appVersion);
        expect(utilityList, findsOneWidget);
        expect(footer, findsOneWidget);
        expect(find.descendant(of: utilityList, matching: versionRow), findsOneWidget);
        expect(find.descendant(of: utilityList, matching: find.byKey(AccountKeys.editProfile)), findsOneWidget);
        expect(find.descendant(of: versionRow, matching: find.text('Phiên bản ứng dụng')), findsOneWidget);
        expect(find.descendant(of: versionRow, matching: find.text(AccountKeys.appVersionNumber)), findsOneWidget);
        expect(find.descendant(of: versionRow, matching: find.byIcon(Icons.info_outline_rounded)), findsOneWidget);
        expect(find.descendant(of: versionRow, matching: find.byIcon(Icons.chevron_right_rounded)), findsNothing);
        expect(find.descendant(of: versionRow, matching: find.byType(InkWell)), findsNothing);
        expect(find.descendant(of: footer, matching: find.byKey(AccountKeys.logoutButton)), findsOneWidget);
        expect(find.descendant(of: footer, matching: find.textContaining('v1.0.0')), findsNothing);
        expect(find.text('Phiên bản ứng dụng · v1.0.0'), findsNothing);

        // S4/S10: tapping read-only version row produces no navigation, sheet, snackbar, or exception
        await tester.ensureVisible(versionRow);
        await tester.pumpAndSettle();
        await tester.tap(versionRow, warnIfMissed: false);
        await tester.pumpAndSettle();
        expect(find.byType(SnackBar), findsNothing);
        expect(find.text('hotro@ptc1.vn'), findsNothing);
        expect(tester.takeException(), isNull);

        // S2/S11: AccountUtilityList + AccountEditorialFooter at 320x640 x textScale 2.0 (VI & EN)
        addTearDown(() {
          AppLanguage.instance.setLocale(const Locale('vi'));
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });
        for (final locale in const [Locale('vi'), Locale('en')]) {
          AppLanguage.instance.setLocale(locale);
          tester.view.physicalSize = const Size(320, 640);
          tester.view.devicePixelRatio = 1.0;
          final isVi = locale.languageCode == 'vi';
          final expectedTitle = isVi ? 'Phiên bản ứng dụng' : 'App Version';

          await tester.pumpWidget(
            MediaQuery(
              data: const MediaQueryData(size: Size(320, 640), textScaler: TextScaler.linear(2.0)),
              child: MaterialApp(
                home: Scaffold(
                  body: ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      AccountUtilityList(
                        eyebrow: isVi ? 'Tài khoản & Hỗ trợ' : 'Account & Support',
                        rows: [
                          AccountUtilityRowData(
                            rowKey: AccountKeys.nutritionSurvey,
                            icon: Icons.assignment_outlined,
                            title: isVi ? 'Hồ sơ dinh dưỡng' : 'Nutrition & Preferences',
                            trailingText: isVi ? 'Đã thiết lập' : 'Completed',
                            onTap: () {},
                          ),
                          AccountUtilityRowData(
                            rowKey: AccountKeys.support,
                            icon: Icons.support_agent_outlined,
                            title: isVi ? 'Hỗ trợ & Góp ý' : 'Support & Feedback',
                            onTap: () {},
                          ),
                          AccountUtilityRowData(
                            rowKey: AccountKeys.appVersion,
                            icon: Icons.info_outline_rounded,
                            title: expectedTitle,
                            trailingText: AccountKeys.appVersionNumber,
                            showChevron: false,
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      AccountEditorialFooter(
                        logoutLabel: isVi ? 'Đăng xuất' : 'Log out',
                        onLogoutTap: () {},
                      ),
                    ],
                  ),
                ),
              ),
            ),
          );
          await tester.pumpAndSettle();

          expect(find.descendant(of: versionRow, matching: find.text(expectedTitle)), findsOneWidget);
          expect(find.descendant(of: versionRow, matching: find.text(AccountKeys.appVersionNumber)), findsOneWidget);
          expect(find.text('item_app_version'), findsNothing);
          expect(find.text('Phiên bản ứng dụng · v1.0.0'), findsNothing);

          await tester.scrollUntilVisible(
            find.byKey(AccountKeys.logoutButton),
            200,
            scrollable: find.byType(Scrollable).first,
          );
          await tester.pumpAndSettle();
          expect(tester.getSize(find.byKey(AccountKeys.logoutButton)).height, greaterThanOrEqualTo(44.0));
          expect(tester.takeException(), isNull, reason: 'Zero overflow at 320x640 ts 2.0 ($locale)');
        }
      },
    );

    testWidgets(
      'BMI & kcal/ngày in AccountHealthTasteCard are strictly read-only while Hồ sơ dinh dưỡng is the single nutrition entry point (320x640 ts 2.0 zero overflow)',
      (tester) async {
        addTearDown(() {
          AppLanguage.instance.setLocale(const Locale('vi'));
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });

        var surveyRequests = 0;
        final api = _EditorialStubApi(
          profiles: {
            6: UserProfile(
              id: 6,
              userId: 6,
              fullName: 'Lê Minh Anh',
              heightCm: 168,
              weightKg: 62,
              bmi: 22.0,
              birthYear: 2000,
              gender: 'female',
              activityLevel: 'moderate',
              targetGoal: 'maintain',
              isOnboarded: true,
            ),
          },
        );

        await tester.pumpWidget(
          MaterialApp(
            home: AccountScreen(
              api: api,
              currentUser: _member(6, name: 'Lê Minh Anh', email: 'anh@ptc1.vn'),
              preferencesLoader: () async => const AccountPreferencesSnapshot(maxBudget: 50000),
              historyLoader: (_, {int limit = 50}) async => const [],
              onRequestSurvey: (_) => surveyRequests++,
              onLoginSuccess: (_) {},
              onLogout: () {},
            ),
          ),
        );
        await tester.pumpAndSettle();

        // S8/S10: AccountHealthSummaryPill has strictly 0 InkWells (read-only), while Taste & Budget lives in AccountUtilityList
        final healthCard = find.byKey(AccountKeys.healthCard);
        expect(healthCard, findsOneWidget);
        expect(find.descendant(of: healthCard, matching: find.byType(InkWell)), findsNothing);
        expect(
          find.descendant(of: find.byType(AccountUtilityList), matching: find.byKey(AccountKeys.tastePrefs)),
          findsOneWidget,
        );

        // S4: Tapping BMI and daily kcal must NOT trigger nutrition survey
        await tester.tap(find.text('BMI'), warnIfMissed: false);
        await tester.tap(find.text('22.0'), warnIfMissed: false);
        await tester.tap(find.byKey(AccountKeys.dailyKcal), warnIfMissed: false);
        await tester.tap(find.text('kcal/ngày'), warnIfMissed: false);
        await tester.pumpAndSettle();
        expect(surveyRequests, 0);
        expect(tester.takeException(), isNull);

        // Happy path: Tapping Hồ sơ dinh dưỡng triggers nutrition survey once
        final nutritionRow = find.byKey(AccountKeys.nutritionSurvey);
        await tester.ensureVisible(nutritionRow);
        await tester.pumpAndSettle();
        await tester.tap(nutritionRow);
        await tester.pumpAndSettle();
        expect(surveyRequests, 1);

        // S2/S11: Full AccountScreen at 320x640 x textScale 2.0 (VI & EN) renders BMI/kcal with 0 overflow
        for (final locale in const [Locale('vi'), Locale('en')]) {
          AppLanguage.instance.setLocale(locale);
          tester.view.physicalSize = const Size(320, 640);
          tester.view.devicePixelRatio = 1.0;

          await tester.pumpWidget(
            MediaQuery(
              data: const MediaQueryData(size: Size(320, 640), textScaler: TextScaler.linear(2.0)),
              child: MaterialApp(
                home: AccountScreen(
                  api: api,
                  currentUser: _member(6, name: 'Lê Minh Anh', email: 'anh@ptc1.vn'),
                  preferencesLoader: () async => const AccountPreferencesSnapshot(maxBudget: 50000),
                  historyLoader: (_, {int limit = 50}) async => const [],
                  onRequestSurvey: (_) => surveyRequests++,
                  onLoginSuccess: (_) {},
                  onLogout: () {},
                ),
              ),
            ),
          );
          await tester.pumpAndSettle();

          expect(find.byKey(AccountKeys.dailyKcal), findsOneWidget);
          expect(
            find.text(AppLanguage.instance.isVietnamese ? 'kcal/ngày' : 'kcal/day'),
            findsOneWidget,
          );
          expect(tester.takeException(), isNull, reason: 'Zero overflow at 320x640 ts 2.0 ($locale)');
        }
      },
    );

    testWidgets(
      'Tất cả card (BMI/kcal, Đã lưu, Lịch sử, Tiện ích) thẳng hàng tuyệt đối icon, tiêu đề và mũi tên',
      (tester) async {
        tester.view.physicalSize = const Size(390, 900);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });

        final api = _EditorialStubApi();
        await tester.pumpWidget(
          MaterialApp(
            home: AccountScreen(
              api: api,
              currentUser: _member(7, name: 'Nguyễn Văn Thực Khách', email: 'user@example.com'),
              preferencesLoader: () async => const AccountPreferencesSnapshot(),
              historyLoader: (_, {int limit = 50}) async => const [],
              onLoginSuccess: (_) {},
              onLogout: () {},
            ),
          ),
        );
        await tester.pumpAndSettle();

        final bmiTextX = tester.getTopLeft(find.text('BMI')).dx;
        final kcalTextX = tester.getTopLeft(find.text('kcal/ngày')).dx;
        final savedTextX = tester.getTopLeft(find.text('Đã lưu')).dx;
        final historyTextX = tester.getTopLeft(find.text('Lịch sử')).dx;
        final editTextX = tester.getTopLeft(find.text('Sửa thông tin')).dx;

        expect(kcalTextX, closeTo(bmiTextX, 0.5));
        expect(savedTextX, closeTo(bmiTextX, 0.5));
        expect(historyTextX, closeTo(bmiTextX, 0.5));
        expect(editTextX, closeTo(bmiTextX, 0.5));

        final savedChevronRightX = tester
            .getTopRight(
              find.descendant(
                of: find.byKey(AccountKeys.favourites),
                matching: find.byIcon(Icons.chevron_right_rounded),
              ),
            )
            .dx;
        final historyChevronRightX = tester
            .getTopRight(
              find.descendant(
                of: find.byKey(AccountKeys.history),
                matching: find.byIcon(Icons.chevron_right_rounded),
              ),
            )
            .dx;
        final editChevronRightX = tester
            .getTopRight(
              find.descendant(
                of: find.byKey(AccountKeys.editProfile),
                matching: find.byIcon(Icons.chevron_right_rounded),
              ),
            )
            .dx;

        expect(historyChevronRightX, closeTo(savedChevronRightX, 0.5));
        expect(editChevronRightX, closeTo(savedChevronRightX, 0.5));
      },
    );
  });
}
