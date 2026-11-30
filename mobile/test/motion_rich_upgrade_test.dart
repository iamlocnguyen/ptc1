import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/user_history_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:mobile/widgets/editorial/editorial_image.dart';
import 'package:mobile/widgets/editorial/editorial_surface.dart';
import 'package:mobile/widgets/map/google_maps_pin.dart';
import 'package:mobile/widgets/report_restaurant_dialog.dart';
import 'package:mobile/widgets/restaurant_reviews_section.dart';
import 'package:shared_preferences/shared_preferences.dart';

// PNG 1x1 trong suốt hợp lệ để test EditorialImage với MemoryImage đồng bộ.
final Uint8List _kTransparent1x1Png = Uint8List.fromList(const [
  0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D,
  0x49, 0x48, 0x44, 0x52, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
  0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4, 0x89, 0x00, 0x00, 0x00,
  0x0A, 0x49, 0x44, 0x41, 0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
  0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00, 0x00, 0x00, 0x00, 0x49,
  0x45, 0x4E, 0x44, 0xAE, 0x42, 0x60, 0x82,
]);

ApiService _makeRichMotionStubApi({int historyCount = 0}) {
  final client = MockClient((request) async {
    final path = request.url.path;
    if (path.contains('/history')) {
      final items = List.generate(
        historyCount,
        (i) => {
          'id': i + 1,
          'restaurant_id': 100 + i,
          'restaurant_name': 'Quán Lịch Sử ${i + 1}',
          'restaurant_address': 'Gia Lâm, Hà Nội',
          'action_type': i.isEven ? 'view' : 'click_route',
          'created_at': '2026-11-30T10:00:00Z',
        },
      );
      return http.Response(
        jsonEncode(items),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    if (path.contains('/reviews')) {
      return http.Response(
        jsonEncode({
          'restaurant_id': 1,
          'average_rating': 4.5,
          'reviews_count': 3,
          'reviews': [
            {
              'id': 1,
              'restaurant_id': 1,
              'user_id': 10,
              'user_name': 'Minh Anh',
              'rating': 5,
              'comment': 'Nước dùng đậm đà',
              'created_at': '2026-11-30T09:00:00Z',
              'updated_at': '2026-11-30T09:00:00Z',
            },
            {
              'id': 2,
              'restaurant_id': 1,
              'user_id': 11,
              'user_name': 'Quang Huy',
              'rating': 4,
              'comment': 'Phục vụ nhanh',
              'created_at': '2026-11-29T09:00:00Z',
              'updated_at': '2026-11-29T09:00:00Z',
            },
            {
              'id': 3,
              'restaurant_id': 1,
              'user_id': 12,
              'user_name': 'Lan Chi',
              'rating': 4,
              'comment': 'Sạch sẽ',
              'created_at': '2026-11-28T09:00:00Z',
              'updated_at': '2026-11-28T09:00:00Z',
            },
          ],
        }),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    return http.Response(jsonEncode([]), 200, headers: {'content-type': 'application/json'});
  });
  return ApiService(client: client);
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('REQ-098: Editorial Rich Motion Test Suite (S1-S11)', () {
    testWidgets(
      'S1 & S6: EditorialSurface chỉ bọc PressableScale khi onTap != null & pressable == true',
      (WidgetTester tester) async {
        int taps = 0;
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: Column(
                children: [
                  const EditorialSurface(
                    child: Text('Static'),
                  ),
                  EditorialSurface(
                    onTap: () => taps++,
                    child: const Text('Pressable'),
                  ),
                  EditorialSurface(
                    onTap: () => taps++,
                    pressable: false,
                    child: const Text('NonPressableTap'),
                  ),
                ],
              ),
            ),
          ),
        );

        expect(find.byType(PressableScale), findsOneWidget);
        expect(find.byType(InkWell), findsNWidgets(2));

        await tester.tap(find.text('Pressable'));
        await tester.tap(find.text('NonPressableTap'));
        await tester.pumpAndSettle();
        expect(taps, 2);
      },
    );

    testWidgets(
      'S2 & S1: AnimatedProgressBar và AnimatedCounter kẹp giá trị NaN/âm/vượt ngưỡng an toàn',
      (WidgetTester tester) async {
        expect(AnimatedProgressBar.clampProgress(-0.5), 0.0);
        expect(AnimatedProgressBar.clampProgress(1.8), 1.0);
        expect(AnimatedProgressBar.clampProgress(double.nan), 0.0);
        expect(AnimatedProgressBar.clampProgress(double.infinity), 0.0);

        await tester.pumpWidget(
          const MaterialApp(
            home: Scaffold(
              body: Column(
                children: [
                  AnimatedCounter(value: 22.4, fractionDigits: 1),
                  AnimatedCounter(value: double.nan, fractionDigits: 1),
                  AnimatedProgressBar(value: -1.0),
                  AnimatedProgressBar(value: 2.0),
                  AnimatedProgressBar(value: double.nan),
                ],
              ),
            ),
          ),
        );

        // Giá trị đích hiển thị ngay sau pump đầu trong môi trường test
        expect(find.text('22.4'), findsOneWidget);
        expect(find.text('0.0'), findsOneWidget);
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'S6 & S8: EditorialImage & PulseBadge settles sạch với pumpAndSettle và fallback an toàn',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: Column(
                children: [
                  const EditorialImage(imageUrl: null, width: 64, height: 64),
                  EditorialImage(
                    imageProvider: MemoryImage(_kTransparent1x1Png),
                    width: 64,
                    height: 64,
                  ),
                  const PulseBadge(
                    active: true,
                    child: CircleAvatar(radius: 4),
                  ),
                  const PulseBadge(
                    active: false,
                    child: CircleAvatar(radius: 4),
                  ),
                ],
              ),
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('editorial_image_fallback')), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'S7: ShakeOnError rung nhiều lần giữ nguyên focus TextField, nội dung và dispose sạch',
      (WidgetTester tester) async {
        final shakeKey = GlobalKey<ShakeOnErrorState>();
        final focusNode = FocusNode();
        final textCtrl = TextEditingController();

        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: ShakeOnError(
                key: shakeKey,
                child: TextField(
                  controller: textCtrl,
                  focusNode: focusNode,
                ),
              ),
            ),
          ),
        );

        await tester.tap(find.byType(TextField));
        await tester.enterText(find.byType(TextField), 'Ghi chú báo cáo');
        await tester.pump();
        expect(focusNode.hasFocus, isTrue);

        shakeKey.currentState!.shake();
        await tester.pump(const Duration(milliseconds: 80));
        shakeKey.currentState!.shake();
        await tester.pumpAndSettle();

        expect(focusNode.hasFocus, isTrue);
        expect(textCtrl.text, 'Ghi chú báo cáo');

        // Unmount khi controller đã dừng -> không lỗi "Ticker was not disposed"
        await tester.pumpWidget(const SizedBox.shrink());
        expect(tester.takeException(), isNull);

        focusNode.dispose();
        textCtrl.dispose();
      },
    );

    testWidgets(
      'S2 & S11: UserHistoryScreen với 25 bản ghi chỉ gắn StaggeredFadeSlide cho <= 8 item đầu',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(360, 780);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });

        final user = RoleLoginResponse(
          id: 1,
          email: 'user@ptc1.vn',
          role: 'user',
          sessionId: 'sess-history-1',
          fullName: 'Tester',
        );

        await tester.pumpWidget(
          MaterialApp(
            home: UserHistoryScreen(
              api: _makeRichMotionStubApi(historyCount: 25),
              currentUser: user,
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.byType(StaggeredFadeSlide).evaluate().length, lessThanOrEqualTo(8));
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'S6, S7 & S11: RestaurantReviewsSection, GoogleMapsPinWidget (60 pin) & ReportRestaurantDialog an toàn tại 360px',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(360, 780);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });

        final restaurant = Restaurant(
          id: 1,
          name: 'Phở Editorial',
          latitude: 21.0055,
          longitude: 105.9325,
          rating: 4.5,
          reviewsCount: 3,
        );
        final user = RoleLoginResponse(
          id: 9,
          email: 'u@ptc1.vn',
          role: 'user',
          sessionId: 'sess-review-9',
          fullName: 'Người Dùng',
        );

        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: SingleChildScrollView(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    RestaurantReviewsSection(
                      api: _makeRichMotionStubApi(),
                      restaurant: restaurant,
                      currentUser: user,
                    ),
                    Wrap(
                      children: List.generate(
                        60,
                        (i) => GoogleMapsPinWidget(
                          pinColor: const Color(0xFF111111),
                          isSelected: i == 0,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.byType(AnimatedProgressBar), findsNWidgets(5));
        expect(find.byType(AnimatedCounter), findsOneWidget);

        // Chạm chọn sao số 2 -> nảy sao mượt
        await tester.tap(find.byIcon(Icons.star_rounded).at(6));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);

        // Kiểm tra ReportRestaurantDialog rung lỗi khi chọn OTHER mà ghi chú < 5 ký tự
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: Builder(
                builder: (ctx) => Center(
                  child: ElevatedButton(
                    onPressed: () => showReportRestaurantDialog(
                      context: ctx,
                      restaurant: restaurant,
                      api: _makeRichMotionStubApi(),
                      currentUser: user,
                    ),
                    child: const Text('OpenReport'),
                  ),
                ),
              ),
            ),
          ),
        );
        await tester.tap(find.text('OpenReport'));
        await tester.pumpAndSettle();
        await tester.tap(find.byKey(const ValueKey('report_type_OTHER')));
        await tester.pumpAndSettle();
        await tester.tap(find.byKey(const ValueKey('report_submit_btn')));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'S8: Toàn bộ primitive mới tôn trọng disableAnimations = true',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          const MediaQuery(
            data: MediaQueryData(disableAnimations: true),
            child: MaterialApp(
              home: Scaffold(
                body: EditorialSheetEntrance(
                  child: Column(
                    children: [
                      AnimatedCounter(value: 99),
                      AnimatedProgressBar(value: 0.7),
                      PulseBadge(active: true, child: SizedBox(width: 8, height: 8)),
                      AnimatedChipScale(selected: true, child: Text('Chip')),
                      ShakeOnError(child: Text('Form')),
                    ],
                  ),
                ),
              ),
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.text('99'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
