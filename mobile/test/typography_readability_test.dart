import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/app.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/shell/main_shell.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/theme/app_typography.dart';
import 'package:mobile/widgets/auth_form_modal.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';
import 'package:mobile/widgets/restaurant_menu_widget.dart';
import 'package:mobile/widgets/student_preferences_sheet.dart';
import 'package:shared_preferences/shared_preferences.dart';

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

  group('Typography Readability & Font Unification Tests (REQ-104)', () {
    ApiService makeStubApi() {
      return ApiService(
        client: MockClient((req) async {
          final p = req.url.path;
          if (p.contains('curated-hub')) {
            return http.Response(
              '{"top3_quick_picks":[],"near_campus":[],"budget_picks":[]}',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          if (p.contains('weather')) {
            return http.Response(
              '{"temp_c":26.0,"condition":"Sunny","description":"Nắng nhẹ","icon":"01d","is_rainy":false}',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }),
      );
    }

    test('Happy path & S1/S2: appFont chuẩn hóa fontFamily, size, weight, letterSpacing và input sai', () {
      // Happy path: body 15 w400 -> BeVietnamPro, height 1.45
      final body = appFont(fontSize: 15, fontWeight: FontWeight.w400);
      expect(body.fontFamily, kAppFontFamily);
      expect(body.fontSize, 15.0);
      expect(body.fontWeight, FontWeight.w400);
      expect(body.height, 1.45);

      // S2: Biên fontSize
      expect(appFont(fontSize: 11.99).fontSize, 12.0);
      expect(appFont(fontSize: 12.0).fontSize, 12.0);
      expect(appFont(fontSize: 12.5).fontSize, 13.0);
      expect(appFont(fontSize: 16.5).fontSize, 16.0);
      expect(appFont(fontSize: 48.0).fontSize, 48.0);
      expect(appFont(fontSize: 48.0).height, 1.3);

      // S2: Biên fontWeight (cap w800/w900 -> w700)
      expect(appFont(fontWeight: FontWeight.w700).fontWeight, FontWeight.w700);
      expect(appFont(fontWeight: FontWeight.w800).fontWeight, FontWeight.w700);
      expect(appFont(fontWeight: FontWeight.w900).fontWeight, FontWeight.w700);
      expect(appFont(fontWeight: FontWeight.w400).fontWeight, FontWeight.w400);

      // letterSpacing âm ở chữ nhỏ bị đưa về 0; chữ lớn hoặc số dương giữ nguyên
      expect(appFont(fontSize: 13, letterSpacing: -0.3).letterSpacing, 0.0);
      expect(appFont(fontSize: 26, letterSpacing: -0.3).letterSpacing, -0.3);
      expect(appFont(fontSize: 13, letterSpacing: 0.5).letterSpacing, 0.5);

      // S1/S2: Không truyền gì -> mặc định 15 / w400; 0/âm/NaN -> 12, không throw; giữ height truyền vào
      final empty = appFont();
      expect(empty.fontFamily, kAppFontFamily);
      expect(empty.fontSize, 15.0);
      expect(empty.fontWeight, FontWeight.w400);

      expect(appFont(fontSize: 0).fontSize, 12.0);
      expect(appFont(fontSize: -5).fontSize, 12.0);
      expect(appFont(fontSize: double.nan).fontSize, 12.0);
      expect(appFont(fontSize: double.infinity).fontSize, 12.0);
      expect(appFont(fontSize: 15, height: 1.25).height, 1.25);

      // Không tác dụng phụ: giữ nguyên color & decoration
      const customColor = Color(0xFF112233);
      final styled = appFont(
        fontSize: 15,
        color: customColor,
        decoration: TextDecoration.underline,
      );
      expect(styled.color, customColor);
      expect(styled.decoration, TextDecoration.underline);
    });

    testWidgets('ThemeData dùng TextTheme BeVietnamPro với mọi slot >= 12 và <= w700', (tester) async {
      await tester.pumpWidget(Ptc1App(apiService: makeStubApi()));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 200));

      final materialApp = tester.widget<MaterialApp>(find.byType(MaterialApp));
      final theme = materialApp.theme!;
      final tt = theme.textTheme;

      expect(tt.bodyMedium?.fontFamily, 'BeVietnamPro');
      expect(tt.bodyMedium?.fontSize, 15.0);
      expect(tt.bodyMedium?.fontWeight, FontWeight.w400);
      expect(tt.bodyMedium?.height, 1.45);
      expect((theme.appBarTheme.titleTextStyle?.fontWeight?.value ?? 0) <= 700, isTrue);

      final allStyles = <TextStyle?>[
        tt.displayLarge,
        tt.displayMedium,
        tt.displaySmall,
        tt.headlineLarge,
        tt.headlineMedium,
        tt.headlineSmall,
        tt.titleLarge,
        tt.titleMedium,
        tt.titleSmall,
        tt.bodyLarge,
        tt.bodyMedium,
        tt.bodySmall,
        tt.labelLarge,
        tt.labelMedium,
        tt.labelSmall,
      ];
      for (final s in allStyles) {
        expect(s, isNotNull);
        expect(s!.fontFamily, 'BeVietnamPro');
        expect((s.fontSize ?? 0) >= 12.0, isTrue);
        expect((s.fontWeight?.value ?? 0) <= 700, isTrue);
      }
    });

    test('Static guard: lib/ không còn GoogleFonts, Nunito, fontSize < 12 hay w800/w900; pubspec không còn google_fonts', () {
      final libDir = Directory('lib');
      expect(libDir.existsSync(), isTrue);

      final dartFiles = libDir
          .listSync(recursive: true)
          .whereType<File>()
          .where((f) => f.path.endsWith('.dart'))
          .toList();
      expect(dartFiles, isNotEmpty);

      final smallFontRegex = RegExp(r'\bfontSize:\s*([0-9]|1[01])(\.\d+)?\b');
      final heavyWeightRegex = RegExp(r'\bFontWeight\.w[89]00\b');
      final fontFamilyRegex = RegExp(r'''fontFamily:\s*['"]([^'"]+)['"]''');

      for (final file in dartFiles) {
        final content = file.readAsStringSync();
        expect(content.contains('GoogleFonts'), isFalse, reason: 'Found GoogleFonts in ${file.path}');
        expect(heavyWeightRegex.hasMatch(content), isFalse, reason: 'Found w800/w900 in ${file.path}');
        expect(smallFontRegex.hasMatch(content), isFalse, reason: 'Found fontSize < 12 in ${file.path}');

        for (final match in fontFamilyRegex.allMatches(content)) {
          expect(
            match.group(1),
            'BeVietnamPro',
            reason: 'Unexpected fontFamily ${match.group(1)} in ${file.path}',
          );
        }
      }

      final pubspec = File('pubspec.yaml').readAsStringSync();
      expect(pubspec.contains('google_fonts'), isFalse);
      expect(pubspec.contains('Nunito'), isFalse);
      expect(pubspec.contains('family: BeVietnamPro'), isTrue);
      expect(pubspec.contains('assets/fonts/BeVietnamPro-Regular.ttf'), isTrue);
    });

    testWidgets('Case S2: Ptc1App kẹp textScaler ở biên 0.8 -> 1.0, 1.3 -> 1.3 và 2.0 -> 1.3', (tester) async {
      for (final entry in [(0.8, 10.0), (1.3, 13.0), (2.0, 13.0)]) {
        double? scaledTen;
        await tester.pumpWidget(
          MediaQuery(
            data: MediaQueryData(textScaler: TextScaler.linear(entry.$1)),
            child: Ptc1App(apiService: makeStubApi()),
          ),
        );
        await tester.pump();
        final homeContext = tester.element(find.byType(MainShell));
        scaledTen = MediaQuery.textScalerOf(homeContext).scale(10.0);
        expect(scaledTen, closeTo(entry.$2, 0.01));
      }
    });

    testWidgets('Overflow guard: MainShell, Home, Explore, Search, Auth, Onboarding ở 360x640 scale 1.0 và 1.3', (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = makeStubApi();

      for (final scale in [1.0, 1.3]) {
        final widgets = <Widget>[
          MainShell(apiService: api),
          Scaffold(body: HomeScreen(api: api, onRequireLogin: () {})),
          Scaffold(body: ExploreScreen(api: api, onRequireLogin: () {})),
          SearchScreen(api: api, onRequireLogin: () {}),
          Scaffold(body: AuthFormModal(api: api, onSuccess: (_) {})),
          OnboardingSurveyDialog(api: api, userId: 1, onCompleted: () {}),
        ];

        for (final w in widgets) {
          await tester.pumpWidget(
            MediaQuery(
              data: MediaQueryData(textScaler: TextScaler.linear(scale)),
              child: MaterialApp(home: w),
            ),
          );
          await tester.pump();
          await tester.pump(const Duration(milliseconds: 100));
          expect(
            tester.takeException(),
            isNull,
            reason: 'Overflow in ${w.runtimeType} at scale $scale',
          );
        }
      }
    });

    testWidgets('Case S2: Chuỗi tiếng Việt dài (~120 ký tự) kèm emoji 🍜🔥 không tràn ở 360x640 scale 1.3', (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      const longName =
          'Quán Bún Bò Huế Gia Truyền Phố Cổ Trâu Quỳ Đặc Biệt Đậm Đà Hương Vị Xứ Huế Ngon Chuẩn Vị Sinh Viên 🍜🔥';
      final longDishRestaurant = Restaurant(
        id: 99,
        name: longName,
        address: 'Số 123 Đường Ngô Xuân Quảng, Thị trấn Trâu Quỳ, Huyện Gia Lâm, Hà Nội',
        latitude: 21.0055,
        longitude: 105.9325,
        rating: 4.9,
      );

      final api = ApiService(
        client: MockClient((req) async {
          if (req.url.path.contains('dishes')) {
            return http.Response(
              '[{"id":1,"restaurant_id":99,"name":"$longName","price":45000,"calories":520,"best_seller":true,"spicy_level":2}]',
              200,
              headers: {'content-type': 'application/json'},
            );
          }
          return http.Response('[]', 200, headers: {'content-type': 'application/json'});
        }),
      );

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: RestaurantMenuWidget(
                api: api,
                restaurant: longDishRestaurant,
                scrollController: ScrollController(),
                onRequireLogin: () {},
              ),
            ),
          ),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 200));

      expect(find.textContaining('🍜🔥'), findsWidgets);
      expect(tester.takeException(), isNull);
    });
  });
}
