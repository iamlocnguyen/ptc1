import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/services/api_service.dart';

class MockExploreWeatherTestApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Quán Ăn Gia Lâm',
        address: 'Thị trấn Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.0046,
        longitude: 105.9387,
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
  testWidgets('ExploreScreen không hiển thị thông tin nhiệt độ/thời tiết ở phần tiêu đề phụ đề', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockExploreWeatherTestApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Tiêu đề chính màn hình khám phá vẫn hiển thị
    expect(find.text('Khám phá quán ăn'), findsOneWidget);

    // Phụ đề hiển thị chuỗi mặc định, không hiển thị nhiệt độ và mô tả thời tiết
    expect(find.text('Gợi ý quán phù hợp với bạn'), findsOneWidget);
    expect(find.textContaining('28°C'), findsNothing);
    expect(find.textContaining('Mây thưa'), findsNothing);
  });

  testWidgets('ExploreScreen không hiển thị dòng Lọc dị ứng khi người dùng đã đăng nhập và có dị ứng', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockExploreWeatherTestApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: api,
          currentUser: RoleLoginResponse(
            role: 'user',
            id: 1,
            email: 'test@example.com',
            sessionId: 'sess',
          ),
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Xác nhận không còn widget khiên bảo vệ và dòng 'Lọc dị ứng'
    expect(find.byIcon(Icons.shield_rounded), findsNothing);
    expect(find.textContaining('Lọc dị ứng:'), findsNothing);
  });
}
