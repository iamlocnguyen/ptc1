import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';

class _MockHoursApiService extends Fake implements ApiService {
  final List<Restaurant> mockRestaurants;
  _MockHoursApiService(this.mockRestaurants);

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 50}) async {
    return mockRestaurants;
  }

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async {
    return [];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 25.0,
      condition: 'Clear',
      description: 'Mát mẻ',
      humidity: 55,
      latitude: 21.006,
      longitude: 105.932,
      locationName: 'Gia Lâm',
    );
  }

  @override
  Future<ContextualRecommendation?> getContextualRecommendations({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
  }) async => null;

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => [];

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async => [];
}

void main() {
  testWidgets('HomeScreen card hiển thị chính xác trạng thái mở/đóng cửa và giờ mở/đóng', (tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      AppLanguage.instance.setLocale(const Locale('vi'));
    });

    AppLanguage.instance.setLocale(const Locale('vi'));

    // Quán 1 mở 24/7 (00:00 - 23:59) -> chắc chắn đang mở (REQ-074: Guest chỉ thấy quán tài trợ)
    final openRestaurant = Restaurant(
      id: 1,
      name: 'Quán Mở Cả Ngày',
      address: 'Trâu Quỳ, Gia Lâm',
      latitude: 21.0055,
      longitude: 105.9390,
      openTime: '00:00',
      closeTime: '23:59',
      rating: 4.8,
      isSponsor: true,
    );

    // Quán 2 mở 03:00 - 03:01 -> đóng cửa tại hầu hết thời điểm trong ngày
    final closedRestaurant = Restaurant(
      id: 2,
      name: 'Quán Đã Đóng Cửa',
      address: 'Cổ Bi, Gia Lâm',
      latitude: 21.0060,
      longitude: 105.9395,
      openTime: '03:00',
      closeTime: '03:01',
      rating: 4.6,
      isSponsor: true,
    );

    final api = _MockHoursApiService([openRestaurant, closedRestaurant]);

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 1. Kiểm tra quán mở hiển thị "Đang mở cửa" và "Đóng lúc 23:59"
    expect(find.textContaining('Đang mở cửa'), findsWidgets);
    expect(find.textContaining('Đóng lúc 23:59'), findsOneWidget);

    // 2. Kiểm tra quán đóng hiển thị "Đã đóng cửa" và "Mở cửa: 03:00 - 03:01"
    expect(find.textContaining('Đã đóng cửa'), findsWidgets);
    expect(find.text('Mở cửa: 03:00 - 03:01'), findsOneWidget);
    expect(find.byIcon(Icons.access_time_rounded), findsWidgets);
  });

  testWidgets('HomeScreen card tự động xuống dòng hiển thị đủ giờ mở cửa trên màn hình hẹp', (tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      AppLanguage.instance.setLocale(const Locale('vi'));
    });

    AppLanguage.instance.setLocale(const Locale('vi'));

    final closedRestaurant = Restaurant(
      id: 3,
      name: 'Nhà Hàng Sơn Dương Trâu Quỳ',
      address: 'Trâu Quỳ, Gia Lâm',
      latitude: 21.0060,
      longitude: 105.9395,
      openTime: '03:00',
      closeTime: '03:01',
      rating: 4.8,
      isSponsor: true,
    );

    final api = _MockHoursApiService([closedRestaurant]);

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    final closedFinder = find.text('Đã đóng cửa');
    final hoursFinder = find.text('Mở cửa: 03:00 - 03:01');
    expect(closedFinder, findsOneWidget);
    expect(hoursFinder, findsOneWidget);

    // Không bị cắt dấu ba chấm (maxLines == null) và tự xuống dòng dưới "Đã đóng cửa" trên màn 360px
    final hoursTextWidget = tester.widget<Text>(hoursFinder);
    expect(hoursTextWidget.maxLines, isNull);
    expect(hoursTextWidget.overflow, isNull);
    expect(
      tester.getTopLeft(hoursFinder).dy,
      greaterThan(tester.getTopLeft(closedFinder).dy),
    );
  });
}
