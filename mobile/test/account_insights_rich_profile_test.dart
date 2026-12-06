import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/user_history_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:mobile/widgets/student_preferences_sheet.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _StubAccountApi extends ApiService {
  final Map<int, UserProfile> profilesByUser;
  int getUserProfileCalls = 0;
  int getDishTagsCalls = 0;
  int updateProfileCalls = 0;

  _StubAccountApi({Map<int, UserProfile>? profilesByUser}) : profilesByUser = profilesByUser ?? {};

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    getUserProfileCalls += 1;
    return profilesByUser[userId] ?? UserProfile(id: userId, userId: userId, isOnboarded: false);
  }

  @override
  Future<List<String>> getDishTags({bool forceRefresh = false}) async {
    getDishTagsCalls += 1;
    return const ['#cơm_bình_dân', '#thanh_đạm'];
  }

  @override
  Future<UserProfile> updateUserProfile(int userId, Map<String, dynamic> payload) async {
    updateProfileCalls += 1;
    return profilesByUser[userId] ?? UserProfile(id: userId, userId: userId);
  }

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => const [];

  @override
  Future<RestaurantReviewsData> getRestaurantReviews(int restaurantId, {int skip = 0, int limit = 20}) async =>
      RestaurantReviewsData(restaurantId: restaurantId);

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

RoleLoginResponse _user(int id, {String name = 'Nguyễn Bảo'}) => RoleLoginResponse(
      role: 'user',
      id: id,
      email: 'user$id@ptc1.vn',
      fullName: name,
      sessionId: 'sess-$id',
    );

Restaurant _sampleRestaurant(int id) => Restaurant(
      id: id,
      name: 'Quán $id',
      latitude: 21.0285,
      longitude: 105.8542,
    );

Dish _sampleDish(int id, int restaurantId) => Dish(
      id: id,
      restaurantId: restaurantId,
      name: 'Món $id',
      price: 35000,
    );

