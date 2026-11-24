import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_strings.dart';
import 'package:mobile/utils/display_format.dart';

void main() {
  group('DisplayFormat Test Suite', () {
    test('rating trả về null khi null hoặc âm/0, trả về chuỗi khi hợp lệ', () {
      expect(DisplayFormat.rating(null), isNull);
      expect(DisplayFormat.rating(0), isNull);
      expect(DisplayFormat.rating(-1.5), isNull);
      expect(DisplayFormat.rating(4.8), '4.8');
      expect(DisplayFormat.rating(5.0), '5.0');
    });

    test('ratingOrNew trả về Mới khi null/0', () {
      expect(DisplayFormat.ratingOrNew(null), 'Mới');
      expect(DisplayFormat.ratingOrNew(0), 'Mới');
      expect(DisplayFormat.ratingOrNew(4.7), '4.7');
    });

    test('reviewCount không bịa số k khi null hoặc 0', () {
      expect(DisplayFormat.reviewCount(null), isNull);
      expect(DisplayFormat.reviewCount(0), isNull);
      expect(DisplayFormat.reviewCount(85), '85');
      expect(DisplayFormat.reviewCount(1200), '1.2k');
      expect(DisplayFormat.reviewCount(2000), '2k');
    });

    test('greetingByTime trả về đúng buổi trong ngày', () {
      final morning = DateTime(2026, 11, 9, 8, 30);
      final lunch = DateTime(2026, 11, 9, 12, 15);
      final afternoon = DateTime(2026, 11, 9, 16, 0);
      final evening = DateTime(2026, 11, 9, 20, 0);

      expect(DisplayFormat.greetingByTime(time: morning), 'Sáng nay ăn gì nhỉ? ✨');
      expect(DisplayFormat.greetingByTime(time: lunch), 'Trưa nay ăn gì nhỉ? ✨');
      expect(DisplayFormat.greetingByTime(time: afternoon), 'Chiều nay ăn gì nhỉ? ✨');
      expect(DisplayFormat.greetingByTime(time: evening), 'Tối nay ăn gì nhỉ? ✨');
    });

    test('phone và phoneDisplay trả về giá trị thực hoặc fallback trung thực', () {
      expect(DisplayFormat.phone(null), isNull);
      expect(DisplayFormat.phone('   '), isNull);
      expect(DisplayFormat.phone('0912345678'), '0912345678');

      expect(DisplayFormat.phoneDisplay(null), 'Chưa cập nhật SĐT');
      expect(DisplayFormat.phoneDisplay('0912345678'), '0912345678');
    });

    test('goalLabel chuyển mã thành nhãn tiếng Việt', () {
      expect(DisplayFormat.goalLabel(null), 'Chưa thiết lập');
      expect(DisplayFormat.goalLabel('lose_weight'), 'Giảm cân');
      expect(DisplayFormat.goalLabel('gain_muscle'), 'Tăng cơ');
      expect(DisplayFormat.goalLabel('maintain'), 'Duy trì vóc dáng');
      expect(DisplayFormat.goalLabel('eat_healthy'), 'Ăn lành mạnh');
    });

    test('budgetLabel chuẩn hóa mức ngân sách', () {
      expect(DisplayFormat.budgetLabel(null), 'Chưa thiết lập');
      expect(DisplayFormat.budgetLabel('budget'), 'Tiết kiệm (< 40k)');
      expect(DisplayFormat.budgetLabel('moderate'), 'Tầm trung (40k - 100k)');
      expect(DisplayFormat.budgetLabel('premium'), 'Cao cấp (> 100k)');
    });

    test('dietaryLabel và allergyLabel xử lý danh sách rỗng và danh sách thật', () {
      expect(DisplayFormat.dietaryLabel(null), 'Chưa thiết lập');
      expect(DisplayFormat.dietaryLabel([]), 'Chưa thiết lập');
      expect(DisplayFormat.dietaryLabel(['eat_clean', 'keto']), 'Ăn sạch, Keto');

      expect(DisplayFormat.allergyLabel(null), 'Không có dị ứng');
      expect(DisplayFormat.allergyLabel([]), 'Không có dị ứng');
      expect(DisplayFormat.allergyLabel(['seafood', 'peanuts']), 'Hải sản, Đậu phộng');
    });

    test('distanceDisplay tính khoảng cách mét và km chuẩn', () {
      expect(DisplayFormat.distanceDisplay(null), 'Gần bạn');
      expect(DisplayFormat.distanceDisplay(0.45), '450m');
      expect(DisplayFormat.distanceDisplay(2.34), '2.3 km');
      expect(DisplayFormat.distanceDisplay(null, distanceMeters: 650), '650m');
    });

    test('AppStrings đầy đủ cặp vi và en cho mọi key', () {
      for (final key in AppStrings.keys) {
        final map = AppStrings.entry(key);
        expect(map, isNotNull, reason: 'Thiếu entry cho $key');
        expect(map!['vi'], isNotNull, reason: 'Thiếu bản vi cho $key');
        expect(map['vi']!.trim().isNotEmpty, isTrue, reason: 'Bản vi rỗng ở $key');
        expect(map['en'], isNotNull, reason: 'Thiếu bản en cho $key');
        expect(map['en']!.trim().isNotEmpty, isTrue, reason: 'Bản en rỗng ở $key');
      }
    });

    test('priceRange định dạng khoảng giá min - max chuẩn Việt', () {
      expect(DisplayFormat.priceRange(35000, 70000), '35.000đ - 70.000đ');
      expect(DisplayFormat.priceRange(45000, 45000), '45.000đ');
      expect(DisplayFormat.priceRange(0, 50000), '50.000đ');
    });
  });
}
