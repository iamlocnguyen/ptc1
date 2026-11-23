import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/painters/app_illustrations.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/favorite_dishes_service.dart';
import 'package:mobile/services/favorite_restaurants_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/widgets/editorial/editorial_empty_state.dart';
import 'package:mobile/widgets/editorial/editorial_image.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _EditorialMockApi extends ApiService {
  final List<Restaurant> restaurants;
  final CurrentWeather? weather;
  final UserProfile? profile;
  final bool shouldFail;
  final Completer<List<Restaurant>>? pendingRestaurants;

  _EditorialMockApi({
    this.restaurants = const [],
    this.weather,
    this.profile,
    this.shouldFail = false,
    this.pendingRestaurants,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 50}) async {
    if (pendingRestaurants != null) return pendingRestaurants!.future;
    if (shouldFail) throw Exception('Backend 500');
    return restaurants;
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    if (shouldFail || weather == null) throw Exception('Weather failed');
    return weather!;
  }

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
  }) async {
    if (shouldFail) throw Exception('CuratedHub failed');
    return CuratedHubResponse(
      context: RecommendationContext(
        mealPeriod: 'Bữa trưa',
        mealTimeRange: '11:00 - 14:00',
        weatherDesc: weather?.description ?? '',
        targetCaloriesDisplay: '',
        disclaimer: '',
      ),
      top3QuickPicks: restaurants.take(3).toList(),
      nutritionPicks: const [],
      criticPicks: const [],
      budgetPicks: const [],
    );
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    if (shouldFail) throw Exception('Fav failed');
    return [];
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    if (shouldFail) throw Exception('Profile failed');
    return profile ?? UserProfile(id: 1, userId: userId, isOnboarded: false);
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    AppLanguage.instance.setLocale(const Locale('vi'));
    LocationService.debugProvider = () async => {'lat': 21.006256, 'lon': 105.932365};
  });

  tearDown(() {
    LocationService.debugProvider = null;
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('REQ-047 — Modern Editorial Culinary UI/UX (Happy + Edge + S1-S11)', () {
    testWidgets('S1 & S8: EditorialImage hiển thị fallback trung tính khi url null/rỗng/sai định dạng', (tester) async {
      for (final badUrl in [null, '', '   ', 'javascript:alert(1)', 'not-a-url']) {
        expect(EditorialImage.isValidNetworkUrl(badUrl), isFalse);
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: EditorialImage(imageUrl: badUrl, width: 120, height: 80),
            ),
          ),
        );
        expect(find.byKey(const ValueKey('editorial_image_fallback')), findsOneWidget);
      }
      expect(EditorialImage.isValidNetworkUrl('https://res.cloudinary.com/demo/image.jpg'), isTrue);
    });

    testWidgets('Happy & S2 & S9: HomeScreen hiển thị dữ liệu thật, bỏ anime, chịu tải 360px + textScaler 1.3x + ký tự đặc biệt', (tester) async {
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final r = Restaurant(
        id: 10,
        name: '<script>alert(1)</script> Phở Bò Gia Truyền Tên Siêu Dài Kiểm Tra Tràn Dòng',
        address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.0065,
        longitude: 105.9328,
        isSponsor: true,
        rating: 4.9,
        reviewsCount: 124,
      );
      final api = _EditorialMockApi(
        restaurants: [r],
        weather: CurrentWeather(
          temperature: 24,
          condition: 'Clear',
          description: 'Mát mẻ',
          humidity: 60,
          feelsLike: 24,
          latitude: 21.006,
          longitude: 105.932,
          locationName: 'Gia Lâm - Hà Nội',
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: const TextScaler.linear(1.3),
            ),
            child: child!,
          ),
          home: HomeScreen(api: api, currentUser: null, onRequireLogin: () {}),
        ),
      );
      await tester.pumpAndSettle();

      // Đảm bảo không còn đồ họa hoạt hình cũ
      expect(find.byType(FoodCategoryArt), findsNothing);
      expect(find.byType(HomeHeaderScenicBackground), findsNothing);
      expect(find.byType(HanoiScenicCardArt), findsNothing);

      // Dữ liệu thật hiển thị đầy đủ
      expect(find.byKey(const ValueKey('home_editorial_weather_card')), findsOneWidget);
      expect(find.textContaining('24°C'), findsOneWidget);
      expect(find.textContaining('Phở Bò Gia Truyền'), findsOneWidget);
      expect(find.text('4.9'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S6: Guest bấm tim trên HomeScreen chỉ gọi onRequireLogin, không ghi dữ liệu', (tester) async {
      bool loginPrompted = false;
      final r = Restaurant(
        id: 22,
        name: 'Bún Chả Gia Lâm',
        address: 'Gia Lâm',
        latitude: 21.0065,
        longitude: 105.9328,
        isSponsor: true,
        rating: 4.8,
        reviewsCount: 50,
      );
      final api = _EditorialMockApi(restaurants: [r]);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () => loginPrompted = true,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const ValueKey('home_featured_fav_22')));
      await tester.pumpAndSettle();

      expect(loginPrompted, isTrue);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S3 & S5: FavouritesScreen bỏ mèo hoạt hình, chuyển tab nhanh & đổi ngôn ngữ VI/EN an toàn', (tester) async {
      final user = RoleLoginResponse(
        role: 'user',
        id: 7,
        email: 'minh@ptc1.vn',
        fullName: 'Minh Anh',
        sessionId: 's7',
      );
      final api = _EditorialMockApi();

      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: api,
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(CuteCatHeartArt), findsNothing);
      expect(find.byType(EditorialEmptyState), findsOneWidget);

      await tester.tap(find.text('Món ăn'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Đã lưu'));
      await tester.pumpAndSettle();

      AppLanguage.instance.setLocale(const Locale('en'));
      await tester.pumpWidget(
        MaterialApp(
          home: FavouritesScreen(
            api: api,
            currentUser: user,
            onRequireLogin: () {},
            onExplore: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Restaurants'), findsOneWidget);
      expect(find.text('Dishes'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S1: AccountScreen KHÔNG mock BMI 26.4 hay cân nặng giả khi UserProfile rỗng, hiển thị dữ liệu thật khi có', (tester) async {
      final user = RoleLoginResponse(
        role: 'user',
        id: 8,
        email: 'lan@ptc1.vn',
        fullName: 'Nguyễn Minh Anh',
        sessionId: 's8',
      );

      // Case 1: Profile chưa có BMI -> không được bịa 26.4 hay 65 kg
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            api: _EditorialMockApi(profile: UserProfile(id: 8, userId: 8, isOnboarded: false)),
            currentUser: user,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(UserAvatarArt), findsNothing);
      expect(find.byKey(const ValueKey('account_editorial_monogram_avatar')), findsOneWidget);
      expect(find.text('NA'), findsOneWidget);
      expect(find.text('--'), findsOneWidget);
      expect(find.textContaining('26.4'), findsNothing);
      expect(find.textContaining('65 kg'), findsNothing);

      // Case 2: Profile có dữ liệu thật -> hiển thị đúng BMI thật
      await tester.pumpWidget(
        MaterialApp(
          home: AccountScreen(
            key: const ValueKey('account_with_real_profile'),
            api: _EditorialMockApi(
              profile: UserProfile(
                id: 8,
                userId: 8,
                heightCm: 165,
                weightKg: 58,
                bmi: 21.3,
                bmiCategory: 'normal',
                targetGoal: 'eat_healthy',
                allergies: const ['seafood'],
                isOnboarded: true,
              ),
            ),
            currentUser: user,
            onLoginSuccess: (_) {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('21.3'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('S7: HomeScreen dispose trước khi API trả về không throw setState after dispose', (tester) async {
      final completer = Completer<List<Restaurant>>();
      final api = _EditorialMockApi(pendingRestaurants: completer);

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(api: api, currentUser: null, onRequireLogin: () {}),
        ),
      );
      await tester.pump();

      // Unmount ngay khi API chưa hoàn tất
      await tester.pumpWidget(const MaterialApp(home: SizedBox.shrink()));
      completer.complete(const []);
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
    });

    testWidgets('S8 & S10: ExploreScreen API lỗi không lộ Exception và tương thích pumpAndSettle', (tester) async {
      final api = _EditorialMockApi(shouldFail: true);
      await tester.pumpWidget(
        MaterialApp(
          home: ExploreScreen(api: api, currentUser: null, onRequireLogin: () {}),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(CalorieMealArt), findsNothing);
      expect(find.textContaining('Exception'), findsNothing);
      expect(find.byKey(const ValueKey('explore_editorial_bento_grid')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  });
}
