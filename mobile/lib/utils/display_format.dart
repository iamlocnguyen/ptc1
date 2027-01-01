import '../l10n/app_language.dart';
import '../l10n/app_strings.dart';

/// Tiện ích chuẩn hóa hiển thị dữ liệu thật trên toàn bộ ứng dụng PTC1.
/// Loại bỏ hoàn toàn việc bịa đặt số liệu hoặc gán giá trị mặc định ảo.
class DisplayFormat {
  static String _removeVietnameseDiacritics(String str) {
    var result = str.toLowerCase();
    const withDia = 'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ';
    const withoutDia = 'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd';
    for (int i = 0; i < withDia.length; i++) {
      result = result.replaceAll(withDia[i], withoutDia[i]);
    }
    return result;
  }

  static String _slug(String raw) {
    return _removeVietnameseDiacritics(raw.trim())
        .replaceAll(RegExp(r'[^a-z0-9]+'), '_')
        .replaceAll(RegExp(r'^_+|_+$'), '');
  }

  static String _localized(String prefix, String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return raw;
    final key = '$prefix.${_slug(trimmed)}';
    return AppStrings.maybe(AppLanguage.instance.locale.languageCode, key) ?? trimmed;
  }

  /// Dịch tên danh mục món ăn từ Backend sang ngôn ngữ hiện tại (fallback giữ nguyên nếu lạ)
  static String categoryLabel(String? raw) {
    if (raw == null || raw.trim().isEmpty) return tr('category_chip');
    return _localized('cat', raw);
  }

  /// Dịch từng dị ứng (hỗ trợ cả key tiếng Anh 'seafood' lẫn tiếng Việt 'Hải sản', 'Đậu phộng'...)
  static String allergyItemLabel(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return trimmed;
    return _localized('alg', trimmed);
  }

  /// Dịch thẻ đặc trưng món ăn (dietary tags, vd: 'Chuẩn vị', 'Món tươi ngon', 'Đặc sản Gia Lâm')
  static String dietaryTagLabel(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return trimmed;
    return _localized('tag', trimmed);
  }

  /// Dịch tên nguyên liệu ẩm thực F&B chuẩn hóa sang tiếng Anh
  static String ingredientLabel(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return trimmed;
    return _localized('ing', trimmed);
  }

  /// Dịch mô tả thời tiết từ Backend (ví dụ 'Mây thưa', 'Mưa nhẹ')
  static String weatherDescription(String? raw) {
    if (raw == null || raw.trim().isEmpty) return tr('wx.troi_dep');
    return _localized('wx', raw);
  }

  /// Dịch nhãn loại bữa ăn (hỗ trợ nhiều bữa phân tách bằng dấu phẩy)
  static String mealTypeLabel(String? raw) {
    if (raw == null || raw.trim().isEmpty) return tr('meal.bua_an');
    final parts = raw.split(',').map((e) => e.trim()).where((e) => e.isNotEmpty);
    return parts.map((p) => _localized('meal', p)).join(', ');
  }

  /// Dịch các từ khoá tìm kiếm mặc định sang ngôn ngữ hiện tại (giữ nguyên truy vấn tuỳ ý)
  static String searchTagLabel(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return raw;
    return _localized('hist', trimmed);
  }

  /// Dịch mức độ cay
  static String spicyLabel(String? raw) {
    if (raw == null || raw.trim().isEmpty) return '';
    return _localized('spicy', raw);
  }

  /// Format thời gian di chuyển theo ngôn ngữ hiện tại
  static String durationLabel(int totalMinutes) {
    if (totalMinutes < 1) return tr('duration_under_1m');
    if (totalMinutes < 60) return trArgs('duration_mins', {'m': totalMinutes});
    final hours = totalMinutes ~/ 60;
    final mins = totalMinutes % 60;
    return mins > 0
        ? trArgs('duration_hours_mins', {'h': hours, 'm': mins})
        : trArgs('duration_hours', {'h': hours});
  }

  /// Format giá tiền gọn trên card ('45.000đ' ở VI, '45,000 VND' ở EN)
  static String priceShort(double price) {
    final intVal = price.round();
    if (AppLanguage.instance.isVietnamese) {
      final formatted = intVal.toString().replaceAllMapped(
        RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
        (m) => '${m[1]}.',
      );
      return '$formatted\u0111';
    }
    final formatted = intVal.toString().replaceAllMapped(
      RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
      (m) => '${m[1]},',
    );
    return '$formatted VND';
  }

