import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/services/api_service.dart';

class _MockBudgetExploreApi extends ApiService {
  final String? budgetRange;
  final bool throwOnProfile;
  final Completer<UserProfile?>? profileCompleter;

  _MockBudgetExploreApi({
    this.budgetRange,
    this.throwOnProfile = false,
    this.profileCompleter,
  });

  Restaurant _mkRest(int id, String name, String dishName, double price, {bool isSponsor = true}) {
    return Restaurant(
      id: id,
      name: name,
      address: 'Trâu Quỳ, Gia Lâm',
      latitude: 21.0062,
      longitude: 105.9323,
      rating: 4.8,
      reviewsCount: 25,
      distanceKm: 0.6,
      isSponsor: isSponsor,
      recommendation: RestaurantRecommendation(
        score: 90.0,
        featuredDish: FeaturedDish(
          id: id * 10,
          name: dishName,
          price: price,
          calories: 420,
        ),
        badges: const ['Hợp gu'],
      ),
    );
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 26.0,
      condition: 'Clear',
      description: 'Trời quang',
      humidity: 60,
      latitude: 21.0062,
      longitude: 105.9323,
      locationName: 'Gia Lâm',
    );
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    if (profileCompleter != null) {
      final res = await profileCompleter!.future;
      if (res == null) throw Exception('Profile null');
      return res;
    }
    if (throwOnProfile) {
      throw Exception('Network error');
    }
    return UserProfile(
      id: 1,
      userId: userId,
      fullName: 'Sinh viên A',
      budgetRange: budgetRange,
    );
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
  }) async {
    return CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '10:00 - 14:00',
        weatherDesc: 'Mát mẻ',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      top3QuickPicks: [_mkRest(1, 'Quán Top 1', 'Phở bò', 45000)],
      nutritionPicks: [_mkRest(2, 'Quán Calo 2', 'Cơm ức gà', 50000)],
      criticPicks: [_mkRest(3, 'Quán Chuẩn 3', 'Bún chả', 48000)],
      budgetPicks: [_mkRest(4, 'Quán Tiết Kiệm 4', 'Bún riêu hợp gu', 35000, isSponsor: false)],
    );
  }
}

void main() {
  final loggedInUser = RoleLoginResponse(
    sessionId: 'sess_budget',
    id: 7,
    role: 'user',
    email: 'user@test.com',
    fullName: 'Sinh viên A',
  );

  testWidgets('S6: Khách chưa đăng nhập bị khóa mục Bữa Ăn Tiết Kiệm với nút Mở khóa ngay và không tràn màn 360px', (tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    bool loginTriggered = false;
    final api = _MockBudgetExploreApi();

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () => loginTriggered = true,
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Đảm bảo vẫn giữ duy nhất 1 nút 'Đăng nhập' của banner Calo để không gãy test cũ
    expect(find.text('Đăng nhập'), findsOneWidget);

    final mainScroll = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(find.text('Mở khóa ngay'), 250, scrollable: mainScroll);
    await tester.ensureVisible(find.text('Mở khóa ngay'));
    await tester.pumpAndSettle();

    expect(find.text('Bữa Ăn Tiết Kiệm'), findsOneWidget);
    expect(find.text('Gợi ý theo mức chi'), findsOneWidget);
    expect(find.text('Mở khóa ngay'), findsOneWidget);
    expect(find.text('Quán Tiết Kiệm 4'), findsNothing);

    await tester.tap(find.text('Mở khóa ngay'));
    expect(loginTriggered, isTrue);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Happy & S2: User đăng nhập thấy phụ đề tương ứng budget_range (budget, moderate, PREMIUM)', (tester) async {
    for (final entry in <String, String>{
      'budget': 'Món ngon hợp gu dưới 40.000đ',
      'moderate': 'Món ngon hợp gu từ 40.000đ - 80.000đ',
      '  PREMIUM  ': 'Món ngon hợp gu trên 80.000đ',
    }.entries) {
      final api = _MockBudgetExploreApi(budgetRange: entry.key);
      await tester.pumpWidget(
        MaterialApp(
          home: ExploreScreen(
            key: ValueKey(entry.key),
            api: api,
            currentUser: loggedInUser,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      final mainScroll = find.byType(Scrollable).first;
      await tester.scrollUntilVisible(find.text(entry.value), 250, scrollable: mainScroll);
      expect(find.text(entry.value), findsOneWidget);
      expect(find.text('Bún riêu hợp gu'), findsWidgets);
      expect(find.text('Quán Tiết Kiệm 4'), findsNothing);
    }
  });

  testWidgets('S1/S2/S8/S9: budgetRange null/lạ hoặc getUserProfile lỗi vẫn fallback phụ đề mặc định và an toàn khi dispose', (tester) async {
    // 1. Mã lạ 'vip' -> phụ đề mặc định
    final apiInvalid = _MockBudgetExploreApi(budgetRange: 'vip');
    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          key: const ValueKey('vip'),
          api: apiInvalid,
          currentUser: loggedInUser,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.text('Món ngon giá bình dân dưới 50.000đ'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Món ngon giá bình dân dưới 50.000đ'), findsOneWidget);

    // 2. getUserProfile throw Exception -> vẫn fallback phụ đề mặc định, không crash
    final apiErr = _MockBudgetExploreApi(throwOnProfile: true);
    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          key: const ValueKey('err'),
          api: apiErr,
          currentUser: loggedInUser,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.text('Món ngon giá bình dân dưới 50.000đ'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Món ngon giá bình dân dưới 50.000đ'), findsOneWidget);

    // 3. S9 Mounted guard: dispose trước khi getUserProfile hoàn tất không gây lỗi
    final completer = Completer<UserProfile?>();
    final apiSlow = _MockBudgetExploreApi(profileCompleter: completer);
    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          key: const ValueKey('slow'),
          api: apiSlow,
          currentUser: loggedInUser,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pump();
    await tester.pumpWidget(const MaterialApp(home: SizedBox.shrink()));
    completer.complete(
      UserProfile(id: 1, userId: 7, fullName: 'A', budgetRange: 'budget'),
    );
    await tester.pump();
    expect(tester.takeException(), isNull);
  });
}
