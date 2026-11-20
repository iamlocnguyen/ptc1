import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Bilingual Models & Fallback Test Suite (TASK-036)', () {
    tearDown(() {
      AppLanguage.instance.setLocale(const Locale('vi'));
    });

    test('Restaurant parses bilingual fields from json and respects AppLanguage', () {
      final json = {
        'id': 101,
        'name': 'Phở Thìn Lò Đúc',
        'name_en': 'Pho Thin Lo Duc (Traditional Beef Pho)',
        'address': '13 Lò Đúc, Hà Nội',
        'latitude': 21.018,
        'longitude': 105.856,
        'description': 'Quán phở lâu đời nức tiếng Hà Thành.',
        'description_en': 'Renowned traditional Hanoi beef pho noodle restaurant.',
        'is_sponsor': true,
      };

      final restaurant = Restaurant.fromJson(json);

      expect(restaurant.name, 'Phở Thìn Lò Đúc');
      expect(restaurant.nameEn, 'Pho Thin Lo Duc (Traditional Beef Pho)');
      expect(restaurant.description, 'Quán phở lâu đời nức tiếng Hà Thành.');
      expect(restaurant.descriptionEn, 'Renowned traditional Hanoi beef pho noodle restaurant.');

      // Khi ngôn ngữ là Tiếng Việt
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(restaurant.displayName, 'Phở Thìn Lò Đúc');
      expect(restaurant.displayDescription, 'Quán phở lâu đời nức tiếng Hà Thành.');

      // Khi chuyển sang English: tên quán luôn giữ 100% tiếng Việt nguyên bản (TASK-052)
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(restaurant.displayName, 'Phở Thìn Lò Đúc');
      expect(restaurant.displayDescription, 'Renowned traditional Hanoi beef pho noodle restaurant.');
    });

    test('Restaurant falls back to Vietnamese when name_en is null, empty or whitespace', () {
      final jsonNoEn = {
        'id': 102,
        'name': 'Bún đậu Cây Bàng',
        'name_en': null,
        'address': 'Ngõ 29 Thụy Khuê',
        'latitude': 21.04,
        'longitude': 105.82,
        'description': 'Đậu mơ rán giòn mắm tôm ngon',
        'description_en': '   ',
      };

      final rest = Restaurant.fromJson(jsonNoEn);

      AppLanguage.instance.setLocale(const Locale('en'));
      // Fallback về name tiếng Việt khi name_en null
      expect(rest.displayName, 'Bún đậu Cây Bàng');
      // Fallback về description tiếng Việt khi description_en chỉ toàn khoảng trắng
      expect(rest.displayDescription, 'Đậu mơ rán giòn mắm tôm ngon');
    });

    test('Dish parses bilingual fields from json and respects AppLanguage', () {
      final json = {
        'id': 201,
        'restaurant_id': 101,
        'name': 'Phở bò tái lăn',
        'name_en': 'Stir-fried Rare Beef Pho',
        'price': 65000.0,
        'description': 'Thịt bò xào lăn thơm phức cùng nước dùng đậm đà.',
        'description_en': 'Wok-tossed beef in rich aromatic bone broth.',
      };

      final dish = Dish.fromJson(json);

      expect(dish.name, 'Phở bò tái lăn');
      expect(dish.nameEn, 'Stir-fried Rare Beef Pho');
      expect(dish.descriptionEn, 'Wok-tossed beef in rich aromatic bone broth.');

      // Tiếng Việt
      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(dish.displayName, 'Phở bò tái lăn');
      expect(dish.displayDescription, 'Thịt bò xào lăn thơm phức cùng nước dùng đậm đà.');

      // English
      AppLanguage.instance.setLocale(const Locale('en'));
      expect(dish.displayName, 'Stir-fried Rare Beef Pho');
      expect(dish.displayDescription, 'Wok-tossed beef in rich aromatic bone broth.');
    });

    test('Dish falls back to Vietnamese when name_en is null, empty or whitespace', () {
      final jsonDishNoEn = {
        'id': 202,
        'restaurant_id': 101,
        'name': 'Quẩy giòn',
        'name_en': '',
        'price': 10000.0,
        'description': 'Quẩy ăn kèm phở nóng',
        'description_en': null,
      };

      final dish = Dish.fromJson(jsonDishNoEn);

      AppLanguage.instance.setLocale(const Locale('en'));
      // Khi name_en rỗng -> fallback về name tiếng Việt
      expect(dish.displayName, 'Quẩy giòn');
      // Khi description_en null -> fallback về description tiếng Việt
      expect(dish.displayDescription, 'Quẩy ăn kèm phở nóng');
    });

    test('FeaturedDish parses bilingual name and fallback accurately', () {
      final featuredWithEn = FeaturedDish.fromJson({
        'id': 301,
        'name': 'Cơm tấm sườn bì chả',
        'name_en': 'Broken Rice with Grilled Pork & Egg Meatloaf',
        'price': 55000.0,
      });

      final featuredWithoutEn = FeaturedDish.fromJson({
        'id': 302,
        'name': 'Canh khổ qua dồn thịt',
        'price': 25000.0,
      });

      AppLanguage.instance.setLocale(const Locale('vi'));
      expect(featuredWithEn.displayName, 'Cơm tấm sườn bì chả');
      expect(featuredWithoutEn.displayName, 'Canh khổ qua dồn thịt');

      AppLanguage.instance.setLocale(const Locale('en'));
      expect(featuredWithEn.displayName, 'Broken Rice with Grilled Pork & Egg Meatloaf');
      expect(featuredWithoutEn.displayName, 'Canh khổ qua dồn thịt');
    });

    test('toJson serializes name_en and description_en correctly', () {
      final dish = Dish(
        id: 1,
        restaurantId: 2,
        name: 'Bún chả',
        nameEn: 'Hanoi Bun Cha',
        price: 50000,
        description: 'Chả nướng than hoa',
        descriptionEn: 'Charcoal grilled pork',
      );

      final map = dish.toJson();
      expect(map['name'], 'Bún chả');
      expect(map['name_en'], 'Hanoi Bun Cha');
      expect(map['description_en'], 'Charcoal grilled pork');
    });

    test('Restaurant parses image_url and prioritizes it over recommendation', () {
      final rWithImg = Restaurant.fromJson({
        'id': 100,
        'name': 'BÚN ĐẬU KIỀU GIA',
        'latitude': 21.0,
        'longitude': 105.0,
        'image_url': 'https://img.com/bundau.jpg',
      });
      expect(rWithImg.rawImageUrl, 'https://img.com/bundau.jpg');
      expect(rWithImg.imageUrl, 'https://img.com/bundau.jpg');

      // Khi không có image_url thì fallback sang recommendation.featuredDish.imageUrl
      final rFallbackRec = Restaurant.fromJson({
        'id': 101,
        'name': 'Phở Cồ',
        'latitude': 21.0,
        'longitude': 105.0,
        'recommendation': {
          'score': 0.95,
          'featured_dish': {
            'id': 200,
            'name': 'Phở bò tái lăn',
            'image_url': 'https://img.com/phobo.jpg',
          },
        },
      });
      expect(rFallbackRec.rawImageUrl, isNull);
      expect(rFallbackRec.imageUrl, 'https://img.com/phobo.jpg');

      // Khi rỗng cả 2
      final rEmpty = Restaurant.fromJson({
        'id': 102,
        'name': 'Quán Trống',
        'latitude': 21.0,
        'longitude': 105.0,
      });
      expect(rEmpty.rawImageUrl, isNull);
      expect(rEmpty.imageUrl, isNull);
    });
  });
}