  /// Format khoảng giá từ bao nhiêu đến bao nhiêu (ví dụ: '30.000đ - 65.000đ' ở VI, '30,000 - 65,000 VND' ở EN)
  static String priceRange(double min, double max) {
    if (min <= 0 && max <= 0) return '';
    if (min <= 0) return priceShort(max);
    if (max <= 0 || (min - max).abs() < 1) return priceShort(min);
    final minVal = min.round();
    final maxVal = max.round();
    if (AppLanguage.instance.isVietnamese) {
      final fMin = minVal.toString().replaceAllMapped(
        RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
        (m) => '${m[1]}.',
      );
      final fMax = maxVal.toString().replaceAllMapped(
        RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
        (m) => '${m[1]}.',
      );
      return '$fMin\u0111 - $fMax\u0111';
    }
    final fMin = minVal.toString().replaceAllMapped(
      RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
      (m) => '${m[1]},',
    );
    final fMax = maxVal.toString().replaceAllMapped(
      RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
      (m) => '${m[1]},',
    );
    return '$fMin - $fMax VND';
  }
  /// Format điểm đánh giá: null, NaN/Inf, <= 0 hoặc > 5 trả về null để UI không hiển thị số ảo.
  static String? rating(double? r) {
    if (r == null || !r.isFinite || r <= 0 || r > 5.0) return null;
    return r.toStringAsFixed(1);
  }

  /// Trả về điểm đánh giá hoặc nhãn 'Mới' / 'New' nếu chưa có điểm
  static String ratingOrNew(double? r) {
    final formatted = rating(r);
    return formatted ?? tr('badge_new');
  }

  /// Format số lượt đánh giá: null hoặc <= 0 trả về null (không bịa số k đánh giá)
  static String? reviewCount(int? count) {
    if (count == null || count <= 0) return null;
    if (count >= 1000) {
      final k = (count / 1000).toStringAsFixed(1);
      return '${k.endsWith(".0") ? (count ~/ 1000).toString() : k}k';
    }
    return '$count';
  }

  /// Format cụm lượt đánh giá đầy đủ (vd: '(120 đánh giá)') hoặc null nếu chưa có đánh giá thật
  static String? reviewsSummary(int? count) {
    final c = reviewCount(count);
    if (c == null) return null;
    return AppLanguage.instance.isVietnamese ? '($c đánh giá)' : '($c reviews)';
  }

  /// Format calories thật của món ăn; trả về null nếu chưa có dữ liệu hoặc ngoài miền 1..5000 (không bịa 520 kcal)
  static String? caloriesDisplay(int? calories) {
    if (calories == null || calories <= 0 || calories > 5000) return null;
    return '$calories kcal';
  }

  /// Format dòng phụ thời tiết từ dữ liệu thật (feelsLike, humidity); không bịa dải nhiệt 24° - 32°
  static String? weatherSubline({double? feelsLike, int? humidity}) {
    final parts = <String>[];
    if (feelsLike != null && feelsLike.isFinite) {
      parts.add(
        AppLanguage.instance.isVietnamese
            ? 'Cảm giác ${feelsLike.round()}°'
            : 'Feels like ${feelsLike.round()}°',
      );
    }
    if (humidity != null && humidity >= 0 && humidity <= 100) {
      parts.add(
        AppLanguage.instance.isVietnamese
            ? 'Độ ẩm $humidity%'
            : 'Humidity $humidity%',
      );
    }
    return parts.isEmpty ? null : parts.join(' • ');
  }

  /// Lời chào động theo buổi thực tế trong ngày dựa trên giờ hệ thống
  static String greetingByTime({DateTime? time}) {
    final hour = (time ?? DateTime.now()).hour;
    if (hour >= 5 && hour < 11) {
      return tr('greeting_morning');
    } else if (hour >= 11 && hour < 14) {
      return tr('greeting_noon');
    } else if (hour >= 14 && hour < 18) {
      return tr('greeting_afternoon');
    } else {
      return tr('greeting_evening');
    }
  }

  /// Format số điện thoại an toàn: loại bỏ khoảng trắng thừa, null nếu rỗng
  static String? phone(String? p) {
    if (p == null || p.trim().isEmpty) return null;
    return p.trim();
  }

  /// Chuẩn hóa chuỗi địa chỉ: loại bỏ dấu phẩy/khoảng trắng thừa ở đầu, cuối hoặc lặp liên tiếp.
  /// Ví dụ: `", Gia Lâm, Hà Nội"` -> `"Gia Lâm, Hà Nội"`. Trả về `null` nếu rỗng sau khi chuẩn hóa.
  static String? address(String? raw) {
    if (raw == null) return null;
    final parts = raw
        .split(',')
        .map((part) => part.trim().replaceAll(RegExp(r'\s+'), ' '))
        .where((part) => part.isNotEmpty)
        .toList();
    if (parts.isEmpty) return null;
    return parts.join(', ');
  }

