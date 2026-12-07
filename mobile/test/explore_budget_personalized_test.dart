import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/services/api_service.dart';

class _MockBudgetExploreApi extends ApiService {
  final String? budgetRange;
  final Completer<CuratedHubResponse?>? hubCompleter;
  int profileCalls = 0;

  _MockBudgetExploreApi({
    this.budgetRange,
    this.hubCompleter,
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
    profileCalls++;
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
    if (hubCompleter != null) {
      return hubCompleter!.future;
    }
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

  testWidgets('REQ-131: User đăng nhập thấy Bữa Ăn Tiết Kiệm & Thẩm Định Viên không còn phụ đề hợp gu / điểm chuyên gia cao', (tester) async {
    for (final budgetRange in ['budget', 'moderate', '  PREMIUM  ', 'vip', null]) {
      final api = _MockBudgetExploreApi(budgetRange: budgetRange);
      await tester.pumpWidget(
        MaterialApp(
          home: ExploreScreen(
            key: ValueKey('budget_$budgetRange'),
            api: api,
            currentUser: loggedInUser,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      final mainScroll = find.byType(Scrollable).first;
      await tester.scrollUntilVisible(find.text('Bữa Ăn Tiết Kiệm'), 250, scrollable: mainScroll);
      await tester.pumpAndSettle();

      expect(find.text('Thẩm Định Viên Khuyên Thử'), findsOneWidget);
      expect(find.text('Bữa Ăn Tiết Kiệm'), findsOneWidget);
      expect(find.text('Điểm chuyên gia cao & chuẩn ATTP'), findsNothing);
      expect(find.text('Món ngon hợp gu dưới 40.000đ'), findsNothing);
      expect(find.text('Món ngon hợp gu từ 40.000đ - 80.000đ'), findsNothing);
      expect(find.text('Món ngon hợp gu trên 80.000đ'), findsNothing);
      expect(find.text('Món ngon giá bình dân dưới 50.000đ'), findsNothing);
      expect(find.text('Bún riêu hợp gu'), findsWidgets);
      expect(find.text('Quán Tiết Kiệm 4'), findsNothing);
      expect(api.profileCalls, 0);
      expect(tester.takeException(), isNull);
    }
  });

  testWidgets('S8/S9: ExploreScreen an toàn khi dispose trước lúc getCuratedHub hoàn tất', (tester) async {
    final completer = Completer<CuratedHubResponse?>();
    final apiSlow = _MockBudgetExploreApi(hubCompleter: completer);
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
    if (!completer.isCompleted) {
      completer.complete(null);
    }
    await tester.pump();
    expect(tester.takeException(), isNull);
  });
}
