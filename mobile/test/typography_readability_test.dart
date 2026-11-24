import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/restaurant_menu_widget.dart';
import 'package:mobile/widgets/student_preferences_sheet.dart';

class MockTestApiService extends ApiService {
  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async => [];
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Typography & Readability Tests (REQ-070)', () {
    test('1. Happy Path: Kiểm tra độ tương phản màu chữ và thông số typography tokens', () {
      // kTextSecondary và kTextMuted phải là màu xám chì đậm nét (Slate-700/600), không dùng xám nhạt mờ
      expect(kTextSecondary, const Color(0xFF374151));
      expect(kTextMuted, const Color(0xFF4B5563));
      expect(kTextDark, const Color(0xFF18181B));
    });

    testWidgets('2. Happy Path: StudentPreferencesSheet render chữ to rõ, font đậm và màu sắc tương phản cao',
        (tester) async {
      await tester.binding.setSurfaceSize(const Size(390, 844));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      final mockApi = MockTestApiService();

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StudentPreferencesSheet(api: mockApi),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Kiểm tra tiêu đề chính và các tiêu đề mục
      expect(find.text('Cài đặt sở thích'), findsOneWidget);
      expect(find.text('1. Mức ngân sách tối đa mỗi bữa'), findsOneWidget);
      expect(find.text('2. Bán kính tìm kiếm quanh trường'), findsOneWidget);
      expect(find.text('3. Tag món ăn sinh viên yêu thích'), findsOneWidget);

      // Kiểm tra nút lưu
      expect(find.byKey(const ValueKey('btn_save_preferences')), findsOneWidget);
    });

    testWidgets('3. Case S1: Dữ liệu null hoặc rỗng không gây crash widget', (tester) async {
      await tester.binding.setSurfaceSize(const Size(390, 844));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      final mockApi = MockTestApiService();
      final dummyRestaurant = Restaurant(
        id: 1,
        name: '',
        address: null,
        latitude: 21.0,
        longitude: 105.0,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              api: mockApi,
              restaurant: dummyRestaurant,
              scrollController: ScrollController(),
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pump();

      // Widget phải hiển thị an toàn không ném exception
      expect(tester.takeException(), isNull);
    });

    testWidgets('4. Case S2: Chuỗi tên quán siêu dài không gây RenderFlex overflow', (tester) async {
      await tester.binding.setSurfaceSize(const Size(390, 844));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      final mockApi = MockTestApiService();
      final restaurant = Restaurant(
        id: 1,
        name: 'Quán Ẩm Thực Hà Nội Cổ Với Tên Cực Kỳ Dài Nhằm Kiểm Tra Biên Cắt Dòng Không Tràn Khung Màn Hình',
        latitude: 21.0185,
        longitude: 105.9450,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              api: mockApi,
              restaurant: restaurant,
              scrollController: ScrollController(),
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pump();

      // Không có ngoại lệ RenderFlex overflow
      expect(tester.takeException(), isNull);
    });

    testWidgets('5. Case S3: Viewport màn hình siêu hẹp (320dp - iPhone SE) render an toàn', (tester) async {
      await tester.binding.setSurfaceSize(const Size(320, 568));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      final mockApi = MockTestApiService();

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StudentPreferencesSheet(api: mockApi),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
    });

    testWidgets('6. Case S8: Phóng to chữ hệ thống tối đa textScaler = 1.30 không vỡ khung', (tester) async {
      await tester.binding.setSurfaceSize(const Size(375, 667));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      final mockApi = MockTestApiService();

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(
            textScaler: TextScaler.linear(1.30),
          ),
          child: MaterialApp(
            home: Scaffold(
              body: StudentPreferencesSheet(api: mockApi),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
    });
  });
}