  /// Nhãn hiển thị số điện thoại (fallback trung thực khi chưa có)
  static String phoneDisplay(String? p) {
    return phone(p) ?? tr('phone_not_updated');
  }

  /// Nhãn mục tiêu dinh dưỡng từ mã lưu trữ backend
  static String goalLabel(String? goal) {
    if (goal == null || goal.trim().isEmpty) return tr('not_set');
    switch (goal.toLowerCase()) {
      case 'lose_weight':
      case 'weight_loss':
        return tr('goal_lose_weight');
      case 'gain_muscle':
      case 'muscle_gain':
      case 'gain_weight':
        return tr('goal_gain_muscle');
      case 'maintain':
      case 'maintenance':
      case 'maintain_weight':
        return tr('goal_maintain');
      case 'eat_healthy':
      case 'healthy':
      case 'healthy_eating':
        return tr('goal_healthy');
      case 'keto':
        return tr('goal_keto');
      case 'vegetarian':
        return tr('goal_vegetarian');
      default:
        return goal;
    }
  }

  /// Nhãn mức ngân sách từ mã lưu trữ backend
  static String budgetLabel(String? budget) {
    if (budget == null || budget.trim().isEmpty) return tr('not_set');
    final lower = budget.toLowerCase();
    if (lower == 'low' || lower.contains('budget') || lower.contains('tiết kiệm') || lower.contains('tiet kiem')) {
      return tr('budget_saving');
    }
    if (lower == 'high' || lower == 'unlimited' || lower.contains('premium') || lower.contains('cao cấp') || lower.contains('cao cap')) {
      return tr('budget_premium');
    }
    if (lower == 'medium' || lower.contains('moderate') || lower.contains('trung') || lower.contains('vừa')) {
      return tr('budget_moderate');
    }
    return budget;
  }

  /// Nhãn chế độ ăn từ danh sách sở thích
  static String dietaryLabel(List<String>? preferences) {
    if (preferences == null || preferences.isEmpty) return tr('not_set');
    final labels = preferences.map((p) {
      switch (p.toLowerCase()) {
        case 'clean_eating':
        case 'eat_clean':
          return tr('diet_eat_clean');
        case 'low_carb':
          return tr('diet_low_carb');
        case 'keto':
          return tr('diet_keto');
        case 'vegetarian':
          return tr('diet_vegetarian');
        case 'halal':
          return tr('diet_halal');
        default:
          return p;
      }
    }).toList();
    return labels.join(', ');
  }

  /// Nhãn dị ứng từ danh sách mã hoặc tên dị ứng
  static String allergyLabel(List<String>? allergies) {
    if (allergies == null || allergies.isEmpty) return tr('allergy_none');
    final labels = allergies.map(allergyItemLabel).toList();
    return labels.join(', ');
  }

  /// Danh sách từ viết tắt chuyên ngành F&B / địa danh cần giữ nguyên chữ IN HOA
  /// khi chuẩn hóa tên nhà hàng đang bị nhập toàn chữ hoa từ dữ liệu thô.
  static const Set<String> _kPreservedUpperAcronyms = {
    'BBQ',
    'ATTP',
    'HACCP',
    'KĐT',
    'VIP',
    'TP',
    'HCM',
    'HN',
    'KFC',
    'CGV',
    'VN',
    'CS',
    'II',
    'III',
    'IV',
  };

