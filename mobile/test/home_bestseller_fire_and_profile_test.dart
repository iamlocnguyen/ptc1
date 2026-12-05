import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/editorial/editorial_magazine_card.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';

class _TestApiService extends Fake implements ApiService {
  final List<Restaurant> restaurants;
  final Map<int, List<Dish>> dishesByRestaurant;

  _TestApiService({
    required this.restaurants,
    required this.dishesByRestaurant,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async =>
      restaurants;

  @override
  Future<List<Category>> getAllCategories({
    bool isActiveOnly = true,
    bool forceRefresh = false,
  }) async =>
      [
        Category(id: 1, name: 'Phở, Bún & Món nước', displayOrder: 1, isActive: true),
      ];

  @override
  Future<List<String>> getAllergens({bool forceRefresh = false}) async =>
      ['Hải sản', 'Đậu phộng'];

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async =>
      CurrentWeather(
        temperature: 22.0,
        condition: 'Clouds',
        description: 'mây đen u ám',
        humidity: 70,
        latitude: 21.006,
        longitude: 105.932,
        locationName: 'Gia Lâm, Hà Nội',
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
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async =>
      [];
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  testWidgets(
    'HomeScreen hides location downward arrow and highlights best seller dish cards with bright border instead of fire icon',
    (tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final restaurant = Restaurant(
        id: 1,
        name: 'Hiệp Huy - Đặc Sản Nem Nướng',
        address: 'Gia Lâm, Hà Nội',
        latitude: 21.0055,
        longitude: 105.9390,
        rating: 4.5,
        isSponsor: true,
        isActive: true,
      );

      final dishes = [
        Dish(
          id: 101,
          restaurantId: 1,
          name: 'Suất nem nướng đặc biệt',
          price: 50000,
          bestSeller: true,
        ),
        Dish(
          id: 102,
          restaurantId: 1,
          name: 'Ram bắp giòn rụm',
          price: 40000,
          bestSeller: false,
        ),
      ];

      final api = _TestApiService(
        restaurants: [restaurant],
        dishesByRestaurant: {1: dishes},
      );

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            currentUser: null,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Location label displays without the downward chevron arrow
      expect(find.text('Gia Lâm - Hà Nội'), findsOneWidget);
      expect(find.byIcon(Icons.keyboard_arrow_down_rounded), findsNothing);

      // Best seller dish card shows bright highlight border without fire icon
      expect(find.byKey(const ValueKey('home_dish_bestseller_fire_101')), findsNothing);
      expect(find.byKey(const ValueKey('home_dish_bestseller_fire_102')), findsNothing);
      expect(find.byIcon(Icons.local_fire_department_rounded), findsNothing);
      expect(find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')), findsOneWidget);
      final bestCard = find.ancestor(
        of: find.text('Suất nem nướng đặc biệt'),
        matching: find.byType(EditorialMagazineCard),
      );
      expect(
        find.descendant(
          of: bestCard,
          matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')),
        ),
        findsOneWidget,
      );
      final normalCard = find.ancestor(
        of: find.text('Ram bắp giòn rụm'),
        matching: find.byType(EditorialMagazineCard),
      );
      expect(
        find.descendant(
          of: normalCard,
          matching: find.byKey(const ValueKey('editorial_magazine_bestseller_highlight')),
        ),
        findsNothing,
      );
    },
  );

  testWidgets(
    'OnboardingSurveyDialog Khẩu vị tab removes search radius section',
    (tester) async {
      tester.view.physicalSize = const Size(1080, 2400);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      final api = _TestApiService(
        restaurants: const [],
        dishesByRestaurant: const {},
      );

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: OnboardingSurveyDialog(
              api: api,
              userId: 1,
              onCompleted: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Switch to Tab 3: Khẩu vị
      await tester.tap(find.text('Khẩu vị'));
      await tester.pumpAndSettle();

      expect(find.text('Bán kính tìm kiếm quanh trường'), findsNothing);
      expect(find.text('Search Radius'), findsNothing);
      expect(find.text('Mức ngân sách tối đa mong muốn:'), findsNothing);
      expect(find.text('Không giới hạn'), findsNothing);
      expect(find.byType(Slider), findsNothing);
    },
  );
}
