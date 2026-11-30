import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/shell/main_shell.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:mobile/widgets/hero_tags.dart';
import 'package:mobile/widgets/restaurant_image.dart';
import 'package:shared_preferences/shared_preferences.dart';

ApiService _makeMotionStubApi({bool slowLuckyPick = false}) {
  final client = MockClient((request) async {
    final path = request.url.path;
    if (path.contains('lucky-pick')) {
      if (slowLuckyPick) {
        await Future<void>.delayed(const Duration(milliseconds: 250));
      }
      return http.Response(
        jsonEncode({
          'restaurant': {
            'id': 1,
            'name': 'Quán Phở Motion',
            'address': '12 Trâu Quỳ, Gia Lâm',
            'latitude': 21.0055,
            'longitude': 105.9325,
            'is_sponsor': true,
            'rating': 4.8,
            'reviews_count': 42,
            'is_active': true,
          },
          'quote': 'Hợp tiết trời hôm nay!',
        }),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    if (path.contains('curated-hub')) {
      return http.Response(
        jsonEncode({
          'top3_quick_picks': [
            {
              'id': 1,
              'name': 'Quán Phở Motion',
              'address': '12 Trâu Quỳ',
              'latitude': 21.0055,
              'longitude': 105.9325,
              'is_sponsor': true,
              'rating': 4.8,
              'reviews_count': 42,
              'is_active': true,
            },
          ],
          'nutrition_picks': [],
          'critic_picks': [],
          'budget_picks': [],
        }),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    if (path.contains('dishes')) {
      return http.Response(
        jsonEncode([
          {
            'id': 101,
            'restaurant_id': 1,
            'name': 'Phở bò tái chín',
            'price': 45000,
            'calories': 420,
            'protein_g': 28,
            'carbs_g': 48,
            'fat_g': 12,
            'is_available': true,
          },
        ]),
        200,
        headers: {'content-type': 'application/json'},
      );
    }
    if (path.contains('reviews')) {
      return http.Response(jsonEncode([]), 200, headers: {'content-type': 'application/json'});
    }
    if (path.contains('weather')) {
      return http.Response(
        jsonEncode({
          'temperature': 24.0,
          'feels_like': 24.0,
          'humidity': 70.0,
          'condition': 'CLOUDS',
          'description': 'Mát mẻ',
          'icon': '02d',
          'latitude': 21.0055,
          'longitude': 105.9325,
          'location_name': 'Gia Lâm',
          'is_live': true,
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

  group('REQ-096: Editorial Motion System (S1-S11)', () {
    test('S1 & S6: HeroTags sinh tag duy nhất theo scope/id/index', () {
      final t1 = HeroTags.restaurantImage(1, scope: HeroScopes.homeNearby, index: 0);
      final t2 = HeroTags.restaurantImage(1, scope: HeroScopes.homeNearby, index: 1);
      final t3 = HeroTags.restaurantImage(1, scope: HeroScopes.exploreFeatured, index: 0);
      expect({t1, t2, t3}.length, 3);
    });

    testWidgets('S6 & S1: Nhiều Hero cùng restaurantId khác scope bay sang RestaurantDetailScreen không lỗi trùng tag', (tester) async {
      final res = Restaurant(
        id: 1,
        name: 'Quán Phở Motion',
        address: 'Trâu Quỳ, Gia Lâm',
        latitude: 21.0055,
        longitude: 105.9325,
        rating: 4.8,
      );
      final api = _makeMotionStubApi();
      final tagA = HeroTags.restaurantImage(1, scope: HeroScopes.homeNearby, index: 0);
      final tagB = HeroTags.restaurantImage(1, scope: HeroScopes.exploreFeatured, index: 0);

      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (context) => Scaffold(
              body: Column(
                children: [
                  GestureDetector(
                    key: const ValueKey('open_card_a'),
                    onTap: () => Navigator.of(context).push(
                      AppPageRoutes.hero(
                        RestaurantDetailScreen(
                          api: api,
                          restaurant: res,
                          heroTag: tagA,
                        ),
                      ),
                    ),
                    child: RestaurantImage(
                      restaurant: res,
                      width: 80,
                      height: 80,
                      heroTag: tagA,
                    ),
                  ),
                  RestaurantImage(
                    restaurant: res,
                    width: 80,
                    height: 80,
                    heroTag: tagB,
                  ),
                ],
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const ValueKey('open_card_a')));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.byType(SliverAppBar), findsOneWidget);
      expect(find.byKey(const ValueKey('detail_report_btn')), findsOneWidget);
      expect(find.byKey(const ValueKey('detail_back_btn')), findsOneWidget);
      // Không nhân đôi tên quán ở FlexibleSpaceBar.title (S9)
      expect(find.text(res.displayName), findsOneWidget);
    });

    testWidgets('S2 & S9: SliverAppBar parallax khi cuộn vẫn giữ nút Back/Report và không tràn 360px', (tester) async {
      tester.view.physicalSize = const Size(360, 740);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = Restaurant(
        id: 1,
        name: 'Quán Phở Motion',
        address: 'Trâu Quỳ, Gia Lâm',
        latitude: 21.0055,
        longitude: 105.9325,
        rating: 4.8,
      );

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            api: _makeMotionStubApi(),
            restaurant: res,
            heroTag: null, // S1: null heroTag không crash
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.drag(find.byType(CustomScrollView), const Offset(0, -300));
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('detail_report_btn')), findsOneWidget);
      expect(find.byKey(const ValueKey('detail_back_btn')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S2, S7 & S9: MainShell chuyển 4 tab mượt, giữ IndexedStack, sliding indicator hoạt động ở 360px', (tester) async {
      tester.view.physicalSize = const Size(360, 760);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        MaterialApp(
          home: MainShell(apiService: _makeMotionStubApi()),
        ),
      );
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      final indicatorFinder = find.byKey(const ValueKey('nav_sliding_indicator'));
      expect(indicatorFinder, findsOneWidget);
      final left0 = tester.widget<AnimatedPositioned>(indicatorFinder).left!;

      await tester.tap(find.text('Khám phá'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      final left1 = tester.widget<AnimatedPositioned>(indicatorFinder).left!;
      expect(left1, greaterThan(left0));

      await tester.tap(find.text('Cá nhân'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      final left3 = tester.widget<AnimatedPositioned>(indicatorFinder).left!;
      expect(left3, greaterThan(left1));
      expect(tester.takeException(), isNull);
    });

    testWidgets('S8: ShimmerLoadingWrapper và Reduce Motion hoàn tất pumpAndSettle() an toàn', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                ShimmerLoadingWrapper(
                  isLoading: true,
                  repeat: true,
                  child: SizedBox(width: 120, height: 24),
                ),
                MediaQuery(
                  data: MediaQueryData(disableAnimations: true),
                  child: StaggeredFadeSlide(
                    index: 2,
                    child: Text('Reduced'),
                  ),
                ),
              ],
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Reduced'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S7: _GachaLuckyDialog đóng giữa chừng khi đang quay không lỗi setState sau dispose', (tester) async {
      final api = _makeMotionStubApi(slowLuckyPick: true);
      await tester.pumpWidget(
        MaterialApp(
          home: ExploreScreen(
            api: api,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Lắc ngay'));
      await tester.pump(const Duration(milliseconds: 50));
      expect(find.byKey(const ValueKey('gacha-wheel')), findsOneWidget);

      // Đóng dialog ngay trong lúc API chưa trả về
      await tester.tap(find.byIcon(Icons.close_rounded));
      await tester.pumpAndSettle();
      await tester.pump(const Duration(milliseconds: 350));
      expect(tester.takeException(), isNull);
    });
  });
}