  /// Chuẩn hóa tên nhà hàng/quán ăn để hiển thị đồng nhất trên ứng dụng:
  /// - Gộp khoảng trắng thừa ở hai đầu (hoặc khoảng trắng lặp khi `normalizeAllCaps = true`) và trả về `''` nếu rỗng/`null`.
  /// - Mặc định (`normalizeAllCaps = false`): viết hoa ký tự đầu tiên nếu đang viết thường, giữ nguyên các ký tự sau
  ///   để tương thích ngược 100% với mọi màn hình và bộ kiểm thử hiện có.
  /// - Khi `normalizeAllCaps = true` (dùng trên màn hình Tìm kiếm có dữ liệu thô nhập toàn chữ hoa):
  ///   tự chuyển chuỗi IN HOA toàn bộ (`"BÚN ĐẬU KIỀU GIA"`) sang Title Case tiếng Việt (`"Bún Đậu Kiều Gia"`)
  ///   nhưng bảo toàn từ viết tắt trong [_kPreservedUpperAcronyms] và mã chứa chữ số (`"SH06-64"`, `"CS1"`).
  ///
  /// Tham số:
  ///   - [raw]: Tên quán thô từ Backend hoặc `null`.
  ///   - [normalizeAllCaps]: Bật chuẩn hóa chuỗi toàn chữ HOA sang Title Case có bảo toàn viết tắt.
  /// Trả về:
  ///   - Chuỗi tên quán đã chuẩn hóa để hiển thị, hoặc `''` nếu `raw` là `null`/toàn khoảng trắng.
  /// Lỗi/Throw:
  ///   - Không throw; xử lý an toàn mọi chuỗi Unicode, ký hiệu hoặc chuỗi chỉ gồm chữ số.
  static String restaurantName(String? raw, {bool normalizeAllCaps = false}) {
    if (raw == null) return '';
    final collapsed = normalizeAllCaps
        ? raw.trim().replaceAll(RegExp(r'\s+'), ' ')
        : raw.trim();
    if (collapsed.isEmpty) return '';

    if (normalizeAllCaps) {
      // Chỉ coi là ALL-CAPS khi chuỗi thực sự chứa chữ cái và không có bất kỳ chữ thường nào
      final hasLetter = RegExp(r'\p{L}', unicode: true).hasMatch(collapsed);
      final isAllCaps = hasLetter &&
          collapsed == collapsed.toUpperCase() &&
          collapsed != collapsed.toLowerCase();

      if (isAllCaps) {
        return collapsed.splitMapJoin(
          RegExp(r'[\s\-–—|/()&,.:]+'),
          onMatch: (m) => m[0] ?? '',
          onNonMatch: (word) {
            if (word.isEmpty) return '';
            // Bảo toàn từ viết tắt chuẩn (BBQ, ATTP, KĐT...) và mã số nhà/cơ sở (16, SH06-64, A1)
            if (_kPreservedUpperAcronyms.contains(word) ||
                RegExp(r'\d').hasMatch(word)) {
              return word;
            }
            final wordRunes = word.runes.toList();
            final head = String.fromCharCode(wordRunes.first).toUpperCase();
            final tail = wordRunes.length > 1
                ? String.fromCharCodes(wordRunes.sublist(1)).toLowerCase()
                : '';
            return '$head$tail';
          },
        );
      }
    }

    final runes = collapsed.runes.toList();
    final firstChar = String.fromCharCode(runes.first);
    final upperFirst = firstChar.toUpperCase();
    if (firstChar == upperFirst) return collapsed;
    final rest = runes.length > 1 ? String.fromCharCodes(runes.sublist(1)) : '';
    return '$upperFirst$rest';
  }

  /// Chuẩn hóa an toàn tỷ lệ 3 nhóm đa lượng `[carbs, protein, fat]` về tổng `100.0` cho biểu đồ Donut.
  ///
  /// Mục đích:
  ///   Ngăn chặn `NaN`, `Infinity`, số âm hoặc tổng `<= 0` lọt vào `PieChartSectionData` gây lỗi vẽ.
  /// Tham số:
  ///   - [carbsPct], [proteinPct], [fatPct]: Phần trăm hoặc khối lượng thô của Tinh bột, Đạm, Béo.
  /// Trả về:
  ///   - Danh sách 3 số `double` dương dùng cho 3 lát Donut, hoặc `null` nếu dữ liệu rỗng/không hợp lệ.
  static List<double>? normalizedMacroShares({
    required num? carbsPct,
    required num? proteinPct,
    required num? fatPct,
  }) {
    if (carbsPct == null || proteinPct == null || fatPct == null) return null;
    final c = carbsPct.toDouble();
    final p = proteinPct.toDouble();
    final f = fatPct.toDouble();
    if (!c.isFinite || !p.isFinite || !f.isFinite) return null;
    if (c < 0 || p < 0 || f < 0) return null;
    final sum = c + p + f;
    if (sum <= 0) return null;
    return [
      (c / sum * 100.0).clamp(0.0, 100.0),
      (p / sum * 100.0).clamp(0.0, 100.0),
      (f / sum * 100.0).clamp(0.0, 100.0),
    ];
  }

  /// Format khoảng cách mét / km chính xác
  static String distanceDisplay(double? distanceKm, {double? distanceMeters}) {
    if (distanceMeters != null && distanceMeters > 0) {
      if (distanceMeters < 1000) return '${distanceMeters.round()}m';
      return '${(distanceMeters / 1000).toStringAsFixed(1)} km';
    }
    if (distanceKm != null && distanceKm > 0) {
      if (distanceKm < 1) return '${(distanceKm * 1000).round()}m';
      return '${distanceKm.toStringAsFixed(1)} km';
    }
    return tr('nearby');
  }
}
