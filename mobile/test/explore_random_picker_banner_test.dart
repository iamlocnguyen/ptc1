import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/painters/app_illustrations.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/editorial/editorial_image.dart';

class _MockExploreApiService extends ApiService {
  final LuckyPickResponse? luckyPickOverride;

  _MockExploreApiService({this.luckyPickOverride});
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Quán Cơm Bình Dân Cơm Mẹ Nấu',
        address: 'Thị trấn Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.0046,
        longitude: 105.9387,
        rating: 5.0,
        reviewsCount: 40,
        distanceKm: 2.4,
        isSponsor: true,
      ),
    ];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 28.0,
      condition: 'Few clouds',
      description: 'Mây thưa',
      humidity: 65,
      latitude: 21.0046,
      longitude: 105.9387,
      locationName: 'Gia Lâm',
    );
  }

  @override
  Future<LuckyPickResponse?> getLuckyPick({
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
    if (luckyPickOverride != null) return luckyPickOverride;
    return LuckyPickResponse(
      context: RecommendationContext(
        mealPeriod: 'Trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Nắng ấm',
        targetCaloriesDisplay: '600 - 750 kcal',
        disclaimer: 'Gợi ý từ AI',
      ),
      restaurant: Restaurant(
        id: 99,
        name: 'Quán Cơm Ngon Hà Nội',
        rating: 4.8,
        reviewsCount: 30,
        address: '123 Trâu Quỳ',
        latitude: 21.0,
        longitude: 105.9,
      ),
      quote: 'Món ăn tuyệt vời cho hôm nay!',
    );
  }
}

void main() {
  testWidgets('ExploreScreen hiển thị vùng Chọn ngẫu nhiên thành banner riêng và mở dialog khi chạm', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = _MockExploreApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 1. Tiêu đề Khám phá & phụ đề
    expect(find.text('Khám phá'), findsOneWidget);
    expect(find.text('Ẩm thực chuẩn gu & dinh dưỡng'), findsOneWidget);

    // 2. Vùng Chọn ngẫu nhiên (banner)
    expect(find.text('Chọn ngẫu nhiên'), findsWidgets);
    expect(find.text('Chưa biết ăn gì? Bốc quán chuẩn gu & Calo'), findsOneWidget);
    expect(find.text('Lắc ngay'), findsOneWidget);
    expect(find.text('AI'), findsOneWidget);
    expect(find.byType(Dice3DArt), findsOneWidget);

    // 3. Tương tác: Chạm vào nút Lắc ngay trên banner Chọn ngẫu nhiên
    await tester.tap(find.text('Lắc ngay'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    // Xác nhận mở popup Gacha Lucky Dialog
    expect(find.byType(Dialog), findsOneWidget);
    expect(find.descendant(of: find.byType(Dialog), matching: find.text('Ăn Gì Cũng Được!')), findsOneWidget);

    // Chờ hoàn tất bốc quán và đóng dialog
    await tester.pump(const Duration(milliseconds: 1500));
    await tester.tap(find.byIcon(Icons.close_rounded));
    await tester.pumpAndSettle();

    // Dialog đã đóng
    expect(find.byType(Dialog), findsNothing);
  });

  testWidgets('ExploreScreen hiển thị full-width magazine card cân đối khi danh sách chỉ có 1 phần tử trên màn 360px', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = _MockExploreApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Xác nhận hiển thị quán
    expect(find.text('Quán Cơm Bình Dân Cơm Mẹ Nấu'), findsOneWidget);
    // Zero overflow
    expect(tester.takeException(), isNull);
  });

  testWidgets('Gacha dialog displays dish image when featuredDish exists and storeImageUrl when dish is absent',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final dishPick = LuckyPickResponse(
      context: RecommendationContext(
        mealPeriod: 'Trưa',
        mealTimeRange: '11:00 - 13:30',
        weatherDesc: 'Nắng nhẹ',
        targetCaloriesDisplay: '600 kcal',
        disclaimer: '',
      ),
      restaurant: Restaurant(
        id: 88,
        name: 'Quán Bún Bò Huế',
        address: 'Trâu Quỳ, Gia Lâm',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: true,
        rawImageUrl: 'https://cdn.example.com/store_88.webp',
        recommendation: RestaurantRecommendation(
          score: 92,
          featuredDish: FeaturedDish(
            id: 880,
            name: 'Bún Bò Huế Đặc Biệt',
            price: 55000,
            calories: 580,
            imageUrl: 'https://cdn.example.com/dish_880.webp',
          ),
        ),
      ),
      quote: 'Chuẩn vị cố đô!',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: _MockExploreApiService(luckyPickOverride: dishPick),
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Lắc ngay'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 1600));

    final dialogFinder = find.byType(Dialog);
    expect(dialogFinder, findsOneWidget);
    final dishImg = tester.widget<EditorialImage>(
      find.descendant(of: dialogFinder, matching: find.byType(EditorialImage)),
    );
    expect(dishImg.imageUrl, 'https://cdn.example.com/dish_880.webp');
    expect(dishImg.fallbackIcon, Icons.ramen_dining_outlined);
    expect(find.descendant(of: dialogFinder, matching: find.text('Bún Bò Huế Đặc Biệt')), findsOneWidget);
    expect(find.descendant(of: dialogFinder, matching: find.text('Quán Bún Bò Huế')), findsOneWidget);

    await tester.tap(find.byIcon(Icons.close_rounded));
    await tester.pumpAndSettle();

    // Case 2: No featuredDish -> shows restaurant storefront image & name once
    final restOnlyPick = LuckyPickResponse(
      context: dishPick.context,
      restaurant: Restaurant(
        id: 89,
        name: 'Quán Chỉ Có Ảnh Quán',
        address: 'Trâu Quỳ, Gia Lâm',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: true,
        rawImageUrl: 'https://cdn.example.com/store_89.webp',
      ),
      quote: 'Quán ngon gần bạn!',
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: _MockExploreApiService(luckyPickOverride: restOnlyPick),
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Lắc ngay'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 1600));

    final restImg = tester.widget<EditorialImage>(
      find.descendant(of: find.byType(Dialog), matching: find.byType(EditorialImage)),
    );
    expect(restImg.imageUrl, 'https://cdn.example.com/store_89.webp');
    expect(restImg.fallbackIcon, Icons.storefront_outlined);
    expect(find.descendant(of: find.byType(Dialog), matching: find.text('Quán Chỉ Có Ảnh Quán')), findsOneWidget);
  });
}
