import '../l10n/app_language.dart';

/// Tiện ích chuẩn hóa hiển thị dữ liệu thật trên toàn bộ ứng dụng PTC1.
/// Loại bỏ hoàn toàn việc bịa đặt số liệu hoặc gán giá trị mặc định ảo.
class DisplayFormat {
  /// Format điểm đánh giá: null hoặc <= 0 trả về null để UI không hiển thị số ảo.
  static String? rating(double? r) {
    if (r == null || r <= 0) return null;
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
        return tr('goal_gain_muscle');
      case 'maintain':
      case 'maintenance':
        return tr('goal_maintain');
      case 'eat_healthy':
      case 'healthy':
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
    if (lower.contains('budget') || lower.contains('tiết kiệm') || lower.contains('tiet kiem')) {
      return tr('budget_saving');
    }
    if (lower.contains('premium') || lower.contains('cao cấp') || lower.contains('cao cap')) {
      return tr('budget_premium');
    }
    if (lower.contains('moderate') || lower.contains('trung') || lower.contains('vừa')) {
      return tr('budget_moderate');
    }
    return budget;
  }

  /// Nhãn chế độ ăn từ danh sách sở thích
  static String dietaryLabel(List<String>? preferences) {
    if (preferences == null || preferences.isEmpty) return tr('not_set');
    final labels = preferences.map((p) {
      switch (p.toLowerCase()) {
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

  /// Nhãn dị ứng từ danh sách mã dị ứng
  static String allergyLabel(List<String>? allergies) {
    if (allergies == null || allergies.isEmpty) return tr('allergy_none');
    final labels = allergies.map((a) {
      switch (a.toLowerCase()) {
        case 'seafood':
          return tr('allergy_seafood');
        case 'peanuts':
        case 'peanut':
          return tr('allergy_peanuts');
        case 'eggs':
        case 'egg':
          return tr('allergy_eggs');
        case 'milk':
          return tr('allergy_milk');
        case 'gluten':
          return tr('allergy_gluten');
        case 'soybeans':
        case 'soy':
          return tr('allergy_soybeans');
        case 'shellfish':
          return tr('allergy_shellfish');
        default:
          return a;
      }
    }).toList();
    return labels.join(', ');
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
