import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/services/api_service.dart';

class _MockExploreApiService extends ApiService {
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
}

void main() {
  testWidgets('ExploreScreen guest locked banner renders short text without overflow on narrow 360px screen', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    bool loginRequested = false;
    final api = _MockExploreApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {
            loginRequested = true;
          },
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 1. Xác nhận tiêu đề rút gọn 'Gợi ý theo cá nhân' được hiển thị chính xác
    expect(find.text('Gợi ý theo cá nhân'), findsOneWidget);

    // 2. Xác nhận mô tả rút gọn 'Đăng nhập để lọc dị ứng và tính Calo' được hiển thị chính xác
    expect(find.text('Đăng nhập để lọc dị ứng và tính Calo'), findsOneWidget);

    // 3. Nút 'Đăng nhập' hiển thị và gọi callback khi tap
    expect(find.text('Đăng nhập'), findsOneWidget);
    await tester.tap(find.text('Đăng nhập'));
    expect(loginRequested, isTrue);

    // 4. Không có exception hoặc overflow
    expect(tester.takeException(), isNull);
  });
}
