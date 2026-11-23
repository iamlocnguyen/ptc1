import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/notification_screen.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/screens/welcome_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:shared_preferences/shared_preferences.dart';

ApiService _createStubApi({List<Map<String, dynamic>> restaurantsJson = const []}) {
  final client = MockClient((request) async {
    if (request.url.path.contains('restaurants')) {
      return http.Response(
        jsonEncode(restaurantsJson),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    return http.Response(
      jsonEncode([]),
      200,
      headers: {'content-type': 'application/json'},
    );
  });
  return ApiService(client: client);
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('REQ-063: Screens Animation Integration Tests', () {
    testWidgets(
      'Happy Path 1: WelcomeScreen integrates StaggeredFadeSlide & PressableScale and preserves button callbacks',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(412, 915);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });

        int startTaps = 0;
        int loginTaps = 0;

        await tester.pumpWidget(
          MaterialApp(
            home: WelcomeScreen(
              onStart: () => startTaps++,
              onLogin: () => loginTaps++,
            ),
          ),
        );

        expect(find.byType(StaggeredFadeSlide), findsNWidgets(5));
        expect(find.byType(PressableScale), findsNWidgets(2));

        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);

        await tester.tap(find.byType(ElevatedButton));
        await tester.pumpAndSettle();
        await tester.tap(find.byType(OutlinedButton));
        await tester.pumpAndSettle();

        expect(startTaps, 1);
        expect(loginTaps, 1);
      },
    );

    testWidgets(
      'Happy Path 2: NutritionSurveyScreen integrates StaggeredFadeSlide & PressableScale and settles cleanly',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          MaterialApp(
            home: NutritionSurveyScreen(api: _createStubApi()),
          ),
        );

        expect(find.byType(StaggeredFadeSlide), findsNWidgets(2));
        expect(find.byType(PressableScale), findsOneWidget);

        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Happy Path 3: SearchScreen integrates StaggeredFadeSlide & PressableScale on search results',
      (WidgetTester tester) async {
        final restaurants = [
          Restaurant(
            id: 1,
            name: 'Phở Gia Truyền',
            address: 'Trâu Quỳ, Gia Lâm',
            latitude: 21.01,
            longitude: 105.93,
          ),
          Restaurant(
            id: 2,
            name: 'Bún Chả Phố Cổ',
            address: 'Đặng Xá, Gia Lâm',
            latitude: 21.02,
            longitude: 105.94,
          ),
        ];

        final restaurantsJson = [
          {
            'id': 1,
            'name': 'Phở Gia Truyền',
            'address': 'Trâu Quỳ, Gia Lâm',
            'latitude': 21.01,
            'longitude': 105.93,
          },
          {
            'id': 2,
            'name': 'Bún Chả Phố Cổ',
            'address': 'Đặng Xá, Gia Lâm',
            'latitude': 21.02,
            'longitude': 105.94,
          },
        ];

        await tester.pumpWidget(
          MaterialApp(
            home: SearchScreen(
              api: _createStubApi(restaurantsJson: restaurantsJson),
              onRequireLogin: () {},
              initialRestaurants: restaurants,
              initialQuery: 'Phở',
            ),
          ),
        );

        await tester.pumpAndSettle();

        expect(find.text('Phở Gia Truyền'), findsOneWidget);
        expect(find.byType(StaggeredFadeSlide), findsOneWidget);
        expect(find.byType(PressableScale), findsWidgets);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Edge/Error S1-S3: SearchScreen with non-matching query and NotificationScreen empty state settle cleanly',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          MaterialApp(
            home: SearchScreen(
              api: _createStubApi(),
              onRequireLogin: () {},
              initialRestaurants: const [],
              initialQuery: 'khong_ton_tai_xyz',
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.byType(StaggeredFadeSlide), findsNothing);
        expect(tester.takeException(), isNull);

        await tester.pumpWidget(
          MaterialApp(
            home: NotificationScreen(api: _createStubApi()),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.byType(StaggeredFadeSlide), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Error/Accessibility S4-S5: WelcomeScreen with disableAnimations=true renders and handles taps without opacity lock',
      (WidgetTester tester) async {
        tester.view.physicalSize = const Size(412, 915);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });

        int startTaps = 0;

        await tester.pumpWidget(
          MediaQuery(
            data: const MediaQueryData(disableAnimations: true),
            child: MaterialApp(
              home: WelcomeScreen(
                onStart: () => startTaps++,
              ),
            ),
          ),
        );

        await tester.pump();
        expect(find.byType(ElevatedButton), findsOneWidget);

        await tester.tap(find.byType(ElevatedButton));
        await tester.pump();
        expect(startTaps, 1);
        expect(tester.takeException(), isNull);
      },
    );
  });
}
