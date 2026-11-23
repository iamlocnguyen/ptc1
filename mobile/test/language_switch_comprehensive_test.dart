import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/app.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/auth_form_modal.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';
import 'package:mobile/widgets/search_history_block.dart';

class LanguageTestMockApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Pho Ha Noi',
        latitude: 21.0,
        longitude: 105.9,
        rating: 4.8,
        distanceKm: 1.2,
        isSponsor: true,
        address: 'Gia Lam, Ha Noi',
        openTime: '08:00',
        closeTime: '22:00',
        recommendation: RestaurantRecommendation(
          score: 0.9,
          featuredDish: FeaturedDish(id: 1, name: 'Pho Bo', price: 40000),
        ),
      ),
    ];
  }

  @override
  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async {
    return [
      Category(id: 1, name: 'Phở, Bún & Món nước'),
      Category(id: 2, name: 'Cơm & Xôi'),
      Category(id: 3, name: 'Bánh mì'),
      Category(id: 4, name: 'Cà phê & Thức uống giải khát'),
    ];
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    return [];
  }

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    return [
      Dish(
        id: 101,
        restaurantId: restaurantId,
        categoryId: 1,
        categoryName: 'Phở, Bún & Món nước',
        name: 'Pho Bo Tai Lan',
        price: 55000,
        calories: 520,
        spicyLevel: 1,
        mealType: 'Sáng, Trưa',
        allergens: ['Hải sản', 'Đậu phộng'],
        ingredients: ['Beef', 'Rice noodle'],
        description: 'Classic northern pho',
      ),
    ];
  }

  @override
  Future<List<String>> getAllergens({bool forceRefresh = false}) async {
    return ['Hải sản', 'Đậu phộng', 'Trứng', 'Sữa bò', 'Gluten', 'Đậu nành', 'Tôm'];
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    return UserProfile(
      id: 1,
      userId: userId,
      heightCm: 170,
      weightKg: 65,
      bmi: 22.5,
      targetGoal: 'lose_weight',
      budgetRange: 'budget',
      dietaryPreferences: ['eat_clean'],
      allergies: ['seafood'],
    );
  }
}

/// Kiểm tra toàn bộ Text hiển thị trên màn hình (bỏ qua tên riêng hoặc marker ẩn Opacity = 0)
void _expectNoLeakedVietnameseUiText(WidgetTester tester, {Set<String> allowProperNouns = const {}}) {
  final vnPattern = RegExp(r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]', caseSensitive: false);
  final leaked = <String>[];

  for (final element in find.byType(Text).evaluate()) {
    final textWidget = element.widget as Text;
    final data = textWidget.data ?? textWidget.textSpan?.toPlainText() ?? '';
    if (data.trim().isEmpty) continue;
    if (data == 'Tiếng Việt') continue;
    if (allowProperNouns.any((p) => data.contains(p))) continue;

    // Bỏ qua các widget ẩn có Opacity == 0.0 phục vụ tương thích test cũ
    bool isHidden = false;
    element.visitAncestorElements((ancestor) {
      if (ancestor.widget is Opacity && (ancestor.widget as Opacity).opacity == 0.0) {
        isHidden = true;
        return false;
      }
      return true;
    });
    if (isHidden) continue;

    if (vnPattern.hasMatch(data)) {
      leaked.add(data);
    }
  }

  expect(leaked, isEmpty, reason: 'Phát hiện chuỗi tiếng Việt còn sót ở chế độ Tiếng Anh: $leaked');
}

