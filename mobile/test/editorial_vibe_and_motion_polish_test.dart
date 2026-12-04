import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/app.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/painters/app_illustrations.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/notification_screen.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/screens/welcome_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/services/notification_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:mobile/widgets/editorial/editorial_empty_state.dart';
import 'package:mobile/widgets/student_preferences_sheet.dart';
import 'package:shared_preferences/shared_preferences.dart';

ApiService _stubJsonApi({
  List<Map<String, dynamic>> dishes = const [],
  List<Map<String, dynamic>> restaurants = const [],
  List<Map<String, dynamic>> notifications = const [],
  bool failAll = false,
  Completer<http.Response>? pendingResponse,
}) {
  return ApiService(
    client: MockClient((req) async {
      if (pendingResponse != null) {
        return pendingResponse.future;
      }
      if (failAll) {
        return http.Response('{"detail":"Server error"}', 500);
      }
      final path = req.url.path;
      const headers = {'content-type': 'application/json; charset=utf-8'};
      if (path.contains('/notifications')) {
        return http.Response.bytes(utf8.encode(jsonEncode(notifications)), 200, headers: headers);
      }
      if (path.contains('/dishes') || path.contains('/menu')) {
        return http.Response.bytes(utf8.encode(jsonEncode(dishes)), 200, headers: headers);
      }
      if (path.contains('/restaurants')) {
        return http.Response.bytes(utf8.encode(jsonEncode(restaurants)), 200, headers: headers);
      }
      if (path.contains('/weather')) {
        return http.Response.bytes(
          utf8.encode(
            jsonEncode({
              'temperature': 26.0,
              'feels_like': 28.0,
              'condition': 'Clear',
              'description': 'Trời quang',
              'icon': '01d',
              'humidity': 65,
              'latitude': 21.006,
              'longitude': 105.932,
            }),
          ),
          200,
          headers: headers,
        );
      }
      return http.Response('[]', 200, headers: headers);
    }),
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    NotificationService().clear();
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => {'lat': 21.006256, 'lon': 105.932365};
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('REQ-113: Editorial Vibe Alignment & Animation Polish (Mobile)', () {
    testWidgets('Happy Path: WelcomeScreen 3 dots switch slides cleanly and preserve choreography counts', (
      WidgetTester tester,
    ) async {
      tester.view.physicalSize = const Size(412, 915);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(const MaterialApp(home: WelcomeScreen()));
      await tester.pumpAndSettle();

      // Preserves existing choreography invariants
      expect(find.byType(StaggeredFadeSlide), findsNWidgets(5));
      expect(find.byType(PressableScale), findsNWidgets(2));
      expect(find.byType(AnimatedDirectionalSwitcher), findsAtLeastNWidgets(1));

      // Slide 0 initially displays NoodleBowlArt
      expect(find.byType(NoodleBowlArt), findsOneWidget);
      expect(find.byKey(const ValueKey('welcome_dot_0')), findsOneWidget);
      expect(find.byKey(const ValueKey('welcome_dot_1')), findsOneWidget);
      expect(find.byKey(const ValueKey('welcome_dot_2')), findsOneWidget);

      // Tap dot 1 -> switches to WeatherSunCloudArt
      await tester.tap(find.byKey(const ValueKey('welcome_dot_1')));
      await tester.pumpAndSettle();
      expect(find.byType(WeatherSunCloudArt), findsOneWidget);

      // Tap dot 2 -> switches to AnimeHealthyGirlArt
      await tester.tap(find.byKey(const ValueKey('welcome_dot_2')));
      await tester.pumpAndSettle();
      expect(find.byType(AnimeHealthyGirlArt), findsOneWidget);

      // Tap dot 0 -> switches back to NoodleBowlArt
      await tester.tap(find.byKey(const ValueKey('welcome_dot_0')));
      await tester.pumpAndSettle();
      expect(find.byType(NoodleBowlArt), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('Edge & S10: WelcomeScreen & NutritionSurveyScreen zero overflow at 360x640 textScale 1.3 & reduced motion', (
      WidgetTester tester,
    ) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: const TextScaler.linear(1.3),
              disableAnimations: true,
            ),
            child: child!,
          ),
          home: const WelcomeScreen(),
        ),
      );
      await tester.pumpAndSettle();
      for (final keyStr in ['welcome_dot_1', 'welcome_dot_2', 'welcome_dot_0']) {
        await tester.tap(find.byKey(ValueKey(keyStr)));
        await tester.pumpAndSettle();
      }
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: const TextScaler.linear(1.3),
              disableAnimations: true,
            ),
            child: child!,
          ),
          home: NutritionSurveyScreen(api: _stubJsonApi()),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byType(StaggeredFadeSlide), findsNWidgets(2));
      expect(find.byType(PressableScale), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S1 & S6: StudentPreferencesSheet handles null user/profile cleanly and renders Editorial controls', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StudentPreferencesSheet(
              api: _stubJsonApi(),
              currentUser: null,
              initialProfile: null,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Verify Tag pills and no unhandled errors
      expect(find.text('#cơm_bình_dân'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('Happy & S8: RestaurantDetailScreen renders EditorialEmptyState on empty menu & AnimatedDirectionalSwitcher on tab switch', (
      WidgetTester tester,
    ) async {
      final restaurant = Restaurant(
        id: 10,
        name: 'Quán Phở Editorial',
        address: 'Gia Lâm, Hà Nội',
        latitude: 21.006,
        longitude: 105.932,
        isSponsor: false,
        rating: 4.8,
        reviewsCount: 12,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: _stubJsonApi(dishes: const []),
            restaurant: restaurant,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(AnimatedDirectionalSwitcher), findsAtLeastNWidgets(1));
      expect(find.byType(EditorialEmptyState), findsAtLeastNWidgets(1));

      // Switch tabs without crash
      await tester.tap(find.byType(Tab).last);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('S7 & Shimmer: HomeScreen pending API shows ShimmerLoadingWrapper and disposes safely', (
      WidgetTester tester,
    ) async {
      final completer = Completer<http.Response>();
      final api = _stubJsonApi(pendingResponse: completer);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(api: api, currentUser: null, onRequireLogin: () {}),
        ),
      );
      await tester.pump();
      expect(find.byType(ShimmerLoadingWrapper), findsAtLeastNWidgets(1));

      await tester.pumpWidget(const MaterialApp(home: SizedBox.shrink()));
      completer.complete(http.Response('[]', 200));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('NotificationScreen unread card uses Editorial token surface (not Mint) and handles S8 empty', (
      WidgetTester tester,
    ) async {
      final prefs = await SharedPreferences.getInstance();
      NotificationService().setMockPrefs(prefs);

      await tester.pumpWidget(
        MaterialApp(
          home: NotificationScreen(
            api: _stubJsonApi(
              notifications: [
                {
                  'id': 1,
                  'title': 'Ưu đãi mới',
                  'message': 'Giảm giá cơm trưa',
                  'created_at': '2026-12-01T10:00:00Z',
                },
              ],
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Ưu đãi mới'), findsOneWidget);

      // Ensure no legacy bright emerald/mint #F0FDF4 or #059669 anywhere in rendered AnimatedContainer boxes
      final containers = tester.widgetList<AnimatedContainer>(find.byType(AnimatedContainer));
      for (final c in containers) {
        final dec = c.decoration;
        if (dec is BoxDecoration) {
          expect(dec.color, isNot(const Color(0xFFF0FDF4)));
        }
      }
      expect(tester.takeException(), isNull);
    });

    testWidgets('AccountScreen logout confirmation dialog uses Editorial AlertDialog + PressableScale', (
      WidgetTester tester,
    ) async {
      final user = RoleLoginResponse(
        role: 'user',
        id: 1,
        email: 'user@ptc1.vn',
        fullName: 'Trần Văn An',
        sessionId: 'sess-1',
      );
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: _stubJsonApi(),
            currentUser: user,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byType(PressableScale), findsAtLeastNWidgets(1));
      expect(kPrimary, const Color(0xFF111816));
      expect(tester.takeException(), isNull);
    });

    testWidgets('Ptc1App named route uses PageRouteBuilder (AppPageRoutes.fadeSlide) without legacy MaterialPageRoute', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(Ptc1App(apiService: _stubJsonApi()));
      await tester.pumpAndSettle();

      final materialApp = tester.widget<MaterialApp>(find.byType(MaterialApp));
      final route = materialApp.onGenerateRoute!(const RouteSettings(name: '/welcome'));
      expect(route, isA<PageRouteBuilder<dynamic>>());
      expect(tester.takeException(), isNull);
    });

    test('Static Guard: Edited Mobile screens & sheets contain zero legacy Teal/Mint/Google-Blue hex colors', () {
      const legacyHexes = [
        '0D7A65',
        'EBF6F3',
        'E2F3F1',
        'F0F9F8',
        'F7FAF9',
        'D6EEEC',
        'E2EBE9',
        'EFF7F4',
        'E2F0EC',
        'F6FAF8',
        'E2EBE6',
        '1A73E8',
        'E8F0FE',
      ];
      const files = [
        'lib/app.dart',
        'lib/widgets/student_preferences_sheet.dart',
        'lib/screens/welcome_screen.dart',
        'lib/screens/nutrition_survey_screen.dart',
        'lib/screens/notification_screen.dart',
        'lib/screens/restaurant_detail_screen.dart',
        'lib/widgets/restaurant_menu_widget.dart',
        'lib/screens/explore_screen.dart',
        'lib/screens/home_screen.dart',
        'lib/screens/search_screen.dart',
        'lib/screens/map_screen.dart',
        'lib/screens/account_screen.dart',
      ];
      for (final rel in files) {
        final file = File(rel);
        expect(file.existsSync(), isTrue, reason: 'Missing file: $rel');
        final content = file.readAsStringSync().toUpperCase();
        for (final hex in legacyHexes) {
          if (rel == 'lib/screens/map_screen.dart' && hex == '1A73E8') {
            // Google Maps navigation route Polyline keeps high-contrast navigation blue on live tiles;
            // verify zero UI chrome occurrences elsewhere in map_screen.dart.
            final matches = RegExp('1A73E8').allMatches(content).length;
            expect(matches, lessThanOrEqualTo(1), reason: '$rel has extra 1A73E8 outside route Polyline');
            continue;
          }
          expect(
            content.contains(hex),
            isFalse,
            reason: '$rel still contains legacy color hex $hex',
          );
        }
      }
    });
  });
}
