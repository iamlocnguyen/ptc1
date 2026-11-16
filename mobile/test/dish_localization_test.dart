import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/restaurant_menu_widget.dart';

class FakeMenuApiService extends Fake implements ApiService {
  final List<Dish> dishes;
  FakeMenuApiService(this.dishes);

  @override
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    if (categoryId != null) {
      return dishes.where((d) => d.categoryId == categoryId).toList();
    }
    return dishes;
  }

  @override
  Future<List<Category>> getRestaurantCategories(int restaurantId) async {
    return [
      Category(id: 1, name: 'Phở & Bún', displayOrder: 1),
    ];
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Dish Localization & Bilingual Search (REQ-021)', () {
    tearDown(() {
      AppLanguage.instance.setLocale(const Locale('vi'));
    });

    final testDish = Dish(
      id: 1,
      restaurantId: 10,
      name: 'Lẩu riêu cua bắp bò',
      nameEn: 'Field Crab Hotpot with Beef Shank & Pork Cartilage',
      price: 350000.0,
      calories: 850,
      description: 'Lẩu riêu cua đồng chua thanh, thịt bắp bò mềm.',
      descriptionEn: 'Tangy field crab broth hotpot with tender beef shank.',
      categoryId: 1,
      categoryName: 'Lẩu',
      ingredients: ['Cua đồng', 'Bắp bò', 'Đậu phụ'],
    );

    final fallbackDish = Dish(
      id: 2,
      restaurantId: 10,
      name: 'Trà đá Hà Nội',
      nameEn: null,
      price: 5000.0,
      description: 'Trà tươi pha lạnh truyền thống',
      descriptionEn: '   ',
      categoryId: 1,
    );

    test('1. Dish.displayName & displayDescription trả về tiếng Việt khi AppLanguage = vi', () {
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(testDish.displayName, 'Lẩu riêu cua bắp bò');
      expect(testDish.displayDescription, 'Lẩu riêu cua đồng chua thanh, thịt bắp bò mềm.');
    });

    test('2. Dish.displayName & displayDescription trả về tiếng Anh khi AppLanguage = en', () {
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(testDish.displayName, 'Field Crab Hotpot with Beef Shank & Pork Cartilage');
      expect(testDish.displayDescription, 'Tangy field crab broth hotpot with tender beef shank.');
    });

    test('3. Fallback an toàn về tiếng Việt khi nameEn hoặc descriptionEn null/rỗng dù đang ở EN', () {
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(fallbackDish.displayName, 'Trà đá Hà Nội');
      expect(fallbackDish.displayDescription, 'Trà tươi pha lạnh truyền thống');
    });

    test('4. Dish.matchesQuery hỗ trợ tìm kiếm song ngữ cả tiếng Việt và tiếng Anh', () {
      // Tìm bằng tiếng Việt
      expect(testDish.matchesQuery('riêu cua'), isTrue);
      expect(testDish.matchesQuery('BẮP BÒ'), isTrue);
      // Tìm bằng tiếng Anh
      expect(testDish.matchesQuery('field crab'), isTrue);
      expect(testDish.matchesQuery('BEEF SHANK'), isTrue);
      expect(testDish.matchesQuery('tangy'), isTrue);
      // Từ khoá không tồn tại
      expect(testDish.matchesQuery('pizza'), isFalse);
      // Query rỗng
      expect(testDish.matchesQuery(''), isTrue);
      expect(testDish.matchesQuery('   '), isTrue);
    });

    testWidgets('5. RestaurantMenuWidget hiển thị tên tiếng Anh khi AppLanguage = en và không overflow', (WidgetTester tester) async {
      AppLanguage.instance.setLocale(const Locale('en'));

      final fakeApi = FakeMenuApiService([testDish, fallbackDish]);
      final restaurant = Restaurant(
        id: 10,
        name: 'Quán Lẩu Đồng Quê',
        nameEn: 'Countryside Hotpot Restaurant',
        address: '12 Trâu Quỳ, Gia Lâm, Hà Nội',
        latitude: 21.005,
        longitude: 105.935,
      );

      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() => tester.view.resetPhysicalSize());

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: RestaurantMenuWidget(
              restaurant: restaurant,
              api: fakeApi,
              scrollController: ScrollController(),
              onRequireLogin: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Món testDish phải hiển thị tên tiếng Anh
      expect(find.text('Field Crab Hotpot with Beef Shank & Pork Cartilage'), findsOneWidget);
      // Món fallbackDish thiếu nameEn phải hiển thị tên tiếng Việt fallback
      expect(find.text('Trà đá Hà Nội'), findsOneWidget);

      // Không có ngoại lệ RenderFlex overflow
      expect(tester.takeException(), isNull);
    });
  });
}
