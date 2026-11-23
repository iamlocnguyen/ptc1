import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/notification_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/notification_service.dart';

class MockNotificationApiService extends ApiService {
  final List<AppNotification> mockList;

  MockNotificationApiService({required this.mockList});

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async {
    return mockList;
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    NotificationService().clear();
  });

  test('NotificationService: đếm số lượng chưa đọc, markAsRead và markAllAsRead', () async {
    final prefs = await SharedPreferences.getInstance();
    final service = NotificationService();
    service.setMockPrefs(prefs);

    final notifs = [
      const AppNotification(id: 1, title: 'Tin 1', message: 'Nội dung 1', createdAt: '2026-11-15T12:00:00Z'),
      const AppNotification(id: 2, title: 'Tin 2', message: 'Nội dung 2', createdAt: '2026-11-15T12:05:00Z'),
      const AppNotification(id: 3, title: 'Tin 3', message: 'Nội dung 3', createdAt: '2026-11-15T12:10:00Z'),
    ];
    service.setNotifications(notifs);

    // Ban đầu chưa đọc tin nào -> unreadCount = 3
    expect(service.unreadCount, 3);
    expect(service.isRead(1), isFalse);

    // Đọc tin 1
    await service.markAsRead(1);
    expect(service.unreadCount, 2);
    expect(service.isRead(1), isTrue);

    // Đọc tất cả
    await service.markAllAsRead();
    expect(service.unreadCount, 0);
    expect(service.isRead(2), isTrue);
    expect(service.isRead(3), isTrue);
  });

  testWidgets('NotificationScreen hiển thị danh sách tin nhắn và xử lý Đọc tất cả', (WidgetTester tester) async {
    final prefs = await SharedPreferences.getInstance();
    final service = NotificationService();
    service.setMockPrefs(prefs);

    final api = MockNotificationApiService(mockList: [
      const AppNotification(id: 10, title: 'Ưu đãi ẩm thực', message: 'Giảm 20% cho thành viên mới', createdAt: '2026-11-15T12:00:00Z'),
      const AppNotification(id: 11, title: 'Bản tin cuối tuần', message: 'Top 5 quán phở ngon nhất Gia Lâm', createdAt: '2026-11-15T12:30:00Z'),
    ]);

    await tester.pumpWidget(
      MaterialApp(
        home: NotificationScreen(api: api),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    // Kiểm tra hiển thị tiêu đề các tin nhắn
    expect(find.text('Ưu đãi ẩm thực'), findsOneWidget);
    expect(find.text('Bản tin cuối tuần'), findsOneWidget);
    expect(find.text('Top 5 quán phở ngon nhất Gia Lâm'), findsOneWidget);

    // Bấm nút "Đọc tất cả"
    expect(find.text('Đọc tất cả'), findsOneWidget);
    await tester.tap(find.text('Đọc tất cả'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(service.unreadCount, 0);
  });

  testWidgets('NotificationScreen hiển thị Empty State khi không có thông báo', (WidgetTester tester) async {
    final prefs = await SharedPreferences.getInstance();
    final service = NotificationService();
    service.setMockPrefs(prefs);

    final api = MockNotificationApiService(mockList: []);

    await tester.pumpWidget(
      MaterialApp(
        home: NotificationScreen(api: api),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Chưa có thông báo nào'), findsOneWidget);
  });

  testWidgets('NotificationScreen không crash khi widget unmount ngay sau khi bấm Đọc tất cả (S6)', (WidgetTester tester) async {
    final prefs = await SharedPreferences.getInstance();
    final service = NotificationService();
    service.setMockPrefs(prefs);

    final api = MockNotificationApiService(mockList: [
      const AppNotification(id: 20, title: 'Thông báo test S6', message: 'Kiểm tra context.mounted', createdAt: '2026-11-23T08:00:00Z'),
    ]);

    await tester.pumpWidget(
      MaterialApp(
        home: NotificationScreen(api: api),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Đọc tất cả'), findsOneWidget);
    await tester.tap(find.text('Đọc tất cả'));
    // Unmount ngay trước khi microtask/async hoàn tất
    await tester.pumpWidget(const MaterialApp(home: SizedBox.shrink()));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(service.unreadCount, 0);
  });
}
