import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';
import 'package:mobile/services/api_service.dart';

class RealBindingMockApiService extends ApiService {
  final List<Restaurant> mockRestaurants;
  final List<Dish> mockDishes;
  final List<FavouriteDish> mockFavourites;
  final UserProfile? mockProfile;
  final bool shouldThrow;

  RealBindingMockApiService({
    this.mockRestaurants = const [],
    this.mockDishes = const [],
    this.mockFavourites = const [],
    this.mockProfile,
    this.shouldThrow = false,
  });

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    if (shouldThrow) throw Exception('Network error');
    return mockRestaurants;
  }

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    if (shouldThrow) throw Exception('Network error');
    return mockDishes;
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    if (shouldThrow) throw Exception('Network error');
    return mockFavourites;
  }

  @override
  Future<UserProfile> getUserProfile(int userId) async {
    if (shouldThrow) throw Exception('Network error');
    return mockProfile ??
        UserProfile(
          id: 1,
          userId: userId,
          isOnboarded: false,
        );
  }
}

void main() {
  testWidgets('ExploreScreen hiển thị đúng danh sách quán thật từ backend và không dùng mock khi rỗng', (tester) async {
    final emptyApi = RealBindingMockApiService(mockRestaurants: []);
    await tester.pumpWidget(
      MaterialApp(
        home: ExploreScreen(
          api: emptyApi,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Không được xuất hiện các quán trong mock data cũ
    expect(find.text('Nhà hàng Hải Sản Biển Xanh'), findsNothing);
    expect(find.text('Quán Bún Riêu Cô Lan'), findsNothing);
    expect(find.text('Pizza House'), findsNothing);
    // Phải hiển thị thông báo rỗng chuẩn
    expect(find.text('Không tìm thấy quán ăn phù hợp'), findsOneWidget);
  });

  testWidgets('RestaurantDetailScreen hiển thị thông tin thật và menu từ backend, nút Chỉ đường', (tester) async {
    final realRestaurant = Restaurant(
      id: 99,
      name: 'Quán Phở Thật 100%',
      address: '99 Phố Huế, Hai Bà Trưng',
      phone: '0901234567',
      openTime: '07:00',
      closeTime: '21:00',
      latitude: 21.018,
      longitude: 105.851,
      rating: 4.9,
      serviceLicenses: ['Gia truyền', 'Sạch sẽ'],
    );

    final api = RealBindingMockApiService(
      mockDishes: [
        Dish(
          id: 901,
          restaurantId: 99,
          name: 'Phở Bò Tái Lăn Thật',
          price: 55000,
          calories: 450,
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: RestaurantDetailScreen(
          api: api,
          restaurant: realRestaurant,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Quán Phở Thật 100%'), findsOneWidget);
    expect(find.text('Phở Bò Tái Lăn Thật'), findsOneWidget);
    expect(find.text('4.9'), findsOneWidget);
    expect(find.text('Chỉ đường'), findsOneWidget);
    // Không xuất hiện món nướng mock cũ
    expect(find.text('Ba chỉ nướng'), findsNothing);
    // Không có badge 1/8 bịa đặt
    expect(find.text('1/8'), findsNothing);
  });

  testWidgets('FavouritesScreen hiển thị Empty State khi chưa có món, không dùng sample mock', (tester) async {
    final api = RealBindingMockApiService(mockFavourites: []);
    await tester.pumpWidget(
      MaterialApp(
        home: FavouritesScreen(
          api: api,
          currentUser: RoleLoginResponse(
            role: 'user',
            id: 10,
            email: 'user10@gmail.com',
            sessionId: 'sess_10',
          ),
          onRequireLogin: () {},
          onExplore: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Món ăn'));
    await tester.pumpAndSettle();

    expect(find.text('Chưa có món yêu thích nào'), findsOneWidget);
  });

  testWidgets('HomeScreen hiển thị quán thật và không chứa đánh giá ảo 2.1k', (tester) async {
    final realRestaurant = Restaurant(
      id: 1,
      name: 'Bún Chả Hương Liên Thật',
      address: '24 Lê Văn Hưu',
      latitude: 21.018,
      longitude: 105.851,
      rating: 4.6,
      recommendation: RestaurantRecommendation(
        score: 0.95,
        featuredDish: FeaturedDish(id: 10, name: 'Bún Chả Đặc Biệt', price: 45000),
      ),
    );

    final api = RealBindingMockApiService(mockRestaurants: [realRestaurant]);
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: api,
          currentUser: RoleLoginResponse(
            role: 'user',
            id: 1,
            email: 'user@test.com',
            sessionId: 'sess',
          ),
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('2.1k đánh giá'), findsNothing);
    expect(find.text('Bún Chả Hương Liên Thật'), findsWidgets);
    expect(find.text('4.6'), findsWidgets);
  });

  testWidgets('AccountScreen hiển thị hồ sơ dinh dưỡng thật từ UserProfile API', (tester) async {
    final realProfile = UserProfile(
      id: 1,
      userId: 1,
      heightCm: 175,
      weightKg: 68,
      bmi: 22.2,
      bmiCategory: 'normal',
      targetGoal: 'gain_muscle',
      dietaryPreferences: ['eat_clean'],
      allergies: ['peanuts'],
      budgetRange: 'moderate',
      isOnboarded: true,
    );

    final api = RealBindingMockApiService(mockProfile: realProfile);
    await tester.pumpWidget(
      MaterialApp(
        home: AccountScreen(
          api: api,
          currentUser: RoleLoginResponse(
            role: 'user',
            id: 1,
            fullName: 'Lê Văn Thật',
            email: 'le.van.that@test.com',
            sessionId: 'sess',
          ),
          onLoginSuccess: (_) {},
          onLogout: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Lê Văn Thật'), findsOneWidget);
    expect(find.textContaining('BMI 22.2'), findsOneWidget);
    expect(find.textContaining('Tăng cơ'), findsWidgets);
    expect(find.text('Hồ sơ dinh dưỡng'), findsOneWidget);
  });

  testWidgets('NutritionSurveyScreen nạp dữ liệu hồ sơ đã lưu của user', (tester) async {
    final realProfile = UserProfile(
      id: 1,
      userId: 1,
      heightCm: 180,
      weightKg: 75,
      birthYear: 1998,
      targetGoal: 'lose_weight',
      budgetRange: 'premium',
      spicyTolerance: 'hot',
    );

    final api = RealBindingMockApiService(mockProfile: realProfile);
    await tester.pumpWidget(
      MaterialApp(
        home: NutritionSurveyScreen(
          api: api,
          currentUser: RoleLoginResponse(
            role: 'user',
            id: 1,
            email: 'user@test.com',
            sessionId: 'sess',
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('180'), findsOneWidget);
    expect(find.text('75'), findsOneWidget);
    expect(find.text('Giảm cân'), findsOneWidget);
  });
}
