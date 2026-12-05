import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/widgets/account/account_saas_sections.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _SaasStubApi extends ApiService {
  final Future<UserProfile> Function(int userId) onProfile;
  int profileCalls = 0;

  _SaasStubApi({required this.onProfile});

  @override
  Future<UserProfile> getUserProfile(int userId) {
    profileCalls++;
    return onProfile(userId);
  }
}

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
  });

  group('AccountInsightsHelper.profileStatus & missingProfileFieldCount (REQ-124)', () {
    test('Returns loading, unknown, incomplete, and complete consistently', () {
      expect(
        AccountInsightsHelper.profileStatus(null, isLoading: true, hasError: false),
        AccountProfileStatus.loading,
      );
      expect(
        AccountInsightsHelper.profileStatus(null, isLoading: false, hasError: true),
        AccountProfileStatus.unknown,
      );
      expect(
        AccountInsightsHelper.profileStatus(null, isLoading: false, hasError: false),
        AccountProfileStatus.incomplete,
      );
      expect(AccountInsightsHelper.missingProfileFieldCount(null), 4);

      final partial = UserProfile(
        id: 1,
        userId: 1,
        bmi: 21.5,
        isOnboarded: true,
      );
      expect(AccountInsightsHelper.missingProfileFieldCount(partial), 3);
      expect(
        AccountInsightsHelper.profileStatus(partial, isLoading: false, hasError: false),
        AccountProfileStatus.incomplete,
      );

      final complete = UserProfile(
        id: 1,
        userId: 1,
        bmi: 21.5,
        birthYear: 2001,
        gender: 'male',
        targetGoal: 'maintain',
        isOnboarded: true,
      );
      expect(AccountInsightsHelper.missingProfileFieldCount(complete), 0);
      expect(
        AccountInsightsHelper.profileStatus(complete, isLoading: false, hasError: false),
        AccountProfileStatus.complete,
      );
    });
  });

  group('AccountSaasKpiGrid & AccountSaasIdentityCard responsive layout (S7, S10, S11)', () {
    testWidgets('Equal KPI tile heights across 320/360/390 widths and 1.0/1.3/1.6/2.0 textScales', (tester) async {
      const tiles = [
        AccountSaasKpiTileData(
          tileKey: ValueKey('kpi_0'),
          icon: Icons.monitor_weight_outlined,
          label: 'Chỉ số BMI',
          value: '22.5',
          caption: 'Thừa cân độ I siêu dài',
        ),
        AccountSaasKpiTileData(
          tileKey: ValueKey('kpi_1'),
          icon: Icons.local_fire_department_outlined,
          label: 'Kcal / ngày',
          value: '12480',
          caption: 'Tăng cơ',
        ),
        AccountSaasKpiTileData(
          tileKey: ValueKey('kpi_2'),
          icon: Icons.bookmark_border_rounded,
          label: 'Đã lưu',
          value: '10420',
          caption: '999+ quán · 420 món',
        ),
        AccountSaasKpiTileData(
          tileKey: ValueKey('kpi_3'),
          icon: Icons.history_rounded,
          label: 'Lịch sử',
          value: '50+',
          caption: '30 xem · 20 đường',
        ),
      ];

      for (final width in <double>[320, 360, 390]) {
        for (final scale in <double>[1.0, 1.3, 1.6, 2.0]) {
          tester.view.physicalSize = Size(width, 640);
          tester.view.devicePixelRatio = 1.0;
          addTearDown(() {
            tester.view.resetPhysicalSize();
            tester.view.resetDevicePixelRatio();
          });

          await tester.pumpWidget(
            MediaQuery(
              data: MediaQueryData(textScaler: TextScaler.linear(scale)),
              child: const MaterialApp(
                home: Scaffold(
                  body: SingleChildScrollView(
                    padding: EdgeInsets.all(16),
                    child: AccountSaasKpiGrid(tiles: tiles),
                  ),
                ),
              ),
            ),
          );
          await tester.pumpAndSettle();

          expect(tester.takeException(), isNull, reason: 'No overflow at $width x $scale');
          final heights = [
            for (var i = 0; i < 4; i++) tester.getSize(find.byKey(ValueKey('kpi_$i'))).height,
          ];
          expect(heights.toSet().length, 1, reason: 'Equal heights at $width x $scale');

          // At scale > 1.6, grid switches to 1 column
          final r0 = tester.getRect(find.byKey(const ValueKey('kpi_0')));
          final r1 = tester.getRect(find.byKey(const ValueKey('kpi_1')));
          if (scale > 1.6) {
            expect(r1.top, greaterThan(r0.bottom));
          } else {
            expect(r0.top, r1.top);
          }
        }
      }
    });

    testWidgets('S3/S4: Loading profile shows skeleton without premature Cần bổ sung; error shows retry and recovers',
        (tester) async {
      final completer = Completer<UserProfile>();
      var failFirst = true;
      final api = _SaasStubApi(
        onProfile: (userId) async {
          if (failFirst) {
            return completer.future;
          }
          return UserProfile(
            id: 1,
            userId: userId,
            fullName: 'Hoàng Nam',
            bmi: 22.0,
            birthYear: 2001,
            gender: 'male',
            targetGoal: 'maintain',
            isOnboarded: true,
          );
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: RoleLoginResponse(
              role: 'user',
              id: 7,
              email: 'nam@ptc1.vn',
              fullName: 'Hoàng Nam',
              sessionId: 's7',
            ),
            historyLoader: (_, {int limit = 50}) async => const [],
            preferencesLoader: () async => const AccountPreferencesSnapshot.empty(),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pump();

      // S3: While loading -> skeleton shown, NOT 'Cần bổ sung'
      expect(find.byKey(const ValueKey('account_saas_status_skeleton')), findsOneWidget);
      expect(find.text('Cần bổ sung'), findsNothing);

      // S4: Fail profile load -> hides completion pill, shows retry prompt without crashing
      failFirst = false;
      completer.completeError(Exception('Network down'));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('account_saas_status_complete')), findsNothing);
      expect(find.byKey(const ValueKey('account_saas_status_incomplete')), findsNothing);
      expect(find.textContaining('Không tải được hồ sơ'), findsOneWidget);

      // Tap retry -> loads real profile and transitions to Hồ sơ hoàn tất
      await tester.tap(find.textContaining('Không tải được hồ sơ'));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('account_saas_status_complete')), findsOneWidget);
      expect(find.text('22.0'), findsOneWidget);
    });

    testWidgets('AccountSaasTasteSummary renders empty prompt when unset and wraps 80-char tags without overflow',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  AccountSaasTasteSummary(
                    isVi: true,
                    profile: null,
                    prefs: const AccountPreferencesSnapshot.empty(),
                    onEditTap: () {},
                  ),
                  const SizedBox(height: 12),
                  AccountSaasTasteSummary(
                    isVi: true,
                    profile: UserProfile(id: 1, userId: 1, spicyTolerance: 'mild', budgetRange: 'moderate'),
                    prefs: const AccountPreferencesSnapshot(
                      radiusKm: 3.0,
                      maxBudget: 65000,
                      favoriteTags: [
                        '#siêu_dài_không_dấu_cách_1234567890_abcdefghijklmnopqrstuvwxyz',
                        '#thanh_đạm',
                        '#ăn_sáng',
                        '#bún_phở',
                      ],
                    ),
                    onEditTap: () {},
                  ),
                ],
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('Chưa thiết lập khẩu vị'), findsOneWidget);
      expect(find.text('≤ 65.000đ'), findsOneWidget);
      expect(find.text('+2'), findsOneWidget); // scale 1.3 shows max 2 tags + '+2'
      expect(tester.takeException(), isNull);
    });
  });
}
