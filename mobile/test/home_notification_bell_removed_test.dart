import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/notification_screen.dart';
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
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async {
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

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async {
    return [
      const AppNotification(
        id: 1,
        title: 'Chào mừng bạn!',
        message: 'Khám phá ẩm thực PTC1 ngay hôm nay.',
        createdAt: '2026-11-15T12:00:00Z',
      ),
    ];
  }
}

void main() {
  testWidgets('HomeScreen hiển thị chuông thông báo trên top bar và điều hướng tới NotificationScreen', (WidgetTester tester) async {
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

    // 1. Kiểm tra CÓ chuông thông báo và icon chuông
    expect(find.byType(AppNotificationBell), findsOneWidget);
    expect(find.byIcon(Icons.notifications_none_rounded), findsOneWidget);

    // 2. Kiểm tra VẪN hiển thị Avatar người dùng
    expect(find.byType(AppUserAvatar), findsOneWidget);

    // 3. Chạm vào chuông thông báo mở NotificationScreen
    await tester.tap(find.byType(AppNotificationBell));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byType(NotificationScreen), findsOneWidget);

    // Quay lại HomeScreen
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    navigator.pop();
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    // 4. Kiểm tra chạm vào Avatar kích hoạt callback chuyển sang trang tài khoản
    await tester.tap(find.byType(AppUserAvatar));
    await tester.pumpAndSettle();
    expect(navigatedToAccount, isTrue);
  });
}