void main() {
  testWidgets('Kiểm thử chuyển đổi tiếng Anh toàn diện trên các màn hình', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      AppLanguage.instance.setLocale(const Locale('vi'));
    });

    final api = LanguageTestMockApiService();
    await tester.pumpWidget(Ptc1App(apiService: api));
    await tester.pumpAndSettle();

    // 1. Mặc định là Tiếng Việt
    expect(find.text('Trang chủ'), findsOneWidget);
    expect(find.text('Khám phá'), findsOneWidget);
    expect(find.text('Bản đồ'), findsOneWidget);
    expect(find.text('Đã lưu'), findsOneWidget);
    expect(find.text('Cá nhân'), findsOneWidget);
    expect(find.text('Gợi ý hôm nay'), findsOneWidget);
    expect(find.text('Quán nổi bật'), findsOneWidget);

    // 2. Chuyển sang Tiếng Anh
    AppLanguage.instance.setLocale(const Locale('en'));
    await tester.pumpAndSettle();

    // 3. Tab NavigationBar đã sang English
    expect(find.text('Home'), findsOneWidget);
    expect(find.text('Explore'), findsOneWidget);
    expect(find.text('Map'), findsOneWidget);
    expect(find.text('Account'), findsWidgets);

    // 4. HomeScreen nội dung đã chuyển sang English
    expect(find.text("Today's Picks"), findsOneWidget);
    expect(find.text('Popular Places'), findsOneWidget);
    expect(find.text('Food Categories'), findsOneWidget);
    expect(find.text('Not sure what to eat today?'), findsOneWidget);
    expect(find.byKey(const ValueKey('home_search_button')), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester, allowProperNouns: {'Pho Ha Noi', 'Gia Lam, Ha Noi', 'Gia Lam - Hanoi'});

    // 5. Chuyển sang Tab Explore
    await tester.tap(find.text('Explore'));
    await tester.pumpAndSettle();

    expect(find.text('Explore restaurants'), findsOneWidget);
    expect(find.text('Discover good places'), findsOneWidget);
    expect(find.text('Anything Works!'), findsOneWidget);
    expect(find.text('Body & Calorie Match'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester, allowProperNouns: {'Pho Ha Noi', 'Gia Lam, Ha Noi'});

    // 6. Chuyển sang Tab Account
    await tester.tap(find.text('Account').first);
    await tester.pumpAndSettle();

    expect(find.text('Guest User'), findsOneWidget);
    expect(find.text('Find places near you'), findsOneWidget);
    expect(find.text('View map & menus'), findsOneWidget);
    expect(find.text('Save favorite dishes'), findsOneWidget);
    expect(find.text('Settings'), findsNothing);
    expect(find.text('Language'), findsNothing);
    expect(find.text('Terms & Privacy'), findsNothing);
    expect(find.text('App Version'), findsNothing);
    expect(find.text('Log in / Sign up'), findsOneWidget);
    expect(find.text('Đăng nhập / Đăng ký'), findsNothing);
    _expectNoLeakedVietnameseUiText(tester, allowProperNouns: {'Pho Ha Noi', 'Gia Lam, Ha Noi'});

    // 7. Mở tính năng Favourites bên trong Tab Account
    expect(find.text('Saved Favourites'), findsOneWidget);
    await tester.tap(find.text('Saved Favourites'));
    await tester.pumpAndSettle();

    expect(find.text('My Favourites'), findsOneWidget);
    expect(find.text('Dishes'), findsOneWidget);
    expect(find.text('Restaurants'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester, allowProperNouns: {'Pho Ha Noi', 'Gia Lam, Ha Noi'});
    await tester.tap(find.byIcon(Icons.arrow_back_rounded));
    await tester.pumpAndSettle();

    // 8. Chuyển lại về Tiếng Việt
    AppLanguage.instance.setLocale(const Locale('vi'));
    await tester.pumpAndSettle();

    expect(find.text('Trang chủ'), findsOneWidget);
    expect(find.text('Khách'), findsOneWidget);
    expect(find.text('Cài đặt'), findsNothing);
    expect(find.text('Ngôn ngữ'), findsNothing);
    expect(find.text('Đăng nhập / Đăng ký'), findsOneWidget);
  });

  testWidgets('Kiểm thử SearchScreen, Detail, AuthModal, Onboarding & Survey hoàn toàn sang Tiếng Anh', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      AppLanguage.instance.setLocale(const Locale('vi'));
      SearchHistoryManager.clear();
      SearchHistoryManager.add('Phở');
      SearchHistoryManager.add('Bún bò');
      SearchHistoryManager.add('Cơm tấm');
      SearchHistoryManager.add('Lẩu');
      SearchHistoryManager.add('Cà phê');
    });

    final api = LanguageTestMockApiService();
    AppLanguage.instance.setLocale(const Locale('en'));
    SearchHistoryManager.clear();
    SearchHistoryManager.add('Phở');
    SearchHistoryManager.add('Bún bò');
    SearchHistoryManager.add('Cơm tấm');
    SearchHistoryManager.add('Lẩu');
    SearchHistoryManager.add('Cà phê');

    // 1. SearchScreen
    await tester.pumpWidget(MaterialApp(
      home: SearchScreen(
        api: api,
        onRequireLogin: () {},
        currentWeather: CurrentWeather(
          temperature: 20,
          condition: 'Clouds',
          description: 'Mây thưa',
          latitude: 21.0,
          longitude: 105.9,
        ),
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.text("Today's Trending Searches"), findsOneWidget);
    expect(find.text('Beef Pho'), findsOneWidget);
    expect(find.text('Hotpot'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester);

    // 2. RestaurantDetailScreen
    final resList = await api.getRestaurants();
    await tester.pumpWidget(MaterialApp(
      home: RestaurantDetailScreen(
        api: api,
        restaurant: resList.first,
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Sponsored'), findsOneWidget);
    expect(find.text('Directions'), findsOneWidget);
    expect(find.text('55,000 VND'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester, allowProperNouns: {'Pho Ha Noi', 'Gia Lam, Ha Noi', 'Pho Bo Tai Lan'});

    // 3. AuthFormModal
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: AuthFormModal(
          api: api,
          onSuccess: (_) {},
        ),
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Customer Sign In'), findsOneWidget);
    expect(find.text('Demo accounts (1-tap sign in):'), findsNothing);
    expect(find.text('Forgot password?'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester);

    // 4. NutritionSurveyScreen
    await tester.pumpWidget(MaterialApp(
      home: NutritionSurveyScreen(api: api),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Basic Info'), findsOneWidget);
    expect(find.text('Nutrition Goal'), findsOneWidget);
    expect(find.text('Spice Preference'), findsOneWidget);
    expect(find.text('Continue'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester);

    // 5. OnboardingSurveyDialog
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: OnboardingSurveyDialog(
          api: api,
          userId: 1,
          onCompleted: () {},
        ),
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.text('Noodles & Soups'), findsOneWidget);
    expect(find.text('Rice & Sticky Rice'), findsOneWidget);
    expect(find.text('Save & Finish'), findsOneWidget);
    _expectNoLeakedVietnameseUiText(tester);
  });
}
