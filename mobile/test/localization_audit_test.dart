import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/utils/display_format.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/screens/restaurant_detail_screen.dart';

class FakeDetailApiService extends Fake implements ApiService {
  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    return [
      Dish(
        id: 1,
        restaurantId: restaurantId,
        name: 'Phở bò tái lăn',
        nameEn: 'Wok-tossed Rare Beef Pho',
        price: 65000,
        description: 'Phở bò xào lăn thơm phức nước dùng đậm đà',
        descriptionEn: 'Aromatic wok-tossed beef pho in rich bone broth',
      ),
    ];
  }

  @override
  Future<List<Category>> getRestaurantCategories(int restaurantId) async {
    return [];
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('TASK-052 Localization Audit: All in English except Restaurant Names', () {
    tearDown(() {
      AppLanguage.instance.setLocale(const Locale('vi'));
    });

    final testRestaurant = Restaurant(
      id: 101,
      name: 'Phở Thìn Lò Đúc',
      nameEn: 'Pho Thin Lo Duc (Should Not Be Used)',
      address: '13 Lò Đúc, Hai Bà Trưng, Hà Nội',
      latitude: 21.018,
      longitude: 105.856,
      description: 'Quán phở truyền thống nổi tiếng với phở tái lăn áp chảo.',
      descriptionEn: 'Traditional Vietnamese pho restaurant famous for stir-fried rare beef pho.',
      openTime: '06:00',
      closeTime: '22:00',
      isSponsor: true,
    );

    test('1. Restaurant.displayName LUÔN giữ 100% tên quán tiếng Việt gốc kể cả khi bật English', () {
      // Khi ở chế độ tiếng Việt
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(testRestaurant.name, 'Phở Thìn Lò Đúc');
      expect(testRestaurant.displayName, 'Phở Thìn Lò Đúc');

      // Khi chuyển sang chế độ English
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(testRestaurant.name, 'Phở Thìn Lò Đúc');
      expect(testRestaurant.displayName, 'Phở Thìn Lò Đúc'); // Tuyệt đối không dịch tên quán
    });

    test('2. Restaurant.displayDescription trả về tiếng Anh khi bật English và tiếng Việt khi ở VI', () {
      // Tiếng Việt
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(testRestaurant.displayDescription, 'Quán phở truyền thống nổi tiếng với phở tái lăn áp chảo.');

      // Tiếng Anh
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(testRestaurant.displayDescription, 'Traditional Vietnamese pho restaurant famous for stir-fried rare beef pho.');
    });

    test('3. DisplayFormat.dietaryTagLabel dịch chính xác các thẻ tag đặc trưng sang tiếng Anh', () {
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(DisplayFormat.dietaryTagLabel('Chuẩn vị'), 'Authentic Flavor');
      expect(DisplayFormat.dietaryTagLabel('Món tươi ngon'), 'Fresh & Delicious');
      expect(DisplayFormat.dietaryTagLabel('Đặc sản Gia Lâm'), 'Gia Lam Specialty');
      expect(DisplayFormat.dietaryTagLabel('Ăn chay'), 'Vegetarian');

      // Khi ở tiếng Việt thì giữ nguyên
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(DisplayFormat.dietaryTagLabel('Chuẩn vị'), 'Chuẩn vị');
      expect(DisplayFormat.dietaryTagLabel('Đặc sản Gia Lâm'), 'Đặc sản Gia Lâm');
    });

    test('4. DisplayFormat.mealTypeLabel dịch chính xác bữa ăn kể cả Bữa xế / Ăn vặt', () {
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(DisplayFormat.mealTypeLabel('Bữa xế / Ăn vặt'), 'Afternoon Snack');
      expect(DisplayFormat.mealTypeLabel('Bữa sáng'), 'Breakfast');
      expect(DisplayFormat.mealTypeLabel('Bữa trưa'), 'Lunch');
      expect(DisplayFormat.mealTypeLabel('Bữa tối'), 'Dinner');
      expect(DisplayFormat.mealTypeLabel('Cả ngày'), 'All day');

      // Khi ở tiếng Việt
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(DisplayFormat.mealTypeLabel('Bữa xế / Ăn vặt'), 'Bữa xế / Ăn vặt');
    });

    test('5. DisplayFormat.ingredientLabel dịch 134 nguyên liệu F&B sang tiếng Anh chuẩn xác', () {
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(DisplayFormat.ingredientLabel('Thịt bò bắp hoa'), 'Marbled Beef Shank');
      expect(DisplayFormat.ingredientLabel('Cua biển Cà Mau'), 'Ca Mau Sea Crab');
      expect(DisplayFormat.ingredientLabel('Nấm mộc nhĩ'), 'Wood Ear Mushrooms');
      expect(DisplayFormat.ingredientLabel('Trân châu đen dẻo dai'), 'Chewy Black Boba Pearls');
      expect(DisplayFormat.ingredientLabel('Cà phê Robusta Đắk Lắk'), 'Dak Lak Robusta Coffee');
      expect(DisplayFormat.ingredientLabel('Quẩy giòn vàng ruộm'), 'Golden Crispy Dough Sticks');

      // Khi ở tiếng Việt
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(DisplayFormat.ingredientLabel('Thịt bò bắp hoa'), 'Thịt bò bắp hoa');
    });

    testWidgets('6. RestaurantDetailScreen hiển thị tên quán tiếng Việt và mô tả tiếng Anh khi bật English', (WidgetTester tester) async {
      tester.view.physicalSize = const Size(800, 1600);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      AppLanguage.instance.setLocale(const Locale('en'));

      await tester.pumpWidget(
        MaterialApp(
          home: RestaurantDetailScreen(
            restaurant: testRestaurant,
            api: FakeDetailApiService(),
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Tên quán giữ nguyên bản gốc tiếng Việt
      expect(find.text('Phở Thìn Lò Đúc'), findsWidgets);
      // Tên món ăn hiển thị bằng tiếng Anh (ở Tab thực đơn index 0)
      expect(find.text('Wok-tossed Rare Beef Pho'), findsOneWidget);

      // Mô tả quán hiển thị bằng tiếng Anh (nằm ở header)
      expect(find.text('Traditional Vietnamese pho restaurant famous for stir-fried rare beef pho.'), findsOneWidget);
    });
  });
}
