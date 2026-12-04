import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:mobile/widgets/editorial/editorial_favorite_button.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _FavoriteButtonTestApi extends ApiService {
  final List<Restaurant> restaurants;
  final List<FavouriteDish> favouriteDishes;
  final List<int> removedRestaurantIds = [];
  final List<int> removedDishIds = [];

  _FavoriteButtonTestApi({
    this.restaurants = const [],
    this.favouriteDishes = const [],
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 500}) async =>
      restaurants;

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async =>
      restaurants;

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async =>
      CurrentWeather(
        temperature: 28,
        feelsLike: 30,
        condition: 'Clear',
        description: 'Trời quang',
        icon: '01d',
        humidity: 65,
        latitude: lat ?? 21.0046,
        longitude: lon ?? 105.9387,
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
  Future<CuratedHubResponse?> getCuratedHub({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async =>
      null;

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async =>
      favouriteDishes;

  @override
  Future<void> removeFavouriteDish(int userId, int dishId) async {
    removedDishIds.add(dishId);
  }

  @override
  Future<void> removeFavourite(int userId, int favId) async {
    removedRestaurantIds.add(favId);
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    LocationService.debugProvider = () async => {'lat': 21.0046, 'lon': 105.9387};
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  group('REQ-111: EditorialFavoriteButton unit & S1-S11 tests', () {
    testWidgets('Happy Path: renders >=44x44 hit target, 40x40 tonal circle, >=22px heart, and toggles cleanly', (tester) async {
      var isFav = false;
      var tapCount = 0;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Center(
              child: StatefulBuilder(
                builder: (context, setState) {
                  return EditorialFavoriteButton(
                    key: const ValueKey('test_fav_btn'),
                    isFavorite: isFav,
                    semanticsLabel: isFav ? 'Bỏ yêu thích' : 'Thêm vào yêu thích',
                    tooltip: isFav ? 'Bỏ yêu thích' : 'Thêm vào yêu thích',
                    onTap: () {
                      tapCount++;
                      setState(() => isFav = !isFav);
                    },
                  );
                },
              ),
            ),
          ),
        ),
      );

      final btnFinder = find.byKey(const ValueKey('test_fav_btn'));
      final btnSize = tester.getSize(btnFinder);
      expect(btnSize.width, greaterThanOrEqualTo(44.0));
      expect(btnSize.height, greaterThanOrEqualTo(44.0));

      final heart = tester.widget<AnimatedFavoriteHeart>(find.byType(AnimatedFavoriteHeart));
      expect(heart.size, greaterThanOrEqualTo(22.0));
      expect(heart.activeColor, kBadgeRed);
      expect(heart.inactiveColor, kPrimary);
      expect(heart.isFavorite, isFalse);

      final circleBox = tester.widget<AnimatedContainer>(find.byType(AnimatedContainer));
      final decoration = circleBox.decoration as BoxDecoration;
      expect(decoration.color, kSurfaceMuted);
      expect(decoration.shape, BoxShape.circle);

      // Tap near outer edge (within 44x44 box, outside 40x40 visual circle) still registers tap!
      final topLeft = tester.getTopLeft(btnFinder);
      await tester.tapAt(topLeft + const Offset(1, 22));
      await tester.pumpAndSettle();

      expect(tapCount, 1);
      final updatedHeart = tester.widget<AnimatedFavoriteHeart>(find.byType(AnimatedFavoriteHeart));
      expect(updatedHeart.isFavorite, isTrue);

      final savedBox = tester.widget<AnimatedContainer>(find.byType(AnimatedContainer));
      final savedDecoration = savedBox.decoration as BoxDecoration;
      expect(savedDecoration.color, const Color(0xFFFCE8E8));
    });

    testWidgets('S1 & S6: null onTap, enabled=false, and blank semanticsLabel never crash or trigger side effects', (tester) async {
      var tapCount = 0;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                const EditorialFavoriteButton(
                  key: ValueKey('null_cb'),
                  isFavorite: false,
                  onTap: null,
                  semanticsLabel: '   ',
                ),
                EditorialFavoriteButton(
                  key: const ValueKey('disabled_btn'),
                  isFavorite: true,
                  enabled: false,
                  onTap: () => tapCount++,
                  semanticsLabel: 'Disabled fav',
                ),
              ],
            ),
          ),
        ),
      );

      await tester.tap(find.byKey(const ValueKey('null_cb')));
      await tester.tap(find.byKey(const ValueKey('disabled_btn')));
      await tester.pumpAndSettle();

      expect(tapCount, 0);
      expect(tester.takeException(), isNull);

      final semantics = tester.getSemantics(find.byKey(const ValueKey('null_cb')));
      expect(semantics.label, 'Thêm vào yêu thích');
    });

    testWidgets('S2: NaN, Infinity, negative, and oversized dimensions clamp safely without overflow', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                EditorialFavoriteButton(
                  key: const ValueKey('nan_btn'),
                  isFavorite: false,
                  minHitTarget: double.nan,
                  visualSize: double.infinity,
                  iconSize: -20,
                  onTap: () {},
                  semanticsLabel: 'NaN clamp',
                ),
                EditorialFavoriteButton(
                  key: const ValueKey('small_clamp_btn'),
                  isFavorite: true,
                  minHitTarget: 12,
                  visualSize: 10,
                  iconSize: 999,
                  onTap: () {},
                  semanticsLabel: 'Min clamp',
                ),
              ],
            ),
          ),
        ),
      );

      final nanSize = tester.getSize(find.byKey(const ValueKey('nan_btn')));
      final minSize = tester.getSize(find.byKey(const ValueKey('small_clamp_btn')));
      expect(nanSize.width, greaterThanOrEqualTo(44.0));
      expect(nanSize.height, greaterThanOrEqualTo(44.0));
      expect(minSize.width, greaterThanOrEqualTo(44.0));
      expect(minSize.height, greaterThanOrEqualTo(44.0));

      final hearts = tester.widgetList<AnimatedFavoriteHeart>(find.byType(AnimatedFavoriteHeart)).toList();
      expect(hearts[0].size, greaterThanOrEqualTo(16.0));
      expect(hearts[1].size, lessThanOrEqualTo(32.0));
      expect(tester.takeException(), isNull);
    });

    testWidgets('S6, S7 & S9: rapid double-tap, mid-burst unmount, and reduce-motion settle cleanly', (tester) async {
      var isFav = false;
      var showButton = true;
      var tapCount = 0;

      late StateSetter outerSetState;
      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(disableAnimations: false),
            child: Scaffold(
              body: StatefulBuilder(
                builder: (context, setState) {
                  outerSetState = setState;
                  if (!showButton) return const SizedBox.shrink();
                  return EditorialFavoriteButton(
                    key: const ValueKey('burst_btn'),
                    isFavorite: isFav,
                    semanticsLabel: 'Burst test',
                    onTap: () {
                      tapCount++;
                      setState(() => isFav = !isFav);
                    },
                  );
                },
              ),
            ),
          ),
        ),
      );

      // Rapid double-tap
      await tester.tap(find.byKey(const ValueKey('burst_btn')));
      await tester.pump(const Duration(milliseconds: 30));
      await tester.tap(find.byKey(const ValueKey('burst_btn')));
      await tester.pump(const Duration(milliseconds: 50));
      await tester.tap(find.byKey(const ValueKey('burst_btn')));
      await tester.pump(const Duration(milliseconds: 80));
      expect(tapCount, 3);

      // Unmount mid-animation
      outerSetState(() => showButton = false);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      // Reduce motion mode
      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(disableAnimations: true),
            child: Scaffold(
              body: EditorialFavoriteButton(
                isFavorite: true,
                semanticsLabel: 'Reduce motion',
                onTap: () {},
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('S11: Semantics exposes single clean button label and imageOverlay surface renders crisp border', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: EditorialFavoriteButton(
              key: const ValueKey('overlay_btn'),
              isFavorite: false,
              surface: FavoriteButtonSurface.imageOverlay,
              semanticsLabel: 'Lưu món Phở Bò',
              onTap: () {},
            ),
          ),
        ),
      );

      final semantics = tester.getSemantics(find.byKey(const ValueKey('overlay_btn')));
      expect(semantics.label, 'Lưu món Phở Bò');

      final circleBox = tester.widget<AnimatedContainer>(find.byType(AnimatedContainer));
      final decoration = circleBox.decoration as BoxDecoration;
      expect(decoration.boxShadow, isNotNull);
      expect(decoration.boxShadow!.isNotEmpty, isTrue);
    });
  });

  group('REQ-111: HomeScreen & FavouritesScreen integration (S3, S5, S10)', () {
    final user = RoleLoginResponse(
      role: 'user',
      id: 88,
      email: 'tester@ptc1.vn',
      fullName: 'Nguyễn Minh',
      sessionId: 'sess-88',
      accessToken: 'tok-88',
    );

    testWidgets('HomeScreen: 360x640 textScale 1.3 with long Vietnamese + emoji name has 0 overflow & >=44x44 fav button; guest tap prompts login', (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      var loginPrompted = false;
      final res = Restaurant(
        id: 501,
        name: 'Quán Bún Chả & Phở Bò Gia Truyền Siêu Dài Đặc Biệt Gia Lâm 🍜🔥 KhongKhoangTrangRatDai',
        address: 'Số 128 Đường Ngô Xuân Quảng, Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.0046,
        longitude: 105.9387,
        rating: 4.9,
        reviewsCount: 120,
        openTime: '06:00',
        closeTime: '22:00',
        isSponsor: true,
      );
      final api = _FavoriteButtonTestApi(restaurants: [res]);

      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
            child: HomeScreen(
              api: api,
              currentUser: null,
              onRequireLogin: () => loginPrompted = true,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final favFinder = find.byKey(const ValueKey('home_featured_fav_501'));
      expect(favFinder, findsOneWidget);
      final size = tester.getSize(favFinder);
      expect(size.width, greaterThanOrEqualTo(44.0));
      expect(size.height, greaterThanOrEqualTo(44.0));

      // S3: Guest tap calls onRequireLogin without mutating favorites
      await tester.tap(favFinder);
      await tester.pumpAndSettle();
      expect(loginPrompted, isTrue);
      expect(await FavoriteRestaurantsService().getFavorites(0), isEmpty);
      expect(tester.takeException(), isNull);
    });

    testWidgets('FavouritesScreen: restaurant & dish cards render >=44x44 EditorialFavoriteButton at 360x640 textScale 1.3 and remove cleanly', (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final res = Restaurant(
        id: 202,
        name: 'Lẩu Nấm Thiên Nhiên Trâu Quỳ — Chi Nhánh Gia Lâm Siêu Ngon',
        address: '15 Trâu Quỳ, Gia Lâm',
        latitude: 21.0046,
        longitude: 105.9387,
        rating: 4.7,
        reviewsCount: 45,
        isSponsor: true,
      );
      final dish = Dish(
        id: 303,
        restaurantId: 202,
        name: 'Phở Bò Tái Lăn Đặc Biệt Gia Truyền Hà Nội',
        price: 55000,
      );
      final favDish = FavouriteDish(
        id: 1,
        userId: user.id,
        dishId: dish.id,
        createdAt: '2026-12-04T12:00:00Z',
        dish: dish,
      );

      await FavoriteRestaurantsService().toggleFavorite(user.id, res);
      await FavoriteDishesService().toggleFavorite(user.id, dish);

      final api = _FavoriteButtonTestApi(
        restaurants: [res],
        favouriteDishes: [favDish],
      );

      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: const MediaQueryData(textScaler: TextScaler.linear(1.3)),
            child: FavouritesScreen(
              api: api,
              currentUser: user,
              onRequireLogin: () {},
              onExplore: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Restaurant card button >= 44x44
      final resFavFinder = find.byKey(const ValueKey('fav_restaurant_remove_202'));
      expect(resFavFinder, findsOneWidget);
      final resFavSize = tester.getSize(resFavFinder);
      expect(resFavSize.width, greaterThanOrEqualTo(44.0));
      expect(resFavSize.height, greaterThanOrEqualTo(44.0));

      // Switch to Dish tab and verify dish overlay button >= 44x44
      await tester.tap(find.text('Món ăn'));
      await tester.pumpAndSettle();

      final dishFavFinder = find.byKey(const ValueKey('fav_dish_remove_303'));
      expect(dishFavFinder, findsOneWidget);
      final dishFavSize = tester.getSize(dishFavFinder);
      expect(dishFavSize.width, greaterThanOrEqualTo(44.0));
      expect(dishFavSize.height, greaterThanOrEqualTo(44.0));

      // Tap dish remove button removes it cleanly
      await tester.tap(dishFavFinder);
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('fav_dish_remove_303')), findsNothing);
      expect(tester.takeException(), isNull);
    });
  });
}
