import 'dart:math' as math;

/// Kết quả chuẩn hóa tọa độ truy vấn ẩm thực (tách biệt GPS thiết bị và tâm truy vấn).
class QueryAnchorResult {
  final double lat;
  final double lon;
  final bool isOutOfCoverage;
  final String displayAreaName;

  const QueryAnchorResult({
    required this.lat,
    required this.lon,
    required this.isOutOfCoverage,
    required this.displayAreaName,
  });
}

/// Tiện ích bảo vệ tọa độ truy vấn khu vực Gia Lâm - Hà Nội.
///
/// - `deviceLat` / `deviceLon`: GPS thật của thiết bị, dùng cho vẽ chấm xanh và
///   tính tuyến đường thực tế khi người dùng bấm Chỉ đường.
/// - `queryAnchor`: tâm truy vấn cho các API gợi ý & lọc bán kính quán ăn
///   (tự động neo về tâm Gia Lâm khi GPS thiết bị null, không hợp lệ hoặc nằm
///   ngoài vùng phủ sóng 18 km để tránh màn hình trống).
class LocationGuard {
  LocationGuard._();

  static const double giaLamCenterLat = 21.00625592917445;
  static const double giaLamCenterLon = 105.93236514421855;
  static const double coverageRadiusKm = 18.0;
  static const String defaultAreaNameVi = 'Gia Lâm - Hà Nội';
  static const String defaultAreaNameEn = 'Gia Lam - Hanoi';

  /// Kiểm tra cặp tọa độ hợp lệ (không null, hữu hạn, trong miền [-90..90] / [-180..180] và khác (0,0)).
  static bool isValidCoordinate(double? lat, double? lon) {
    if (lat == null || lon == null) return false;
    if (!lat.isFinite || !lon.isFinite) return false;
    if (lat < -90.0 || lat > 90.0) return false;
    if (lon < -180.0 || lon > 180.0) return false;
    if (lat == 0.0 && lon == 0.0) return false;
    return true;
  }

  /// Tính khoảng cách Haversine (km) giữa hai tọa độ địa lý.
  static double distanceKm(double lat1, double lon1, double lat2, double lon2) {
    const earthRadiusKm = 6371.0;
    final dLat = (lat2 - lat1) * math.pi / 180.0;
    final dLon = (lon2 - lon1) * math.pi / 180.0;
    final a = math.sin(dLat / 2) * math.sin(dLat / 2) +
        math.cos(lat1 * math.pi / 180.0) *
            math.cos(lat2 * math.pi / 180.0) *
            math.sin(dLon / 2) *
            math.sin(dLon / 2);
    final c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a));
    return earthRadiusKm * c;
  }

  /// Quy đổi GPS thiết bị thành tâm truy vấn ẩm thực an toàn cho toàn bộ 204 quán tại Gia Lâm.
  static QueryAnchorResult resolveQueryAnchor({
    double? deviceLat,
    double? deviceLon,
    String? resolvedAreaName,
    bool isVietnamese = true,
  }) {
    final fallbackArea = isVietnamese ? defaultAreaNameVi : defaultAreaNameEn;
    if (!isValidCoordinate(deviceLat, deviceLon)) {
      return QueryAnchorResult(
        lat: giaLamCenterLat,
        lon: giaLamCenterLon,
        isOutOfCoverage: true,
        displayAreaName: fallbackArea,
      );
    }

    final dist = distanceKm(
      deviceLat!,
      deviceLon!,
      giaLamCenterLat,
      giaLamCenterLon,
    );

    if (dist > coverageRadiusKm) {
      return QueryAnchorResult(
        lat: giaLamCenterLat,
        lon: giaLamCenterLon,
        isOutOfCoverage: true,
        displayAreaName: fallbackArea,
      );
    }

    final trimmed = resolvedAreaName?.trim() ?? '';
    final lower = trimmed.toLowerCase();
    final bool isXomPho = lower == 'xom pho' ||
        lower == 'xóm phố' ||
        lower.contains('xom pho') ||
        lower.contains('xóm phố');
    final display = (trimmed.isNotEmpty && !isXomPho) ? trimmed : fallbackArea;
    return QueryAnchorResult(
      lat: deviceLat,
      lon: deviceLon,
      isOutOfCoverage: false,
      displayAreaName: display,
    );
  }
}
