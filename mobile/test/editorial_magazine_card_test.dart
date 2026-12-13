import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/utils/contextual_badge.dart';
import 'package:mobile/widgets/account_insights_sections.dart';
import 'package:mobile/widgets/editorial/contextual_badge_pill.dart';
import 'package:mobile/widgets/editorial/editorial_favorite_button.dart';
import 'package:mobile/widgets/editorial/editorial_magazine_card.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _MagazineHomeStubApi extends Fake implements ApiService {
  final List<Restaurant> restaurants;
  final Map<int, List<Dish>> dishesByRestaurant;

  _MagazineHomeStubApi({
    required this.restaurants,
    required this.dishesByRestaurant,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async => restaurants;

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async =>
      restaurants;

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async => restaurants;

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async => CurrentWeather(
        temperature: 24,
        condition: 'Clear',
        description: 'Trời quang',
        humidity: 60,
        latitude: 21.006,
        longitude: 105.932,
        locationName: 'Gia Lâm',
      );

  @override
  Future<ContextualRecommendation?> getContextualRecommendations({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
  }) async =>
      null;

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async =>
      dishesByRestaurant[restaurantId] ?? [];

  @override
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async => [];

  @override
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async => [];
}

UserHistoryItem _history(int id, int restaurantId, String name, {String action = 'view'}) {
  return UserHistoryItem(
    id: id,
    userId: 1,
    restaurantId: restaurantId,
    actionType: action,
    createdAt: '2026-12-05T10:00:00Z',
    restaurantName: name,
    restaurantRating: 4.7,
    restaurantReviewsCount: 15,
  );
}

void main() {
  setUpAll(() async {
    final loader = FontLoader('BeVietnamPro')
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-Regular.ttf'))
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-Medium.ttf'))
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-SemiBold.ttf'))
      ..addFont(rootBundle.load('assets/fonts/BeVietnamPro-Bold.ttf'));
    await loader.load();
  });

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => const {
          'lat': 21.006256,
          'lon': 105.932365,
        };
    FavoriteRestaurantsService().clearCache();
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('EditorialMagazineCard (S1-S11)', () {
    testWidgets(
        'Favourite grid card isolates 44x44 favorite button tap from card tap and avoids overflow at 360x640 scale 1.3',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      var cardTapped = 0;
      var favTapped = 0;

      final badge = ContextualBadgeResolver.resolve(
        BadgeSlot.favouriteDish,
        const BadgeInput(calories: 480),
      )!;

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: Padding(
                padding: const EdgeInsets.all(20),
                child: LayoutBuilder(
                  builder: (ctx, c) {
                    final tileW = (c.maxWidth - 12) / 2;
                    final cardData = MagazineCardData(
                      title: 'Bún bò Huế đặc biệt thập cẩm siêu nhiều thịt bò 🍜🔥',
                      imageUrl: null,
                      priceText: '45.000đ',
                      contextualBadge: badge,
                    );
                    final extent = EditorialMagazineCard.heightFor(
                      ctx,
                      MagazineCardVariant.favouriteGrid,
                      tileW,
                      items: [cardData],
                    );
                    return GridView.builder(
                      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: 2,
                        crossAxisSpacing: 12,
                        mainAxisSpacing: 14,
                        mainAxisExtent: extent,
                      ),
                      itemCount: 1,
                      itemBuilder: (_, __) => EditorialMagazineCard(
                        variant: MagazineCardVariant.favouriteGrid,
                        width: tileW,
                        height: extent,
                        onTap: () => cardTapped++,
                        topRightReservedWidth: 50,
                        topRightAction: EditorialFavoriteButton(
                          key: const ValueKey('mag_fav_btn'),
                          isFavorite: true,
                          surface: FavoriteButtonSurface.imageOverlay,
                          semanticsLabel: 'Bỏ yêu thích Bún bò Huế',
                          onTap: () => favTapped++,
                        ),
                        data: cardData,
                      ),
                    );
                  },
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const ValueKey('editorial_image_fallback')), findsOneWidget);
      expect(find.textContaining('45.000đ'), findsOneWidget);
      // REQ-123: ảnh sạch không chứa ContextualBadgePill; badge nằm trong footer dạng inline
      expect(
        find.descendant(
          of: find.byKey(const ValueKey('editorial_magazine_image_area')),
          matching: find.byType(ContextualBadgePill),
        ),
        findsNothing,
      );
      final footerBadgeFinder = find.descendant(
        of: find.byKey(const ValueKey('editorial_magazine_footer')),
        matching: find.byType(ContextualBadgePill),
      );
      expect(footerBadgeFinder, findsOneWidget);
      expect(tester.widget<ContextualBadgePill>(footerBadgeFinder).surface, BadgeSurface.inline);
      final imageRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_image_area')));
      final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')));
      final wrapRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_badge_price_wrap')));
      expect(imageRect.bottom, lessThanOrEqualTo(footerRect.top));
      expect(wrapRect.top, greaterThanOrEqualTo(footerRect.top));
      expect(wrapRect.bottom, lessThanOrEqualTo(footerRect.bottom));
      expect(tester.takeException(), isNull);

      // Tapping favorite button must NOT trigger card onTap
      await tester.tap(find.byKey(const ValueKey('mag_fav_btn')));
      await tester.pumpAndSettle();
      expect(favTapped, 1);
      expect(cardTapped, 0);

      // Tapping bottom center of card triggers card onTap ONLY
      final cardRect = tester.getRect(find.byType(EditorialMagazineCard));
      await tester.tapAt(Offset(cardRect.center.dx, cardRect.bottom - 16));
      await tester.pumpAndSettle();
      expect(cardTapped, 1);
      expect(favTapped, 1);
    });

    testWidgets('Explore wide and homeDish variants handle missing optional fields cleanly at textScale 1.3',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: Scaffold(
              body: ListView(
                padding: const EdgeInsets.all(16),
                children: const [
                  EditorialMagazineCard(
                    variant: MagazineCardVariant.exploreWide,
                    data: MagazineCardData(
                      title: 'Cơm tấm sườn bì chả trứng ốp la đặc biệt Gia Lâm',
                      priceText: '35.000đ',
                    ),
                  ),
                  SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: EditorialMagazineCard(
                      variant: MagazineCardVariant.homeDish,
                      data: MagazineCardData(
                        title: 'Phở bò tái chín nạm gầu đặc biệt',
                        priceText: '45.000đ',
                      ),
                    ),
                  ),
                  SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: EditorialMagazineCard(
                      variant: MagazineCardVariant.explore,
                      data: MagazineCardData(
                        title: 'Món chưa cập nhật giá',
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

      expect(find.text('35.000đ'), findsOneWidget);
      expect(find.text('45.000đ'), findsOneWidget);
      expect(find.text('0đ'), findsNothing);
      final images = tester.widgetList<Widget>(find.byKey(const ValueKey('editorial_magazine_image_area'))).length;
      expect(images, 3);
      for (var i = 0; i < images; i++) {
        final imgR = tester.getRect(find.byKey(const ValueKey('editorial_magazine_image_area')).at(i));
        final ftrR = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')).at(i));
        expect(imgR.bottom, lessThanOrEqualTo(ftrR.top));
      }
      expect(tester.takeException(), isNull);
    });

    testWidgets('HomeScreen renders enlarged top-image + white-footer dish strip cleanly at 360x640 scale 1.3',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final r = Restaurant(
        id: 51,
        name: 'Bún Chả Phố Cổ',
        address: 'Gia Lâm, Hà Nội',
        latitude: 21.006,
        longitude: 105.932,
        rating: 4.7,
        reviewsCount: 30,
        distanceKm: 0.4,
        isSponsor: true,
        recommendation: RestaurantRecommendation(
          score: 92,
          featuredDish: FeaturedDish(
            id: 501,
            name: 'Bún chả thịt nướng than hoa đặc biệt',
            price: 45000,
            bestSeller: true,
          ),
        ),
      );
      final api = _MagazineHomeStubApi(
        restaurants: [r],
        dishesByRestaurant: {
          51: [
            Dish(
              id: 501,
              restaurantId: 51,
              name: 'Bún chả thịt nướng than hoa đặc biệt',
              price: 45000,
              bestSeller: true,
            ),
            Dish(
              id: 502,
              restaurantId: 51,
              name: 'Nem cua bể giòn tan',
              price: 35000,
              bestSeller: false,
            ),
          ],
        },
      );

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
          child: MaterialApp(
            home: HomeScreen(api: api, onRequireLogin: () {}),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final dishCardFinder = find.byType(EditorialMagazineCard);
      expect(dishCardFinder, findsWidgets);
      final cardContext = tester.element(dishCardFinder.first);
      final box = tester.getSize(dishCardFinder.first);
      expect(box.width, 152);
      expect(
        box.height,
        EditorialMagazineCard.heightFor(cardContext, MagazineCardVariant.homeDish, 152),
      );
      final imgRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_image_area')).first);
      final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')).first);
      expect(imgRect.bottom, lessThanOrEqualTo(footerRect.top));
      expect(find.byKey(const ValueKey('home_dish_bestseller_fire_501')), findsNothing);
      expect(find.byIcon(Icons.local_fire_department_rounded), findsNothing);
      expect(find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });

  group('REQ-123 Inline Badge + Price below image in EditorialMagazineCard (S1-S11)', () {
    Future<void> pumpViewport(
      WidgetTester tester,
      Widget child, {
      double scale = 1.0,
    }) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });
      await tester.pumpWidget(
        MediaQuery(
          data: MediaQueryData(textScaler: TextScaler.linear(scale)),
          child: MaterialApp(home: Scaffold(body: child)),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets(
        'Happy path: ATTP / star / calories badges render inline below image alongside price on 222dp Explore card',
        (tester) async {
      const attpBadge = ContextualBadge(
        kind: BadgeKind.license,
        variants: ['ATTP'],
        semanticsLabel: 'Đạt chuẩn ATTP',
        icon: Icons.verified_outlined,
      );
      final starBadge = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreCritic,
        const BadgeInput(selectedByServer: true, rating: 4.8, reviewCount: 25),
      )!;
      final kcalBadge = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreNutrition,
        const BadgeInput(calories: 510),
      )!;

      final items = [
        const MagazineCardData(title: 'Bún riêu cua đồng', priceText: '45.000đ', contextualBadge: attpBadge),
        MagazineCardData(title: 'Phở bò tái lăn', priceText: '50.000đ', contextualBadge: starBadge),
        MagazineCardData(title: 'Cơm gạo lứt ức gà', priceText: '55.000đ', contextualBadge: kcalBadge),
      ];

      await pumpViewport(
        tester,
        ListView(
          padding: const EdgeInsets.all(16),
          children: [
            for (final d in items) ...[
              Align(
                alignment: Alignment.centerLeft,
                child: EditorialMagazineCard(variant: MagazineCardVariant.explore, data: d),
              ),
              const SizedBox(height: 12),
            ],
          ],
        ),
      );

      expect(
        find.descendant(
          of: find.byKey(const ValueKey('editorial_magazine_image_area')),
          matching: find.byType(ContextualBadgePill),
        ),
        findsNothing,
      );
      expect(find.byKey(const ValueKey('editorial_magazine_badge_price_wrap')), findsNWidgets(3));
      for (var i = 0; i < 3; i++) {
        final pill = find.byType(ContextualBadgePill).at(i);
        final price = find.byKey(const ValueKey('editorial_magazine_price_tag')).at(i);
        expect(tester.widget<ContextualBadgePill>(pill).surface, BadgeSurface.inline);
        final pillRect = tester.getRect(pill);
        final priceRect = tester.getRect(price);
        // Wide 222dp card at scale 1.0 fits [Badge] + [Price] side-by-side on 1 row
        expect((pillRect.center.dy - priceRect.center.dy).abs(), lessThanOrEqualTo(4.0));
        expect(priceRect.left, greaterThan(pillRect.right));
      }
      expect(find.text('ATTP'), findsOneWidget);
      expect(find.text('4.8'), findsOneWidget);
      expect(find.textContaining('/5'), findsNothing);
      expect(find.text('510 kcal'), findsOneWidget);
      // Inline badge & price tag được phóng to rõ hơn (13px / icon 15px / price 14px)
      expect(tester.widget<Text>(find.text('ATTP')).style!.fontSize, 13);
      expect(tester.widget<Icon>(find.byIcon(Icons.verified_outlined)).size, 15);
      expect(tester.widget<Text>(find.text('45.000đ')).style!.fontSize, 14);
      expect(tester.takeException(), isNull);
    });

    testWidgets('REQ-131 (S10): compact 5 rating badge + long dish title at 320dp & scales 1.0/1.3/2.0 has zero overflow',
        (tester) async {
      final perfectBadge = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreCritic,
        const BadgeInput(selectedByServer: true, adminRating: 5.0),
      )!;
      final cardData = MagazineCardData(
        title: 'Phở bò tái nạm gầu gân đặc biệt nước dùng hầm xương 12 giờ',
        priceText: '55.000đ',
        contextualBadge: perfectBadge,
      );

      for (final scale in [1.0, 1.3, 2.0]) {
        await pumpViewport(
          tester,
          SizedBox(
            width: 320,
            child: Center(
              child: EditorialMagazineCard(
                variant: MagazineCardVariant.explore,
                data: cardData,
              ),
            ),
          ),
          scale: scale,
        );
        expect(find.text('5'), findsOneWidget);
        expect(find.textContaining('/5'), findsNothing);
        expect(tester.takeException(), isNull, reason: 'overflow at scale=$scale');
      }
    });

    testWidgets(
        'exploreFeatured renders #1 · 4.9★ inline below restaurant name without duplicating 4.9; Top fallback keeps ★',
        (tester) async {
      final ranked = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreFeatured,
        const BadgeInput(selectedByServer: true, rank: 1, rating: 4.9),
      )!;
      final unranked = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreFeatured,
        const BadgeInput(selectedByServer: true, rating: 4.9),
      )!;

      await pumpViewport(
        tester,
        ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Align(
              alignment: Alignment.centerLeft,
              child: EditorialMagazineCard(
                variant: MagazineCardVariant.explore,
                data: MagazineCardData(
                  title: 'Quán Ngon Gia Lâm',
                  rating: '4.9',
                  reviews: '(120 đánh giá)',
                  metaParts: const ['0.4 km'],
                  contextualBadge: ranked,
                ),
              ),
            ),
            const SizedBox(height: 12),
            Align(
              alignment: Alignment.centerLeft,
              child: EditorialMagazineCard(
                variant: MagazineCardVariant.explore,
                data: MagazineCardData(
                  title: 'Quán Chưa Có Rank',
                  rating: '4.9',
                  reviews: '(18 đánh giá)',
                  metaParts: const ['0.8 km'],
                  contextualBadge: unranked,
                ),
              ),
            ),
          ],
        ),
      );

      final cards = find.byType(EditorialMagazineCard);
      // Card 1: 4.9 appears only inside '#1 · 4.9★', info line shows '120 đánh giá • 0.4 km'
      expect(find.descendant(of: cards.at(0), matching: find.textContaining('4.9')), findsOneWidget);
      expect(find.descendant(of: cards.at(0), matching: find.textContaining('120 đánh giá • 0.4 km')), findsOneWidget);
      expect(find.descendant(of: cards.at(0), matching: find.byIcon(Icons.star_rounded)), findsNothing);

      // Card 2: badge is 'Top' (no ★), so info line preserves ★ 4.9 (18 đánh giá) • 0.8 km
      expect(find.descendant(of: cards.at(1), matching: find.text('Top')), findsOneWidget);
      expect(find.descendant(of: cards.at(1), matching: find.byIcon(Icons.star_rounded)), findsOneWidget);
      expect(find.descendant(of: cards.at(1), matching: find.textContaining('4.9')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
        'S1/S2/S5: narrow 154dp & 222dp cards at textScale 1.0 & 1.3 never overflow and heightFor matches rendered size',
        (tester) async {
      final kcalBadge = ContextualBadgeResolver.resolve(
        BadgeSlot.exploreNutrition,
        const BadgeInput(calories: 510),
      )!;

      for (final width in <double>[154, 222]) {
        for (final scale in <double>[1.0, 1.3]) {
          final data = MagazineCardData(
            title: 'Bún chả thịt nướng than hoa đặc biệt siêu ngon Gia Lâm',
            priceText: '1.234.567đ',
            contextualBadge: kcalBadge,
          );
          late double expectedH;
          await pumpViewport(
            tester,
            Builder(
              builder: (ctx) {
                expectedH = EditorialMagazineCard.heightFor(
                  ctx,
                  width == 154 ? MagazineCardVariant.favouriteGrid : MagazineCardVariant.explore,
                  width,
                  items: [data],
                );
                return Padding(
                  padding: const EdgeInsets.all(16),
                  child: EditorialMagazineCard(
                    variant: width == 154 ? MagazineCardVariant.favouriteGrid : MagazineCardVariant.explore,
                    width: width,
                    data: data,
                  ),
                );
              },
            ),
            scale: scale,
          );

          expect(tester.takeException(), isNull);
          final cardRect = tester.getRect(find.byType(EditorialMagazineCard));
          expect(cardRect.height, expectedH);
          final wrapRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_badge_price_wrap')));
          final priceRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_price_tag')));
          final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')));
          expect(wrapRect.bottom, lessThanOrEqualTo(footerRect.bottom));
          expect(priceRect.right, lessThanOrEqualTo(footerRect.right));
          if (width == 154 && scale == 1.3) {
            // Narrow 154dp at scale 1.3 wraps price cleanly below badge without cutting digits
            final pillRect = tester.getRect(find.byType(ContextualBadgePill));
            expect(priceRect.top, greaterThanOrEqualTo(pillRect.bottom));
          }
          expect(find.text('1.234.567đ'), findsOneWidget);
        }
      }
    });

    testWidgets('S1/S6: mixed badged & unbadged items in 2-col grid at scale 1.3 and null price/badge handling',
        (tester) async {
      final scoreBadge = ContextualBadgeResolver.resolve(
        BadgeSlot.favouriteDish,
        const BadgeInput(rating: 4.8, reviewCount: 20),
      )!;
      final items = [
        const MagazineCardData(title: 'Món không badge không giá'),
        MagazineCardData(title: 'Món chỉ badge', priceText: '   ', contextualBadge: scoreBadge),
        MagazineCardData(
          title: 'Phở bò đặc biệt',
          priceText: '55.000đ',
          contextualBadge: scoreBadge,
        ),
        const MagazineCardData(title: 'Món chỉ giá', priceText: '30.000đ'),
      ];

      await pumpViewport(
        tester,
        Padding(
          padding: const EdgeInsets.all(20),
          child: LayoutBuilder(
            builder: (ctx, c) {
              final tileW = (c.maxWidth - 12) / 2;
              final extent = EditorialMagazineCard.heightFor(
                ctx,
                MagazineCardVariant.favouriteGrid,
                tileW,
                items: items,
              );
              return GridView.builder(
                gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 2,
                  crossAxisSpacing: 12,
                  mainAxisSpacing: 14,
                  mainAxisExtent: extent,
                ),
                itemCount: items.length,
                itemBuilder: (_, idx) => EditorialMagazineCard(
                  variant: MagazineCardVariant.favouriteGrid,
                  width: tileW,
                  height: extent,
                  data: items[idx],
                ),
              );
            },
          ),
        ),
        scale: 1.3,
      );

      expect(tester.takeException(), isNull);
      expect(find.byKey(const ValueKey('editorial_magazine_price_tag')), findsNWidgets(2));
      expect(find.byKey(const ValueKey('editorial_magazine_badge_price_wrap')), findsNWidgets(2));
      expect(find.text('0đ'), findsNothing);
    });
  });

  group('REQ-122 Dish name vs Price tag distinct styling (S1-S11)', () {
    Future<void> pumpCards(WidgetTester tester, List<Widget> cards, {double scale = 1.0}) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });
      await tester.pumpWidget(
        MediaQuery(
          data: MediaQueryData(textScaler: TextScaler.linear(scale)),
          child: MaterialApp(
            home: Scaffold(
              body: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  for (final c in cards) ...[
                    Align(alignment: Alignment.centerLeft, child: c),
                    const SizedBox(height: 12),
                  ],
                ],
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets('Happy path: price renders in its own bronze pill, distinct from w600 dark title', (tester) async {
      await pumpCards(tester, const [
        EditorialMagazineCard(
          variant: MagazineCardVariant.explore,
          data: MagazineCardData(title: 'Phở bò tái', priceText: '45.000đ'),
        ),
      ]);

      final tag = find.byKey(const ValueKey('editorial_magazine_price_tag'));
      expect(tag, findsOneWidget);
      final deco = tester.widget<Container>(tag).decoration! as BoxDecoration;
      expect(deco.color, kAmberSoftBg);
      expect((deco.border! as Border).top.color, kPriceTagBorder);

      final priceText = tester.widget<Text>(find.descendant(of: tag, matching: find.text('45.000đ')));
      final titleText = tester.widget<Text>(find.text('Phở bò tái'));
      expect(priceText.style!.color, kPriceTagText);
      expect(priceText.style!.fontWeight, FontWeight.w700);
      expect(priceText.style!.fontFeatures, contains(const FontFeature.tabularFigures()));
      expect(titleText.style!.color, kTextDark);
      expect(titleText.style!.fontWeight, FontWeight.w600);
      // Distinct: different color & weight, separate widgets (price not inside title)
      expect(priceText.style!.color, isNot(titleText.style!.color));
      expect(priceText.style!.fontWeight, isNot(titleText.style!.fontWeight));
      expect(find.textContaining('Phở bò tái'), findsOneWidget);
      expect(find.textContaining('45.000đ'), findsOneWidget);

      // Price tag sits below the title inside the footer
      final titleRect = tester.getRect(find.text('Phở bò tái'));
      final tagRect = tester.getRect(tag);
      final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')));
      expect(tagRect.top, greaterThanOrEqualTo(titleRect.bottom));
      expect(tagRect.bottom, lessThanOrEqualTo(footerRect.bottom));
      expect(tester.takeException(), isNull);
    });

    testWidgets('S1: null / empty / whitespace price renders no tag and no fake 0đ', (tester) async {
      await pumpCards(tester, const [
        EditorialMagazineCard(
          variant: MagazineCardVariant.homeDish,
          data: MagazineCardData(title: 'Món A'),
        ),
        EditorialMagazineCard(
          variant: MagazineCardVariant.homeDish,
          data: MagazineCardData(title: 'Món B', priceText: ''),
        ),
        EditorialMagazineCard(
          variant: MagazineCardVariant.homeDish,
          data: MagazineCardData(title: 'Món C', priceText: '   \n'),
        ),
      ]);
      expect(find.byKey(const ValueKey('editorial_magazine_price_tag')), findsNothing);
      expect(find.byKey(const ValueKey('editorial_magazine_meta_row')), findsNothing);
      expect(find.text('0đ'), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S2/S5: very long price & long title at 360x640 scale 1.3 never overflow; heights stay in sync',
        (tester) async {
      await pumpCards(
        tester,
        const [
          EditorialMagazineCard(
            variant: MagazineCardVariant.homeDish,
            data: MagazineCardData(
              title: 'Bún chả thịt nướng than hoa đặc biệt siêu to khổng lồ 🍜🔥',
              priceText: '1.234.567.890.000đ / suất đặc biệt',
            ),
          ),
          EditorialMagazineCard(
            variant: MagazineCardVariant.explore,
            data: MagazineCardData(
              title: 'Cơm tấm',
              priceText: '35.000đ',
              rating: '4.8',
              metaParts: ['1.2 km', 'Gia Lâm'],
            ),
          ),
        ],
        scale: 1.3,
      );
      expect(tester.takeException(), isNull);
      final cards = find.byType(EditorialMagazineCard);
      for (var i = 0; i < 2; i++) {
        final ctx = tester.element(cards.at(i));
        final card = tester.widget<EditorialMagazineCard>(cards.at(i));
        final size = tester.getSize(cards.at(i));
        expect(size.height, EditorialMagazineCard.heightFor(ctx, card.variant, size.width));
        final tagRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_price_tag')).at(i));
        final footerRect = tester.getRect(find.byKey(const ValueKey('editorial_magazine_footer')).at(i));
        expect(tagRect.right, lessThanOrEqualTo(footerRect.right));
        expect(tagRect.bottom, lessThanOrEqualTo(footerRect.bottom));
      }
      // Rating/meta still shown next to the tag, not merged into price text
      expect(find.textContaining('1.2 km'), findsOneWidget);
      expect(find.text('35.000đ'), findsOneWidget);
    });

    testWidgets('S1 variant: priceColor override is respected, restaurant-style card (rating only) has no tag',
        (tester) async {
      await pumpCards(tester, const [
        EditorialMagazineCard(
          variant: MagazineCardVariant.favouriteGrid,
          width: 158,
          data: MagazineCardData(title: 'Trà sữa', priceText: '25.000đ', priceColor: kBadgeRed),
        ),
        EditorialMagazineCard(
          variant: MagazineCardVariant.explore,
          data: MagazineCardData(title: 'Quán Ngon', rating: '4.9', metaParts: ['0.4 km']),
        ),
      ]);
      expect(tester.widget<Text>(find.text('25.000đ')).style!.color, kBadgeRed);
      expect(find.byKey(const ValueKey('editorial_magazine_price_tag')), findsOneWidget);
      expect(find.textContaining('0.4 km'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });

  group('AccountInsightsHelper Nutrition Plan & History Dedupe (S1-S11)', () {
    test('Matches Backend Mifflin-St Jeor formula across goals and meal periods', () {
      final nowLunch = DateTime(2026, 12, 5, 12, 0);
      final maleMaintain = UserProfile(
        id: 1,
        userId: 1,
        heightCm: 170,
        weightKg: 65,
        birthYear: 2000,
        gender: 'male',
        activityLevel: 'moderate',
        targetGoal: 'maintain',
      );
      final plan = AccountInsightsHelper.calculateNutritionPlan(maleMaintain, now: nowLunch);
      expect(plan, isNotNull);
      // BMR = 650 + 1062.5 - 130 + 5 = 1587.5; * 1.55 = 2460.625 -> 2461
      expect(plan!.dailyKcal, 2461);
      expect(plan.breakfastKcal, 615);
      expect(plan.lunchKcal, 861);
      expect(plan.dinnerKcal, 738);
      expect(plan.currentMealKey, 'lunch');
      expect(plan.protectedFromDeficit, isFalse);

      // Female lose_weight
      final femaleLose = UserProfile(
        id: 2,
        userId: 2,
        heightCm: 160,
        weightKg: 62,
        birthYear: 2001,
        gender: 'Nữ',
        activityLevel: 'light',
        targetGoal: 'lose_weight',
      );
      final losePlan = AccountInsightsHelper.calculateNutritionPlan(
        femaleLose,
        now: DateTime(2026, 12, 5, 19, 0),
      );
      expect(losePlan, isNotNull);
      // BMR = 620 + 1000 - 125 - 161 = 1334; * 1.375 * 0.85 = 1559.1125 -> 1559
      expect(losePlan!.dailyKcal, 1559);
      expect(losePlan.currentMealKey, 'dinner');
    });

    test('S4/S9 guard: Underweight BMI < 18.5 prevents lose_weight deficit', () {
      final underweight = UserProfile(
        id: 3,
        userId: 3,
        heightCm: 170,
        weightKg: 50, // BMI = 17.3 < 18.5
        birthYear: 2000,
        gender: 'male',
        activityLevel: 'light',
        targetGoal: 'lose_weight',
      );
      final plan = AccountInsightsHelper.calculateNutritionPlan(
        underweight,
        now: DateTime(2026, 12, 5, 8, 0),
      );
      expect(plan, isNotNull);
      expect(plan!.effectiveGoal, 'maintain');
      expect(plan.protectedFromDeficit, isTrue);
      // BMR = 500 + 1062.5 - 130 + 5 = 1437.5; * 1.375 = 1976.5625 -> 1977 (no * 0.85)
      expect(plan.dailyKcal, 1977);
      expect(plan.currentMealKey, 'breakfast');
    });

    test('S1/S2 boundary & invalid inputs return null safely', () {
      final now = DateTime(2026, 12, 5, 12, 0);
      expect(AccountInsightsHelper.calculateNutritionPlan(null, now: now), isNull);

      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 99.9, weightKg: 60, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 230.1, weightKg: 60, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 24.9, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: double.nan, birthYear: 2000, gender: 'male'),
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 60, birthYear: 2017, gender: 'male'), // age 9
          now: now,
        ),
        isNull,
      );
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 170, weightKg: 60, birthYear: 2000, gender: 'unknown'),
          now: now,
        ),
        isNull,
      );

      // Valid min bounds (height 100, weight 25, age 10)
      expect(
        AccountInsightsHelper.calculateNutritionPlan(
          UserProfile(id: 1, userId: 1, heightCm: 100, weightKg: 25, birthYear: 2016, gender: 'nam'),
          now: now,
        ),
        isNotNull,
      );
    });

    test('asianBmiProgress & dedupeRecentHistory handle edges cleanly', () {
      expect(AccountInsightsHelper.asianBmiProgress(null), isNull);
      expect(AccountInsightsHelper.asianBmiProgress(double.nan), isNull);
      expect(AccountInsightsHelper.asianBmiProgress(0), isNull);
      expect(AccountInsightsHelper.asianBmiProgress(10), 0.03);
      expect(AccountInsightsHelper.asianBmiProgress(45), 0.97);

      final raw = [
        _history(1, 0, 'Invalid Zero'),
        _history(2, 10, '   '),
        _history(3, 101, 'Quán A', action: 'click_route'),
        _history(4, 101, 'Quán A (cũ hơn)', action: 'view'),
        for (var i = 0; i < 12; i++) _history(10 + i, 200 + i, 'Quán ${200 + i}'),
      ];
      final deduped = AccountInsightsHelper.dedupeRecentHistory(raw);
      expect(deduped.length, 8);
      expect(deduped.first.restaurantId, 101);
      expect(deduped.first.actionType, 'click_route');
      expect(deduped.where((e) => e.restaurantId == 101).length, 1);
    });
  });

  group('REQ-124 Best Seller bright highlight border & S1-S11', () {
    testWidgets('Happy Path & S1: bestSeller uses kBestSellerBorder (1.5) + glow, default uses kBorderColor (1.0)',
        (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: Row(
              children: [
                EditorialMagazineCard(
                  variant: MagazineCardVariant.homeDish,
                  data: MagazineCardData(
                    title: 'Phở bò đặc biệt',
                    priceText: '55.000đ',
                    isBestSeller: true,
                  ),
                ),
                SizedBox(width: 12),
                EditorialMagazineCard(
                  variant: MagazineCardVariant.homeDish,
                  data: MagazineCardData(
                    title: 'Quẩy nóng giòn',
                    priceText: '10.000đ',
                    isBestSeller: false,
                  ),
                ),
              ],
            ),
          ),
        ),
      );

      final cards = find.byType(EditorialMagazineCard);
      final bestCard = cards.at(0);
      final normalCard = cards.at(1);

      final bestHighlight = find.descendant(
        of: bestCard,
        matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')),
      );
      expect(bestHighlight, findsOneWidget);
      expect(
        find.descendant(
          of: normalCard,
          matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')),
        ),
        findsNothing,
      );

      final bestMaterial = tester.widget<Material>(
        find.descendant(of: bestCard, matching: find.byType(Material)).first,
      );
      final bestShape = bestMaterial.shape! as RoundedRectangleBorder;
      expect(bestShape.side.color, kBestSellerBorder);
      expect(bestShape.side.width, 1.5);

      final bestContainer = tester.widget<Container>(bestHighlight);
      final bestDecoration = bestContainer.decoration! as BoxDecoration;
      expect(
        bestDecoration.boxShadow!.where((s) => s.color == kBestSellerGlow).length,
        1,
      );

      final normalMaterial = tester.widget<Material>(
        find.descendant(of: normalCard, matching: find.byType(Material)).first,
      );
      final normalShape = normalMaterial.shape! as RoundedRectangleBorder;
      expect(normalShape.side.color, kBorderColor);
      expect(normalShape.side.width, 1.0);
    });

    testWidgets('S1 & S5: heightFor is invariant across all 4 variants and handles null/empty/whitespace priceText',
        (tester) async {
      for (final variant in MagazineCardVariant.values) {
        const w = 180.0;
        const normalData = MagazineCardData(title: 'Bún riêu cua', priceText: '40.000đ', isBestSeller: false);
        const bestData = MagazineCardData(title: 'Bún riêu cua', priceText: '40.000đ', isBestSeller: true);

        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  EditorialMagazineCard(variant: variant, width: w, data: normalData),
                  EditorialMagazineCard(variant: variant, width: w, data: bestData),
                ],
              ),
            ),
          ),
        );

        final ctx = tester.element(find.byType(EditorialMagazineCard).first);
        final expectedNormal = EditorialMagazineCard.heightFor(ctx, variant, w, items: const [normalData]);
        final expectedBest = EditorialMagazineCard.heightFor(ctx, variant, w, items: const [bestData]);
        expect(expectedBest, expectedNormal);
        expect(tester.getSize(find.byType(EditorialMagazineCard).at(0)).height, expectedNormal);
        expect(tester.getSize(find.byType(EditorialMagazineCard).at(1)).height, expectedBest);
      }

      // S1: empty / whitespace / null priceText on bestSeller card never renders 0đ or price tag
      for (final blankPrice in [null, '', '   ']) {
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: EditorialMagazineCard(
                variant: MagazineCardVariant.homeDish,
                data: MagazineCardData(
                  title: 'Món đặc sản không niêm yết giá',
                  priceText: blankPrice,
                  isBestSeller: true,
                ),
              ),
            ),
          ),
        );
        expect(find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')), findsOneWidget);
        expect(find.byKey(const ValueKey('editorial_magazine_price_tag')), findsNothing);
        expect(find.textContaining('0đ'), findsNothing);
      }
    });

    testWidgets('S2 & S10: highContrast bumps border width to 2.0 and 360x640 scale 1.3 + disableAnimations has no overflow',
        (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(
            size: Size(360, 640),
            textScaler: TextScaler.linear(1.3),
            highContrast: true,
            disableAnimations: true,
          ),
          child: MaterialApp(
            home: Scaffold(
              body: Padding(
                padding: const EdgeInsets.all(16),
                child: EditorialMagazineCard(
                  variant: MagazineCardVariant.favouriteGrid,
                  width: 158,
                  onTap: () {},
                  data: const MagazineCardData(
                    title: 'Lẩu bò nhúng dấm thập cẩm đặc biệt siêu nhiều topping 🍲✨',
                    priceText: '1.234.567đ',
                    isBestSeller: true,
                  ),
                ),
              ),
            ),
          ),
        ),
      );

      final mat = tester.widget<Material>(find.byType(Material).at(1));
      final shape = mat.shape! as RoundedRectangleBorder;
      expect(shape.side.color, kBestSellerBorder);
      expect(shape.side.width, 2.0);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S4, S6 & S8: state toggle, isolated 44x44 favorite tap, and Semantics bestseller label',
        (tester) async {
      var isBest = true;
      var cardTapped = 0;
      var favTapped = 0;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StatefulBuilder(
              builder: (context, setState) => Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  EditorialMagazineCard(
                    variant: MagazineCardVariant.favouriteGrid,
                    width: 160,
                    onTap: () => cardTapped++,
                    topRightAction: EditorialFavoriteButton(
                      key: const ValueKey('test_best_fav_btn'),
                      isFavorite: true,
                      surface: FavoriteButtonSurface.imageOverlay,
                      onTap: () => favTapped++,
                      semanticsLabel: 'Bỏ yêu thích',
                    ),
                    data: MagazineCardData(
                      title: 'Cơm tấm sườn bì chả',
                      priceText: '48.000đ',
                      isBestSeller: isBest,
                    ),
                  ),
                  TextButton(
                    key: const ValueKey('toggle_best_seller_btn'),
                    onPressed: () => setState(() => isBest = !isBest),
                    child: const Text('Toggle'),
                  ),
                ],
              ),
            ),
          ),
        ),
      );

      // Semantics includes 'Bán chạy' when isBestSeller == true
      expect(
        find.bySemanticsLabel(RegExp('Cơm tấm sườn bì chả.*Bán chạy')),
        findsOneWidget,
      );

      // Isolated 44x44 favorite button tap and card tap both work
      await tester.tap(find.byKey(const ValueKey('test_best_fav_btn')));
      await tester.pump();
      expect(favTapped, 1);
      expect(cardTapped, 0);

      await tester.tap(find.byType(EditorialMagazineCard));
      await tester.pump();
      expect(cardTapped, 1);

      // S4: toggle isBestSeller -> false updates border cleanly and keeps InkWell functional
      await tester.tap(find.byKey(const ValueKey('toggle_best_seller_btn')));
      await tester.pump();
      expect(find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')), findsNothing);
      expect(
        find.bySemanticsLabel(RegExp('Cơm tấm sườn bì chả.*Bán chạy')),
        findsNothing,
      );

      await tester.tap(find.byType(EditorialMagazineCard));
      await tester.pump();
      expect(cardTapped, 2);
    });

    testWidgets('License pill row renders ATTP in green and other licenses in amber', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: Center(
              child: EditorialMagazineCard(
                variant: MagazineCardVariant.explore,
                data: MagazineCardData(
                  title: 'Guu Chicken - Trâu Quỳ',
                  metaParts: ['281m'],
                  licenseBadges: [
                    LicenseBadgeInfo(code: 'ATTP', label: 'ATTP'),
                    LicenseBadgeInfo(code: 'HACCP', label: 'HACCP'),
                  ],
                ),
              ),
            ),
          ),
        ),
      );

      expect(find.byKey(const ValueKey('editorial_magazine_license_row')), findsOneWidget);
      expect(find.text('ATTP'), findsOneWidget);
      expect(find.text('HACCP'), findsOneWidget);

      final attpText = tester.widget<Text>(find.text('ATTP'));
      expect(attpText.style?.color, kBadgeGreen);
      final haccpText = tester.widget<Text>(find.text('HACCP'));
      expect(haccpText.style?.color, kPriceTagText);

      final attpContainer = tester.widget<Container>(
        find.ancestor(of: find.text('ATTP'), matching: find.byType(Container)).first,
      );
      final attpDecoration = attpContainer.decoration! as BoxDecoration;
      expect(attpDecoration.color, kBadgeGreenSoftBg);
      expect((attpDecoration.border! as Border).top.color, kBadgeGreenBorder);
      expect(tester.takeException(), isNull);
    });
  });
}
