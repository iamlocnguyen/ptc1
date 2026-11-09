import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/app.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';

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
  Future<List<Category>> getAllCategories({bool isActiveOnly = true}) async {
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
    expect(find.text('Favourites'), findsOneWidget);
    expect(find.text('Account'), findsWidgets);

    // 4. HomeScreen nội dung đã chuyển sang English
    expect(find.text("Today's Picks"), findsOneWidget);
    expect(find.text('Popular Places'), findsOneWidget);
    expect(find.text('Discover good places'), findsOneWidget);
    expect(find.text('Noodles'), findsOneWidget);
    expect(find.text('Rice & Sticky Rice'), findsOneWidget);
    expect(find.text('Vietnamese Banh Mi'), findsOneWidget);
    expect(find.text('Coffee & Tea'), findsOneWidget);
    expect(find.text('Search places, dishes...'), findsOneWidget);

    // 5. Chuyển sang Tab Explore
    await tester.tap(find.text('Explore'));
    await tester.pumpAndSettle();

    expect(find.text('Explore restaurants'), findsOneWidget);
    expect(find.text('Near Me'), findsOneWidget);
    expect(find.text('Deals'), findsOneWidget);
    expect(find.text('Top Rated'), findsOneWidget);
    expect(find.text('Special Offer'), findsOneWidget);
    expect(find.text('Up to 30% Off'), findsOneWidget);
    expect(find.text('Claim Now'), findsOneWidget);

    // 6. Chuyển sang Tab Favourites
    await tester.tap(find.text('Favourites'));
    await tester.pumpAndSettle();

    expect(find.text('My Favourites'), findsOneWidget);
    expect(find.text('Dishes'), findsOneWidget);
    expect(find.text('Restaurants'), findsOneWidget);

    // 7. Chuyển sang Tab Account
    await tester.tap(find.text('Account'));
    await tester.pumpAndSettle();

    expect(find.text('Guest User'), findsOneWidget);
    expect(find.text('Find places near you'), findsOneWidget);
    expect(find.text('View map & menus'), findsOneWidget);
    expect(find.text('Save favorite dishes'), findsOneWidget);
    expect(find.text('Language'), findsOneWidget);
    expect(find.text('Terms & Privacy'), findsOneWidget);
    expect(find.text('App Version'), findsOneWidget);
    expect(find.text('Đăng nhập / Đăng ký'), findsOneWidget);

    // 8. Chuyển lại về Tiếng Việt
    AppLanguage.instance.setLocale(const Locale('vi'));
    await tester.pumpAndSettle();

    expect(find.text('Trang chủ'), findsOneWidget);
    expect(find.text('Khách'), findsOneWidget);
    expect(find.text('Ngôn ngữ'), findsOneWidget);
    expect(find.text('Đăng nhập / Đăng ký'), findsOneWidget);
  });
}