UserHistoryItem _historyItem(int id, int userId, String actionType) => UserHistoryItem(
      id: id,
      userId: userId,
      restaurantId: 100 + id,
      actionType: actionType,
      createdAt: '2026-12-04T12:00:00Z',
      restaurantName: 'Quán Lịch Sử $id',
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

  group('AccountInsightsHelper — Unit Tests (Happy Path & S1–S11)', () {
    test('resolveValidBmi từ chối NaN, 0, âm, >100 và chiều cao/cân nặng ngoài biên (S1/S2)', () {
      expect(AccountInsightsHelper.resolveValidBmi(null), isNull);
      expect(
        AccountInsightsHelper.resolveValidBmi(
          UserProfile(id: 1, userId: 1, bmi: double.nan),
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.resolveValidBmi(
          UserProfile(id: 1, userId: 1, bmi: 0),
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.resolveValidBmi(
          UserProfile(id: 1, userId: 1, bmi: -5),
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.resolveValidBmi(
          UserProfile(id: 1, userId: 1, bmi: 100.1),
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.resolveValidBmi(
          UserProfile(id: 1, userId: 1, heightCm: 0, weightKg: 60),
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.resolveValidBmi(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 65),
        ),
        closeTo(22.49, 0.05),
      );
    });

    test('formatBudget ưu tiên maxBudget hợp lệ, chuẩn hóa enum, từ chối chuỗi rác (S2/S5)', () {
      expect(
        AccountInsightsHelper.formatBudget(
          UserProfile(id: 1, userId: 1, budgetRange: 'moderate'),
          const AccountPreferencesSnapshot(maxBudget: 50000),
          isVi: true,
        ),
        '≤ 50.000đ',
      );
      expect(
        AccountInsightsHelper.formatBudget(
          UserProfile(id: 1, userId: 1, budgetRange: 'budget'),
          const AccountPreferencesSnapshot(maxBudget: -10),
          isVi: true,
        ),
        'Tiết kiệm (< 40k)',
      );
      expect(
        AccountInsightsHelper.formatBudget(
          UserProfile(id: 1, userId: 1, budgetRange: 'abc-xyz'),
          const AccountPreferencesSnapshot.empty(),
          isVi: true,
        ),
        'Chưa thiết lập',
      );
      expect(
        AccountInsightsHelper.formatBudget(
          UserProfile(id: 1, userId: 1, budgetRange: '-5'),
          const AccountPreferencesSnapshot.empty(),
          isVi: true,
        ),
        'Chưa thiết lập',
      );
    });

    test('formatSpicy, formatRadius và sanitizeTags lọc giá trị sai & trùng lặp (S1/S2/S5)', () {
      expect(AccountInsightsHelper.formatSpicy('unknown_level', isVi: true), 'Chưa thiết lập');
      expect(AccountInsightsHelper.formatSpicy('  ', isVi: true), 'Chưa thiết lập');
      expect(AccountInsightsHelper.formatSpicy('mild', isVi: true), 'Cay nhẹ');

      expect(AccountInsightsHelper.formatRadius(0, isVi: true), 'Chưa thiết lập');
      expect(AccountInsightsHelper.formatRadius(double.nan, isVi: true), 'Chưa thiết lập');
      expect(AccountInsightsHelper.formatRadius(0.5, isVi: true), '500 m');
      expect(AccountInsightsHelper.formatRadius(5.0, isVi: true), '5 km');
      expect(AccountInsightsHelper.formatRadius(120.0, isVi: true), '50 km');

      final tags = AccountInsightsHelper.sanitizeTags(
        UserProfile(
          id: 1,
          userId: 1,
          dietaryPreferences: const ['clean_eating', '  ', '#Thanh_Đạm'],
        ),
        const AccountPreferencesSnapshot(
          favoriteTags: ['#thanh_đạm', '#cơm_bình_dân', '   ', '../etc/passwd'],
        ),
      );
      expect(tags, ['Ăn sạch', '#Thanh_Đạm', '#cơm_bình_dân', '../etc/passwd']);
    });

    test('summarizeHistory tách chính xác view và click_route + cờ reachedLimit (S4)', () {
      expect(AccountInsightsHelper.summarizeHistory(const []).status, AccountLoadStatus.empty);

      final items = [
        _historyItem(1, 1, 'view'),
        _historyItem(2, 1, 'view'),
        _historyItem(3, 1, 'click_route'),
      ];
      final summary = AccountInsightsHelper.summarizeHistory(items, limit: 3);
      expect(summary.status, AccountLoadStatus.data);
      expect(summary.viewedCount, 2);
      expect(summary.routedCount, 1);
      expect(summary.totalCount, 3);
      expect(summary.reachedLimit, isTrue);

      expect(AccountInsightsHelper.formatCountBadge(1200), '999+');
      expect(AccountInsightsHelper.formatCountBadge(-3), '0');
    });
  });

  group('AccountScreen REQ-111 — Widget & Integration Tests (Happy Path & S1–S11)', () {
    testWidgets('Happy path: Hiển thị đủ Khẩu vị & Ngân sách, Hoạt động thật, Hỗ trợ & cập nhật live', (tester) async {
      tester.view.physicalSize = const Size(412, 915);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final favRest = FavoriteRestaurantsService();
      final favDish = FavoriteDishesService();
      await favRest.toggleFavorite(10, _sampleRestaurant(1));
      await favRest.toggleFavorite(10, _sampleRestaurant(2));
      await favDish.toggleFavorite(10, _sampleDish(11, 1));

      final api = _StubAccountApi(
        profilesByUser: {
          10: UserProfile(
            id: 1,
            userId: 10,
            fullName: 'Lộc Nguyễn',
            heightCm: 170,
            weightKg: 65,
            bmi: 22.5,
            bmiCategory: 'normal',
            targetGoal: 'lose_weight',
            spicyTolerance: 'mild',
            budgetRange: 'moderate',
            dietaryPreferences: const ['clean_eating', '#cơm_bình_dân', '#thanh_đạm', '#ít_calo'],
            isOnboarded: true,
          ),
        },
      );

      var openedFav = false;
      String? copiedText;
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(SystemChannels.platform, (call) async {
        if (call.method == 'Clipboard.setData') {
          copiedText = (call.arguments as Map)['text'] as String?;
        }
        return null;
      });
      addTearDown(() {
        TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
            .setMockMethodCallHandler(SystemChannels.platform, null);
      });

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _user(10, name: 'Lộc Nguyễn'),
            favoriteRestaurantsService: favRest,
            favoriteDishesService: favDish,
            historyLoader: (userId, {int limit = 50}) async => [
              _historyItem(1, userId, 'view'),
              _historyItem(2, userId, 'view'),
              _historyItem(3, userId, 'click_route'),
            ],
            preferencesLoader: () async => const AccountPreferencesSnapshot(
              radiusKm: 3.0,
              maxBudget: 50000,
              favoriteTags: ['#món_cuốn'],
            ),
            onLoginSuccess: (_) {},
            onLogout: () {},
            onNavigateToFavourites: () => openedFav = true,
          ),
        ),
      );
      await tester.pumpAndSettle();

      // 1. Khẩu vị & Ngân sách hiển thị trong nhóm menu gọn
      expect(find.byKey(const ValueKey('account_taste_preferences_link')), findsOneWidget);
      expect(find.text('≤ 50.000đ'), findsOneWidget);

      // 2. Yêu thích (2 quán + 1 món = 3) & Lịch sử (3 lượt)
      expect(find.byKey(const ValueKey('account_favourites_link')), findsOneWidget);
      expect(find.byKey(const ValueKey('account_history_link')), findsOneWidget);
      expect(find.text('3'), findsNWidgets(2));

      // 3. Cập nhật live qua ChangeNotifier khi bỏ 1 quán yêu thích (3 -> 2)
      await favRest.toggleFavorite(10, _sampleRestaurant(1));
      await tester.pumpAndSettle();
      expect(find.text('2'), findsOneWidget);

      // 4. Chạm Khẩu vị & Ngân sách -> mở StudentPreferencesSheet
      await tester.ensureVisible(find.byKey(const ValueKey('account_taste_preferences_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_taste_preferences_link')));
      await tester.pumpAndSettle();
      expect(find.byType(StudentPreferencesSheet), findsOneWidget);
      Navigator.of(tester.element(find.byType(StudentPreferencesSheet))).pop();
      await tester.pumpAndSettle();

      // 5. Chạm Danh sách yêu thích -> gọi onNavigateToFavourites
      await tester.ensureVisible(find.byKey(const ValueKey('account_favourites_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_favourites_link')));
      await tester.pumpAndSettle();
      expect(openedFav, isTrue);

      // 6. Chạm Hỗ trợ & Góp ý -> mở sheet và sao chép email
      await tester.ensureVisible(find.byKey(const ValueKey('account_support_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_support_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_support_copy_email_btn')));
      await tester.pumpAndSettle();
      expect(copiedText, AccountInsightsHelper.supportEmail);
      expect(api.updateProfileCalls, 0);
    });

    testWidgets('S1/S11: Guest mode không render khối mới, không gọi history/prefs; BMI thiếu hiện Chưa nhập + CTA',
        (tester) async {
      var historyCalls = 0;
      var prefsCalls = 0;
      final api = _StubAccountApi(
        profilesByUser: {
          1: UserProfile(id: 1, userId: 1, targetGoal: 'lose_weight', isOnboarded: false),
        },
      );

      // 1. Guest mode
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: null,
            historyLoader: (_, {int limit = 50}) async {
              historyCalls++;
              return const [];
            },
            preferencesLoader: () async {
              prefsCalls++;
              return const AccountPreferencesSnapshot(radiusKm: 4.0);
            },
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('account_editorial_taste_budget_card')), findsNothing);
      expect(find.byKey(const ValueKey('account_editorial_activity_strip')), findsNothing);
      expect(find.byKey(const ValueKey('account_editorial_support_group')), findsNothing);
      expect(historyCalls, 0);
      expect(prefsCalls, 0);

      // 2. Logged-in user với BMI trống trên màn hẹp 360x640 scale 1.3 -> 0 overflow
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
            home: AccountScreen(
              api: api,
              currentUser: _user(1),
              historyLoader: (_, {int limit = 50}) async {
                historyCalls++;
                return const [];
              },
              preferencesLoader: () async {
                prefsCalls++;
                return const AccountPreferencesSnapshot(
                  favoriteTags: [
                    '#cơm_bình_dân_siêu_dài_không_bao_giờ_tràn_viền_màn_hình_nhỏ',
                    '#cơm_bình_dân_siêu_dài_không_bao_giờ_tràn_viền_màn_hình_nhỏ',
                    '#bún_chả',
                  ],
                );
              },
              onLoginSuccess: (_) {},
              onLogout: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Chưa nhập'), findsOneWidget);
      expect(find.text('Chưa khảo sát'), findsNothing);
      expect(find.text('--'), findsOneWidget);
      expect(find.text('Chưa tính'), findsOneWidget);
      expect(find.text('0'), findsNWidgets(2)); // Yêu thích = 0, Lịch sử = 0
      expect(historyCalls, 1);
      expect(prefsCalls, 1);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'S6/S11: Lỗi getUserHistory và lỗi preferencesLoader vẫn cô lập an toàn, chạm vào Khám phá vẫn mở UserHistoryScreen',
        (tester) async {
      tester.view.physicalSize = const Size(412, 915);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _StubAccountApi(
        profilesByUser: {
          5: UserProfile(
            id: 1,
            userId: 5,
            heightCm: 168,
            weightKg: 60,
            bmi: 21.3,
            spicyTolerance: 'hot',
            budgetRange: 'budget',
            isOnboarded: true,
          ),
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _user(5),
            historyLoader: (_, {int limit = 50}) async => throw Exception('500 Server Error'),
            preferencesLoader: () async => throw MissingPluginException('prefs unavailable'),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Khẩu vị vẫn lấy từ UserProfile dù preferencesLoader lỗi
      expect(find.text('Tiết kiệm (< 40k)'), findsOneWidget);
      // Lịch sử lỗi hiện '—' thay vì 0 giả, không hiện SnackBar lỗi
      expect(find.text('—'), findsOneWidget);
      expect(find.byType(SnackBar), findsNothing);

      // Vẫn chạm mở UserHistoryScreen được
      await tester.ensureVisible(find.byKey(const ValueKey('account_history_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_history_link')));
      await tester.pumpAndSettle();
      expect(find.byType(UserHistoryScreen), findsOneWidget);
    });

    testWidgets(
        'S3/S4/S8/S10: Đổi user hoặc dispose giữa chừng bỏ qua response cũ & không gọi lại history khi rebuild cùng user',
        (tester) async {
      final user1Completer = Completer<List<UserHistoryItem>>();
      var historyCalls = 0;
      final favRest = FavoriteRestaurantsService();
      final favDish = FavoriteDishesService();
      final api = _StubAccountApi();

      Widget buildAccount(RoleLoginResponse? user, {int profileVersion = 0}) {
        return MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: user,
            profileVersion: profileVersion,
            favoriteRestaurantsService: favRest,
            favoriteDishesService: favDish,
            historyLoader: (userId, {int limit = 50}) {
              historyCalls++;
              if (userId == 1) return user1Completer.future;
              return Future.value([_historyItem(99, 2, 'click_route')]);
            },
            preferencesLoader: () async => const AccountPreferencesSnapshot(radiusKm: 2.0),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        );
      }

      await tester.pumpWidget(buildAccount(_user(1)));
      await tester.pump();
      expect(historyCalls, 1);

      // Rebuild cùng user.id (chỉ tăng profileVersion) -> KHÔNG gọi lại historyLoader (tránh N+1)
      await tester.pumpWidget(buildAccount(_user(1), profileVersion: 1));
      await tester.pump();
      expect(historyCalls, 1);

      // Đổi sang user 2 khi request của user 1 chưa xong -> history count = 1
      await tester.pumpWidget(buildAccount(_user(2)));
      await tester.pumpAndSettle();
      expect(find.text('1'), findsOneWidget);

      // Response muộn của user 1 trả về (3 item) -> bị loại bỏ bởi generation token
      user1Completer.complete([
        _historyItem(1, 1, 'view'),
        _historyItem(2, 1, 'view'),
        _historyItem(3, 1, 'view'),
      ]);
      await tester.pumpAndSettle();
      expect(find.text('1'), findsOneWidget);
      expect(find.text('3'), findsNothing);

      // Dispose khi đang có listener -> không lỗi và không còn listener rò rỉ
      await tester.pumpWidget(const MaterialApp(home: SizedBox.shrink()));
      await tester.pumpAndSettle();
      await favRest.toggleFavorite(2, _sampleRestaurant(50));
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'Compact layout guard: AccountScreen fits cleanly at 390x844 and keeps Đăng xuất reachable at 360x640 scale 1.3',
        (tester) async {
      final api = _StubAccountApi(
        profilesByUser: {
          10: UserProfile(
            id: 1,
            userId: 10,
            fullName: 'Trần Minh Khang',
            heightCm: 172,
            weightKg: 65,
            bmi: 22.0,
            bmiCategory: 'normal',
            targetGoal: 'maintain',
            spicyTolerance: 'mild',
            dietaryPreferences: const ['clean_eating'],
            isOnboarded: true,
          ),
        },
      );

      // 1. Standard phone 390x844 scale 1.0 -> well-proportioned layout with nutrition & recent strip
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final controller = ScrollController();
      addTearDown(controller.dispose);

      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _user(10),
            scrollController: controller,
            historyLoader: (userId, {int limit = 50}) async => [_historyItem(1, userId, 'view')],
            preferencesLoader: () async => const AccountPreferencesSnapshot(
              radiusKm: 2.0,
              maxBudget: 50000,
              favoriteTags: ['eat_clean'],
            ),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Tài khoản & Hỗ trợ'), findsOneWidget);
      expect(find.text('Khẩu vị & Ngân sách'), findsOneWidget);
      expect(find.byKey(const ValueKey('account_editorial_health_bento')), findsOneWidget);
      expect(find.byKey(const ValueKey('account_recent_history_strip')), findsNothing);
      expect(find.byKey(const ValueKey('account_taste_preferences_link')), findsOneWidget);
      expect(controller.position.maxScrollExtent, lessThanOrEqualTo(420.0));
      expect(tester.takeException(), isNull);

      // 2. Narrow phone 360x640 scale 1.3 -> zero overflow, Đăng xuất hittable
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;

      var loggedOut = false;
      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: AccountScreen(
              api: api,
              currentUser: _user(10),
              historyLoader: (userId, {int limit = 50}) async => [_historyItem(1, userId, 'view')],
              preferencesLoader: () async => const AccountPreferencesSnapshot(
                radiusKm: 2.0,
                maxBudget: 50000,
                favoriteTags: ['eat_clean'],
              ),
              onLoginSuccess: (_) {},
              onLogout: () => loggedOut = true,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final logoutFinder = find.text('Đăng xuất');
      await tester.ensureVisible(logoutFinder);
      await tester.pumpAndSettle();
      await tester.tap(logoutFinder);
      await tester.pumpAndSettle();
      expect(find.text('Xác nhận đăng xuất'), findsOneWidget);
      await tester.tap(find.text('Đăng xuất').last);
      await tester.pumpAndSettle();
      expect(loggedOut, isTrue);
      expect(tester.takeException(), isNull);
    });

    testWidgets('REQ-119: AccountScreen displays 3-metric summary (BMI, Goal, Kcal) and keeps Guest benefits',
        (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _StubAccountApi(
        profilesByUser: {
          11: UserProfile(
            id: 1,
            userId: 11,
            fullName: 'Lê Minh Anh',
            heightCm: 170,
            weightKg: 65,
            birthYear: 2000,
            gender: 'male',
            activityLevel: 'moderate',
            targetGoal: 'maintain',
            isOnboarded: true,
          ),
        },
      );

      // 1. Guest mode shows benefits card without calling APIs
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
      expect(find.byKey(const ValueKey('account_guest_benefits_card')), findsOneWidget);
      expect(api.getUserProfileCalls, 0);

      // 2. Logged-in user sees 3-metric summary (BMI, Goal, Daily Kcal) and clean history link
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: api,
            currentUser: _user(11),
            historyLoader: (userId, {int limit = 50}) async => [
              _historyItem(1, userId, 'click_route'),
              _historyItem(1, userId, 'view'),
            ],
            preferencesLoader: () async => const AccountPreferencesSnapshot(radiusKm: 2.0),
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('account_daily_kcal_value')), findsOneWidget);
      expect(find.text('Chỉ số BMI'), findsOneWidget);
      expect(find.text('Kcal / ngày'), findsOneWidget);
      expect(find.text('Đã lưu'), findsOneWidget);
      expect(find.text('Lịch sử'), findsOneWidget);
      expect(find.text('Sáng'), findsNothing);
      expect(find.byKey(const ValueKey('account_recent_history_strip')), findsNothing);

      // Tapping history menu row opens UserHistoryScreen
      await tester.ensureVisible(find.byKey(const ValueKey('account_history_link')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('account_history_link')));
      await tester.pumpAndSettle();
      expect(find.byType(UserHistoryScreen), findsOneWidget);
    });
  });
}
