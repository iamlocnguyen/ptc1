/// Tiện ích chuẩn hóa hiển thị dữ liệu thật trên toàn bộ ứng dụng PTC1.
/// Loại bỏ hoàn toàn việc bịa đặt số liệu hoặc gán giá trị mặc định ảo.
class DisplayFormat {
  /// Format điểm đánh giá: null hoặc <= 0 trả về null để UI không hiển thị số ảo.
  static String? rating(double? r) {
    if (r == null || r <= 0) return null;
    return r.toStringAsFixed(1);
  }

  /// Trả về điểm đánh giá hoặc nhãn 'Mới' nếu chưa có điểm
  static String ratingOrNew(double? r) {
    final formatted = rating(r);
    return formatted ?? 'Mới';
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
      return 'Sáng nay ăn gì nhỉ? ✨';
    } else if (hour >= 11 && hour < 14) {
      return 'Trưa nay ăn gì nhỉ? ✨';
    } else if (hour >= 14 && hour < 18) {
      return 'Chiều nay ăn gì nhỉ? ✨';
    } else {
      return 'Tối nay ăn gì nhỉ? ✨';
    }
  }

  /// Format số điện thoại an toàn: loại bỏ khoảng trắng thừa, null nếu rỗng
  static String? phone(String? p) {
    if (p == null || p.trim().isEmpty) return null;
    return p.trim();
  }

  /// Nhãn hiển thị số điện thoại (fallback trung thực khi chưa có)
  static String phoneDisplay(String? p) {
    return phone(p) ?? 'Chưa cập nhật SĐT';
  }

  /// Nhãn mục tiêu dinh dưỡng từ mã lưu trữ backend
  static String goalLabel(String? goal) {
    if (goal == null || goal.trim().isEmpty) return 'Chưa thiết lập';
    switch (goal.toLowerCase()) {
      case 'lose_weight':
      case 'weight_loss':
        return 'Giảm cân';
      case 'gain_muscle':
      case 'muscle_gain':
        return 'Tăng cơ';
      case 'maintain':
      case 'maintenance':
        return 'Duy trì vóc dáng';
      case 'eat_healthy':
      case 'healthy':
        return 'Ăn lành mạnh';
      case 'keto':
        return 'Ăn Keto';
      case 'vegetarian':
        return 'Ăn chay lành mạnh';
      default:
        return goal;
    }
  }

  /// Nhãn mức ngân sách từ mã lưu trữ backend
  static String budgetLabel(String? budget) {
    if (budget == null || budget.trim().isEmpty) return 'Chưa thiết lập';
    final lower = budget.toLowerCase();
    if (lower.contains('budget') || lower.contains('tiết kiệm') || lower.contains('tiet kiem')) {
      return 'Tiết kiệm (< 40k)';
    }
    if (lower.contains('premium') || lower.contains('cao cấp') || lower.contains('cao cap')) {
      return 'Cao cấp (> 100k)';
    }
    if (lower.contains('moderate') || lower.contains('trung') || lower.contains('vừa')) {
      return 'Tầm trung (40k - 100k)';
    }
    return budget;
  }

  /// Nhãn chế độ ăn từ danh sách sở thích
  static String dietaryLabel(List<String>? preferences) {
    if (preferences == null || preferences.isEmpty) return 'Chưa thiết lập';
    final labels = preferences.map((p) {
      switch (p.toLowerCase()) {
        case 'eat_clean':
          return 'Ăn sạch (Eat Clean)';
        case 'low_carb':
          return 'Low Carb';
        case 'keto':
          return 'Keto';
        case 'vegetarian':
          return 'Ăn chay';
        case 'halal':
          return 'Halal';
        default:
          return p;
      }
    }).toList();
    return labels.join(', ');
  }

  /// Nhãn dị ứng từ danh sách mã dị ứng
  static String allergyLabel(List<String>? allergies) {
    if (allergies == null || allergies.isEmpty) return 'Không có dị ứng';
    final labels = allergies.map((a) {
      switch (a.toLowerCase()) {
        case 'seafood':
          return 'Hải sản';
        case 'peanuts':
        case 'peanut':
          return 'Đậu phộng';
        case 'eggs':
        case 'egg':
          return 'Trứng';
        case 'milk':
          return 'Sữa & Lactose';
        case 'gluten':
          return 'Gluten';
        case 'soybeans':
        case 'soy':
          return 'Đậu nành';
        case 'shellfish':
          return 'Giáp xác';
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
    return 'Gần bạn';
  }
}
