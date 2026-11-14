import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/app_header.dart';

class MockHomeBellTestApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Nhà hàng Gia Lâm',
        address: 'Hà Nội',
        latitude: 21.0046,
        longitude: 105.9387,
        isSponsor: true,
      ),
    ];
  }

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true}) async {
    return [
      Category(id: 1, name: 'Món Việt'),
    ];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 28.0,
      condition: 'Clear',
      description: 'Quang đãng',
      humidity: 60,
      latitude: 21.0046,
      longitude: 105.9387,
      locationName: 'Gia Lâm',
    );
  }
}

void main() {
  testWidgets('HomeScreen không còn hiển thị chuông thông báo trên top bar và giữ nguyên Avatar', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    bool navigatedToAccount = false;
    final api = MockHomeBellTestApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {},
          onNavigateToAccount: () {
            navigatedToAccount = true;
          },
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 1. Kiểm tra KHÔNG còn chuông thông báo
    expect(find.byType(AppNotificationBell), findsNothing);
    expect(find.byIcon(Icons.notifications_none_rounded), findsNothing);

    // 2. Kiểm tra VẪN hiển thị Avatar người dùng
    expect(find.byType(AppUserAvatar), findsOneWidget);

    // 3. Kiểm tra chạm vào Avatar kích hoạt callback chuyển sang trang tài khoản
    await tester.tap(find.byType(AppUserAvatar));
    await tester.pumpAndSettle();
    expect(navigatedToAccount, isTrue);
  });
}
