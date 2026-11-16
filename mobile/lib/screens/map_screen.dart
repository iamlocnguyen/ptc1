import 'dart:math' as math;
import 'package:google_fonts/google_fonts.dart';
import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart' hide Path;
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/helpers.dart';
import '../utils/display_format.dart';
import '../widgets/restaurant_menu_widget.dart';

class MapScreen extends StatefulWidget {
  final ApiService api;
  final double? initialLat;
  final double? initialLon;
  final Restaurant? initialRestaurant;
  final int routeRequestId;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;

  const MapScreen({
    super.key,
    required this.api,
    this.initialLat,
    this.initialLon,
    this.initialRestaurant,
    this.routeRequestId = 0,
    this.currentUser,
    required this.onRequireLogin,
  });

  @override
  State<MapScreen> createState() => _MapScreenState();
}

class CuisineStyle {
  final IconData icon;
  final Color color;
  final String label;

  const CuisineStyle(this.icon, this.color, this.label);
}

CuisineStyle getCuisineStyle(String name, String? description) {
  final lower = ('$name ${description ?? ""}').toLowerCase();
  if (lower.contains('chay') || lower.contains('thực dưỡng')) {
    return const CuisineStyle(Icons.eco, Color(0xFF1E8E3E), 'Ẩm thực Chay & Thực dưỡng');
  }
  if (lower.contains('ốc') || lower.contains('sò') || lower.contains('ngao') || lower.contains('nhậu') || lower.contains('hàu') || lower.contains('hến')) {
    return const CuisineStyle(Icons.sports_bar, Color(0xFF0097A7), 'Ốc & Quán lai rai');
  }
  if (lower.contains('chè') || lower.contains('kem') || lower.contains('caramen') || lower.contains('tàu hũ') || lower.contains('flan')) {
    return const CuisineStyle(Icons.icecream, Color(0xFFD81B60), 'Chè & Tráng miệng');
  }
  if (lower.contains('bánh cuốn') || lower.contains('bánh xèo') || lower.contains('gỏi cuốn') || lower.contains('bún chả') || lower.contains('bún đậu') || lower.contains('bánh bèo') || lower.contains('bột lọc')) {
    return const CuisineStyle(Icons.lunch_dining, Color(0xFFF57C00), 'Bánh truyền thống & Món cuốn');
  }
  if (lower.contains('phở') || lower.contains('bún') || lower.contains('miến') || lower.contains('mỳ') || lower.contains('mì') || lower.contains('hủ tiếu') || lower.contains('bánh canh')) {
    return const CuisineStyle(Icons.ramen_dining, Color(0xFFE65100), 'Phở, Bún & Món nước');
  }
  if (lower.contains('cơm') || lower.contains('xôi') || lower.contains('niêu') || lower.contains('sườn nướng')) {
    return const CuisineStyle(Icons.rice_bowl, Color(0xFFEF6C00), 'Cơm & Xôi');
  }
  if (lower.contains('lẩu') || lower.contains('nướng') || lower.contains('bbq') || lower.contains('bò tảng')) {
    return const CuisineStyle(Icons.outdoor_grill, Color(0xFFD32F2F), 'Lẩu & Nướng');
  }
  if (lower.contains('cà phê') || lower.contains('cafe') || lower.contains('coffee') || lower.contains('trà sữa') || lower.contains('trà đào') || lower.contains('trà') || lower.contains('tea')) {
    return const CuisineStyle(Icons.local_cafe, Color(0xFF795548), 'Cà phê & Thức uống giải khát');
  }
  if (lower.contains('bánh mì') || lower.contains('bánh mỳ') || lower.contains('bakery') || lower.contains('pate')) {
    return const CuisineStyle(Icons.bakery_dining, Color(0xFFE65100), 'Bánh mì');
  }
  if (lower.contains('ăn vặt') || lower.contains('nem') || lower.contains('khoai') || lower.contains('bánh tráng')) {
    return const CuisineStyle(Icons.fastfood, Color(0xFFFA7B17), 'Đồ ăn vặt');
  }
  return const CuisineStyle(Icons.restaurant, Color(0xFFEA580C), 'Ẩm thực');
}

/// Custom painter vẽ Marker hình hạt nước (Teardrop Pin) chuẩn Google Maps với đổ bóng chân thực
class GoogleMapsPinPainter extends CustomPainter {
  final Color pinColor;
  final Color borderColor;
  final double borderWidth;
  final bool hasShadow;

  const GoogleMapsPinPainter({
    required this.pinColor,
    this.borderColor = Colors.white,
    this.borderWidth = 1.4,
    this.hasShadow = true,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final r = w / 2;

    if (hasShadow) {
      // Đổ bóng hạt nước trên mặt đường theo chuẩn Google Maps
      final shadowPaint = Paint()
        ..color = const Color(0x3D000000)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2.0);
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(r, h + 1.0),
          width: w * 0.55,
          height: 3.5,
        ),
        shadowPaint,
      );
    }

    // Đường cong hạt nước ghim bản đồ Google
    final path = Path();
    path.moveTo(r, h);
    path.cubicTo(
      r * 0.22, h * 0.62,
      0, r * 1.32,
      0, r,
    );
    path.arcToPoint(
      Offset(w, r),
      radius: Radius.circular(r),
      clockwise: true,
    );
    path.cubicTo(
      w, r * 1.32,
      w - r * 0.22, h * 0.62,
      r, h,
    );
    path.close();

    // Đổ màu pin
    final fillPaint = Paint()
      ..color = pinColor
      ..style = PaintingStyle.fill;
    canvas.drawPath(path, fillPaint);

    // Viền trắng
    if (borderWidth > 0) {
      final borderPaint = Paint()
        ..color = borderColor
        ..style = PaintingStyle.stroke
        ..strokeWidth = borderWidth;
      canvas.drawPath(path, borderPaint);
    }
  }

  @override
  bool shouldRepaint(covariant GoogleMapsPinPainter oldDelegate) =>
      oldDelegate.pinColor != pinColor ||
      oldDelegate.borderColor != borderColor ||
      oldDelegate.borderWidth != borderWidth ||
      oldDelegate.hasShadow != hasShadow;
}

/// Widget pin Google Maps tích hợp biểu tượng loại hình ăn uống và badge tài trợ / chọn quán
class GoogleMapsPinWidget extends StatelessWidget {
  final Color pinColor;
  final IconData icon;
  final bool isSelected;
  final bool isSponsor;
  final double width;
  final double height;

  const GoogleMapsPinWidget({
    super.key,
    required this.pinColor,
    required this.icon,
    this.isSelected = false,
    this.isSponsor = false,
    this.width = 28,
    this.height = 35,
  });

  @override
  Widget build(BuildContext context) {
    final headDiameter = width;
    final effectivePinColor = isSelected
        ? const Color(0xFFEA4335) // Google Maps Red ghim chọn
        : (isSponsor ? const Color(0xFFF59E0B) : pinColor);

    return SizedBox(
      width: width,
      height: height,
      child: Stack(
        clipBehavior: Clip.none,
        alignment: Alignment.topCenter,
        children: [
          CustomPaint(
            size: Size(width, height),
            painter: GoogleMapsPinPainter(
              pinColor: effectivePinColor,
              borderColor: Colors.white,
              borderWidth: isSelected ? 2.0 : 1.4,
              hasShadow: true,
            ),
          ),
          // Biểu tượng bên trong đầu ghim
          Positioned(
            top: (headDiameter - (isSelected ? 20.0 : 16.0)) / 2,
            child: isSelected
                ? Container(
                    width: 20,
                    height: 20,
                    decoration: const BoxDecoration(
                      color: Colors.white,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: Color(0x25000000),
                          blurRadius: 1.5,
                          offset: Offset(0, 0.5),
                        ),
                      ],
                    ),
                    child: Center(
                      child: Icon(
                        icon,
                        size: 13,
                        color: const Color(0xFFEA4335),
                      ),
                    ),
                  )
                : Icon(
                    icon,
                    size: 15,
                    color: Colors.white,
                  ),
          ),
          // Ngôi sao tài trợ phong cách Google Ads pin
          if (isSponsor && !isSelected)
            Positioned(
              top: -1,
              right: -1,
              child: Container(
                padding: const EdgeInsets.all(1.5),
                decoration: BoxDecoration(
                  color: const Color(0xFFF59E0B),
                  shape: BoxShape.circle,
                  border: Border.all(color: Colors.white, width: 1.2),
                  boxShadow: const [
                    BoxShadow(color: Colors.black26, blurRadius: 2),
                  ],
                ),
                child: const Icon(
                  Icons.star,
                  size: 8,
                  color: Colors.white,
                ),
              ),
            ),
        ],
      ),
    );
  }
}


class FilterCatItem {
  final String name;
  final IconData icon;
  const FilterCatItem(this.name, this.icon);
}

class _MapScreenState extends State<MapScreen> {
  late final DraggableScrollableController _draggableSheetController = DraggableScrollableController();
  double _sheetSize = 0.25;
  double _calculateDistanceKm(double lat1, double lon1, double lat2, double lon2) {
    const p = 0.017453292519943295;
    final a = 0.5 - math.cos((lat2 - lat1) * p)/2 +
        math.cos(lat1 * p) * math.cos(lat2 * p) *
        (1 - math.cos((lon2 - lon1) * p))/2;
    return (12742.0 * math.asin(math.sqrt(a))).toDouble();
  }
  late final MapController _mapController;
  final _searchCtrl = TextEditingController();

  // Quản lý TileProvider dùng chung, bật silenceExceptions = true để triệt tiêu ClientException ra console khi huỷ/lỗi tile mạng
  late final TileProvider _tileProvider = NetworkTileProvider(
    silenceExceptions: true,
  );

  // Bounding box giới hạn phạm vi bản đồ trong địa phận Huyện Gia Lâm, Hà Nội
  static final giaLamBounds = LatLngBounds(
    const LatLng(20.9250, 105.8600),
    const LatLng(21.1300, 106.0400),
  );

  // Danh sách toạ độ đường gấp khúc ranh giới đa giác Huyện Gia Lâm ("Cắt miếng bánh")
  static const List<LatLng> giaLamBoundaryPolygon = [
    LatLng(21.1250, 105.9340), // Chóp cực bắc: Ninh Hiệp (giáp TX Từ Sơn, Bắc Ninh)
    LatLng(21.1180, 105.9450), // Đông Ninh Hiệp
    LatLng(21.1080, 105.9520), // Đình Xuyên giáp Tiên Du
    LatLng(21.0960, 105.9600), // Bờ bắc sông Đuống - Phù Đổng
    LatLng(21.0820, 105.9720), // Đền Gióng - Phù Đổng
    LatLng(21.0720, 105.9860), // Ven sông Đuống - Trung Mầu
    LatLng(21.0600, 106.0020), // Mỏm đông bắc bờ bắc sông Đuống (Trung Mầu giáp Thuận Thành)
    LatLng(21.0480, 106.0120), // Qua sông Đuống sang bờ nam Kim Sơn
    LatLng(21.0360, 106.0240), // Đê Lệ Chi
    LatLng(21.0260, 106.0350), // Chóp cực đông Gia Lâm: Lệ Chi
    LatLng(21.0180, 106.0280), // Nam Lệ Chi - Dương Quang
    LatLng(21.0080, 106.0160), // Dương Quang giáp Như Quỳnh, Hưng Yên
    LatLng(20.9990, 106.0020), // Dương Xá (QL5 giáp Như Quỳnh)
    LatLng(20.9920, 105.9880), // Dương Xá giáp Kiêu Kỵ
    LatLng(20.9820, 105.9780), // Kiêu Kỵ giáp Hưng Yên
    LatLng(20.9700, 105.9640), // Cực nam Kiêu Kỵ giáp Văn Giang
    LatLng(20.9620, 105.9480), // Đa Tốn (giáp Ecopark, Văn Giang)
    LatLng(20.9480, 105.9380), // Đa Tốn - Văn Đức
    LatLng(20.9380, 105.9300), // Đông Văn Đức giáp Văn Giang
    LatLng(20.9270, 105.9220), // Chóp cực nam Gia Lâm: Bãi bồi ven sông Hồng xã Văn Đức
    LatLng(20.9340, 105.9140), // Bờ sông Hồng xã Kim Lan
    LatLng(20.9480, 105.9080), // Kim Lan (nhìn sang Thanh Trì)
    LatLng(20.9620, 105.9050), // Bờ sông Hồng làng gốm Bát Tràng
    LatLng(20.9780, 105.9020), // Đê Bát Tràng - cống Xuân Quan
    LatLng(20.9900, 105.9040), // Bờ đê Đông Dư (giáp Cự Khối, Long Biên)
    LatLng(21.0020, 105.9120), // Chân cầu Thanh Trì (Đông Dư - Thạch Bàn)
    LatLng(21.0140, 105.9160), // Trâu Quỳ giáp Thạch Bàn
    LatLng(21.0260, 105.9140), // Cổ Bi giáp Phúc Lợi, Long Biên
    LatLng(21.0360, 105.9100), // Cổ Bi giáp bờ nam sông Đuống (Giang Biên, Long Biên)
    LatLng(21.0480, 105.9040), // Đặng Xá ven sông Đuống
    LatLng(21.0580, 105.8960), // Chân cầu Đuống (giáp Thượng Thanh, Long Biên)
    LatLng(21.0700, 105.8870), // TT. Yên Viên (ga Yên Viên giáp Long Biên)
    LatLng(21.0820, 105.8800), // Yên Viên - Yên Thường (giáp Đông Anh)
    LatLng(21.0950, 105.8820), // Xã Yên Thường (giáp Dục Tú, Đông Anh)
    LatLng(21.1080, 105.8920), // Bắc Yên Thường (giáp Đông Anh)
    LatLng(21.1180, 105.9120), // Ranh giới Đông Anh - Gia Lâm - Bắc Ninh
  ];

  static bool isPointInGiaLam(LatLng point) {
    int count = 0;
    final n = giaLamBoundaryPolygon.length;
    for (int i = 0; i < n; i++) {
      final p1 = giaLamBoundaryPolygon[i];
      final p2 = giaLamBoundaryPolygon[(i + 1) % n];
      if ((p1.latitude <= point.latitude && point.latitude < p2.latitude) ||
          (p2.latitude <= point.latitude && point.latitude < p1.latitude)) {
        if (point.longitude <
            (p2.longitude - p1.longitude) *
                    (point.latitude - p1.latitude) /
                    (p2.latitude - p1.latitude) +
                p1.longitude) {
          count++;
        }
      }
    }
    return (count % 2) == 1;
  }

  LatLng _currentCenter = const LatLng(21.0046, 105.9387); // Mặc định HVNN Gia Lâm
  LatLng? _pinnedLocation;
  double _radiusKm = 5.0;

  LatLng? _userLocation;
  String? _userLocationName;
  bool _detectingLocation = false;

  List<Restaurant> _nearbyRestaurants = [];
  List<Restaurant> _allRestaurants = [];
  Restaurant? _selectedRestaurant;
  String _selectedCategory = 'Tất cả';
  bool _onlyOpenNow = false;
  bool _isNearMeActive = false;
  final Set<int> _savedRestaurantIds = {};

    static const List<FilterCatItem> _filterCategories = [
    FilterCatItem('Phở/Bún', Icons.ramen_dining),
    FilterCatItem('Cơm & Xôi', Icons.rice_bowl),
    FilterCatItem('Bánh mì', Icons.bakery_dining),
    FilterCatItem('Lẩu & Nướng', Icons.outdoor_grill),
    FilterCatItem('Ốc & Hải sản', Icons.sports_bar),
    FilterCatItem('Đồ ăn vặt', Icons.fastfood),
    FilterCatItem('Cà phê & Trà', Icons.local_cafe),
    FilterCatItem('Chè & Tráng miệng', Icons.icecream),
    FilterCatItem('Ẩm thực Chay', Icons.eco),
  ];

  static const List<Map<String, dynamic>> _foodCategories = [
    {'name': 'Tất cả', 'icon': Icons.restaurant_menu},
    {'name': 'Phở, Bún & Món nước', 'icon': Icons.ramen_dining},
    {'name': 'Cơm & Xôi', 'icon': Icons.rice_bowl},
    {'name': 'Bánh mì', 'icon': Icons.bakery_dining},
    {'name': 'Bánh truyền thống & Món cuốn', 'icon': Icons.lunch_dining},
    {'name': 'Lẩu & Nướng', 'icon': Icons.outdoor_grill},
    {'name': 'Ốc & Quán lai rai', 'icon': Icons.sports_bar},
    {'name': 'Đồ ăn vặt', 'icon': Icons.fastfood},
    {'name': 'Chè & Tráng miệng', 'icon': Icons.icecream},
    {'name': 'Cà phê & Thức uống giải khát', 'icon': Icons.local_cafe},
    {'name': 'Ẩm thực Chay & Thực dưỡng', 'icon': Icons.eco},
  ];

  String _getCategoryLabel(String cat) => DisplayFormat.categoryLabel(cat);

  bool _restaurantMatchesCategory(Restaurant r, String cat) {
    if (_onlyOpenNow && !isOpenNow(r.openTime, r.closeTime)) {
      return false;
    }
    if (cat == 'Tất cả') return true;
    final style = getCuisineStyle(r.name, r.description);
    if (style.label == cat) return true;

    final text = '${r.name} ${r.description ?? ""} ${r.recommendation?.featuredDish.name ?? ""}'.toLowerCase();
    if (cat == 'Phở, Bún & Món nước' || cat == 'Phở & Bún') return text.contains('phở') || text.contains('bún') || text.contains('miến') || text.contains('mỳ') || text.contains('mì') || text.contains('hủ tiếu') || text.contains('bánh canh');
    if (cat == 'Cơm & Xôi') return text.contains('cơm') || text.contains('xôi') || text.contains('niêu');
    if (cat == 'Bánh mì') return text.contains('bánh mì') || text.contains('bánh mỳ') || text.contains('pate');
    if (cat == 'Bánh truyền thống & Món cuốn') return text.contains('bánh cuốn') || text.contains('bánh xèo') || text.contains('gỏi cuốn') || text.contains('bún chả') || text.contains('bún đậu') || text.contains('bánh bèo');
    if (cat == 'Lẩu & Nướng') return text.contains('lẩu') || text.contains('nướng') || text.contains('bbq');
    if (cat == 'Ốc & Quán lai rai') return text.contains('ốc') || text.contains('sò') || text.contains('ngao') || text.contains('nhậu') || text.contains('bia') || text.contains('hàu');
    if (cat == 'Đồ ăn vặt') return text.contains('ăn vặt') || text.contains('vặt') || text.contains('nem') || text.contains('khoai') || text.contains('bánh tráng');
    if (cat == 'Chè & Tráng miệng') return text.contains('chè') || text.contains('kem') || text.contains('caramen') || text.contains('tàu hũ') || text.contains('flan');
    if (cat == 'Cà phê & Thức uống giải khát' || cat == 'Cà phê & Trà sữa') return text.contains('cà phê') || text.contains('trà sữa') || text.contains('trà') || text.contains('cafe') || text.contains('coffee');
    if (cat == 'Ẩm thực Chay & Thực dưỡng') return text.contains('chay') || text.contains('thực dưỡng') || text.contains('nấm');
    return false;
  }
  double _currentZoom = 14.0;

  LatLngBounds? get _visibleBounds {
    try {
      return _mapController.camera.visibleBounds;
    } catch (_) {
      return null;
    }
  }

  bool _isRestaurantInVisibleBounds(Restaurant r, LatLngBounds? bounds) {
    if (bounds == null) return true;
    final lat = r.latitude;
    final lon = r.longitude;
    // Buffer mở rộng 0.005 độ (~550m) ra ngoài viền màn hình để cuộn mượt
    return lat >= (bounds.south - 0.005) &&
           lat <= (bounds.north + 0.005) &&
           lon >= (bounds.west - 0.005) &&
           lon <= (bounds.east + 0.005);
  }

  Offset? _getScreenOffset(LatLng point) {
    try {
      return _mapController.camera.latLngToScreenOffset(point);
    } catch (_) {
      return null;
    }
  }

  bool _hasIconCollision(Offset pos, List<Offset> placed, double minDistance) {
    final minSq = minDistance * minDistance;
    for (final p in placed) {
      final dx = pos.dx - p.dx;
      final dy = pos.dy - p.dy;
      if (dx * dx + dy * dy < minSq) {
        return true;
      }
    }
    return false;
  }

  bool _hasLabelCollision(Offset pos, List<Offset> placedLabels) {
    for (final p in placedLabels) {
      final dx = (pos.dx - p.dx).abs();
      final dy = (pos.dy - p.dy).abs();
      if (dx < 75.0 && dy < 28.0) {
        return true;
      }
    }
    return false;
  }

  List<Marker> _buildVisibleRestaurantMarkers() {
    final bounds = _visibleBounds;
    final isRouting = _isLoadingRoute || _routePoints.isNotEmpty;

    if (isRouting) {
      if (_selectedRestaurant != null) {
        return [_buildRestaurantMarker(_selectedRestaurant!, isSelected: true, showLabel: true)];
      }
      return [];
    }

    final sourceList = _allRestaurants.isNotEmpty ? _allRestaurants : _nearbyRestaurants;
    final availableList = widget.currentUser == null
        ? sourceList.where((r) => r.isSponsor).toList()
        : sourceList;
    var rawList = availableList
        .where((r) => _restaurantMatchesCategory(r, _selectedCategory))
        .toList();

    if (_onlyOpenNow) {
      rawList = rawList.where((r) => isOpenNow(r.openTime, r.closeTime)).toList();
    }

    if (_isNearMeActive && _userLocation != null) {
      rawList = rawList.where((r) {
        final d = _calculateDistanceKm(
          _userLocation!.latitude,
          _userLocation!.longitude,
          r.latitude,
          r.longitude,
        );
        return d <= _radiusKm;
      }).toList();
    }

    final inViewSponsors = <Restaurant>[];
    final inViewRegulars = <Restaurant>[];
    Restaurant? inViewSelected;

    for (final r in rawList) {
      final isSelected = _selectedRestaurant?.id == r.id;
      if (isSelected) {
        inViewSelected = r;
        continue;
      }
      if (!_isRestaurantInVisibleBounds(r, bounds)) {
        continue;
      }
      if (r.isSponsor) {
        inViewSponsors.add(r);
      } else {
        inViewRegulars.add(r);
      }
    }

    final markers = <Marker>[];
    final placedIconOffsets = <Offset>[];
    final placedLabelOffsets = <Offset>[];

    // 1. Quán đang chọn (Ưu tiên tuyệt đối): Luôn vẽ cả Icon và Tên
    final selectedTarget = inViewSelected ?? _selectedRestaurant;
    if (selectedTarget != null) {
      markers.add(_buildRestaurantMarker(selectedTarget, isSelected: true, showLabel: true));
      final pos = _getScreenOffset(LatLng(selectedTarget.latitude, selectedTarget.longitude));
      if (pos != null) {
        placedIconOffsets.add(pos);
        placedLabelOffsets.add(pos);
      }
    }

    // Khoảng cách tối thiểu giữa 2 icon trên màn hình (chống đè chùm icon):
    final minIconDistance = _currentZoom >= 17.5 ? 28.0 : 38.0;

    // 2. Quán Sponsor (xuất hiện làm mốc mỏ neo, tự động chống đè icon):
    for (final r in inViewSponsors) {
      final pos = _getScreenOffset(LatLng(r.latitude, r.longitude));
      if (pos != null && _hasIconCollision(pos, placedIconOffsets, minIconDistance)) {
        continue; // Bị đè chùm với icon đã có -> bỏ qua
      }

      // Quyết định hiện tên: Zoom >= 14.2 VÀ không đè chữ với nhãn khác
      bool showLabel = false;
      if (_currentZoom >= 14.2) {
        if (pos == null || !_hasLabelCollision(pos, placedLabelOffsets)) {
          showLabel = true;
        }
      }

      markers.add(_buildRestaurantMarker(r, isSelected: false, showLabel: showLabel));
      if (pos != null) {
        placedIconOffsets.add(pos);
        if (showLabel) placedLabelOffsets.add(pos);
      }
    }

    // 3. Quán Thường (xuất hiện từ zoom >= 15.0):
    if (_currentZoom >= 15.0) {
      final centerLat = _currentCenter.latitude;
      final centerLon = _currentCenter.longitude;
      inViewRegulars.sort((a, b) {
        final da = (a.latitude - centerLat) * (a.latitude - centerLat) + (a.longitude - centerLon) * (a.longitude - centerLon);
        final db = (b.latitude - centerLat) * (b.latitude - centerLat) + (b.longitude - centerLon) * (b.longitude - centerLon);
        return da.compareTo(db);
      });

      for (final r in inViewRegulars) {
        final pos = _getScreenOffset(LatLng(r.latitude, r.longitude));
        // Chống đè icon: Không cho phép 2 icon nằm gần nhau dưới minIconDistance
        if (pos != null && _hasIconCollision(pos, placedIconOffsets, minIconDistance)) {
          continue;
        }

        // Quyết định hiện tên: Zoom >= 15.6 VÀ không đè chữ với nhãn khác
        bool showLabel = false;
        if (_currentZoom >= 15.6) {
          if (pos == null || !_hasLabelCollision(pos, placedLabelOffsets)) {
            showLabel = true;
          }
        }

        markers.add(_buildRestaurantMarker(r, isSelected: false, showLabel: showLabel));
        if (pos != null) {
          placedIconOffsets.add(pos);
          if (showLabel) placedLabelOffsets.add(pos);
        }
      }
    }

    return markers;
  }

  Marker _buildRestaurantMarker(Restaurant r, {required bool isSelected, required bool showLabel}) {
    final style = getCuisineStyle(r.name, r.description);
    final pinW = isSelected ? 34.0 : (r.isSponsor ? 28.0 : 26.0);
    final pinH = isSelected ? 42.0 : (r.isSponsor ? 35.0 : 33.0);
    final totalW = isSelected ? 120.0 : (showLabel ? 96.0 : pinW);
    // Khi hiện tên + đánh giá, phần nhãn chiếm ~30px chiều cao, khoảng cách 3px
    final totalH = showLabel ? (pinH + 31.0) : pinH;
    // Căn chuẩn đỉnh nhọn của ghim chạm chính xác tuyệt đối vào tọa độ địa lý
    final alignY = 1.0 - (2.0 * pinH / totalH);

    return Marker(
      point: LatLng(r.latitude, r.longitude),
      width: totalW,
      height: totalH,
      alignment: Alignment(0.0, alignY),
      child: GestureDetector(
        onTap: () {
          setState(() {
            _selectedRestaurant = r;
            _searchCtrl.text = r.name;
            _sheetSize = 0.28;
          });
          _mapController.move(LatLng(r.latitude, r.longitude), 16.0);
          if (_draggableSheetController.isAttached) {
            _draggableSheetController.animateTo(
              0.28,
              duration: const Duration(milliseconds: 200),
              curve: Curves.easeOut,
            );
          }
          _clearRoute();
          if (_userLocation == null && !_detectingLocation) {
            _detectUserLocation(moveToUser: false);
          }
        },
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            if (isSelected)
              AnimatedScale(
                scale: 1.08,
                duration: const Duration(milliseconds: 200),
                child: GoogleMapsPinWidget(
                  pinColor: style.color,
                  icon: style.icon,
                  isSelected: true,
                  isSponsor: r.isSponsor,
                  width: pinW,
                  height: pinH,
                ),
              )
            else
              GoogleMapsPinWidget(
                pinColor: style.color,
                icon: style.icon,
                isSelected: false,
                isSponsor: r.isSponsor,
                width: pinW,
                height: pinH,
              ),
            if (showLabel) ...[
              const SizedBox(height: 3),
              Flexible(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      r.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: isSelected ? 11.5 : 10.0,
                        fontWeight: FontWeight.w700,
                        color: isSelected
                            ? const Color(0xFFD93025)
                            : const Color(0xFF202124),
                        height: 1.15,
                        shadows: const [
                          Shadow(offset: Offset(-1, -1), color: Colors.white, blurRadius: 2.0),
                          Shadow(offset: Offset(1, -1), color: Colors.white, blurRadius: 2.0),
                          Shadow(offset: Offset(1, 1), color: Colors.white, blurRadius: 2.0),
                          Shadow(offset: Offset(-1, 1), color: Colors.white, blurRadius: 2.0),
                          Shadow(offset: Offset(0, 0), color: Colors.white, blurRadius: 4.0),
                        ],
                      ),
                    ),
                    if (r.rating != null && r.rating! > 0) ...[
                      const SizedBox(height: 1),
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(
                            Icons.star,
                            size: 11,
                            color: Color(0xFFF9AB00),
                          ),
                          const SizedBox(width: 1.5),
                          Text(
                            r.rating!.toStringAsFixed(1),
                            style: const TextStyle(
                              fontSize: 9.5,
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF3C4043),
                              height: 1.1,
                              shadows: [
                                Shadow(offset: Offset(-0.8, -0.8), color: Colors.white, blurRadius: 1.5),
                                Shadow(offset: Offset(0.8, -0.8), color: Colors.white, blurRadius: 1.5),
                                Shadow(offset: Offset(0.8, 0.8), color: Colors.white, blurRadius: 1.5),
                                Shadow(offset: Offset(-0.8, 0.8), color: Colors.white, blurRadius: 1.5),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  bool _loading = false;
  String? _error;

  // Trạng thái tìm đường đi bộ (Walking Route)
  List<LatLng> _routePoints = [];
  double? _routeDistanceMeters;
  double? _routeDurationSeconds;
  bool _isRouteFallback = false;
  bool _isLoadingRoute = false;
  int _routeRequestId = 0;
  String _formatWalkingTimeOnly() {
    final dur = _routeDurationSeconds ?? 0.0;
    if (dur < 60) return tr('duration_under_1m');
    final totalMinutes = (dur + 30) ~/ 60;
    return DisplayFormat.durationLabel(totalMinutes);
  }

  String _formatWalkingDistanceOnly() {
    final dist = _routeDistanceMeters ?? 0.0;
    if (dist < 1000) {
      return '${dist.round()} m';
    } else {
      return '${(dist / 1000).toStringAsFixed(1).replaceAll(".", ",")} km';
    }
  }


  void _clearRoute() {
    _routeRequestId++;
    _isLoadingRoute = false;
    _routePoints.clear();
    _routeDistanceMeters = null;
    _routeDurationSeconds = null;
    _isRouteFallback = false;
    setState(() {});
  }

  Future<void> _fetchWalkingRoute(Restaurant r) async {
    // 0. Nếu chưa có vị trí GPS người dùng, thử định vị lại nhanh
    if (_userLocation == null && !_detectingLocation) {
      await _detectUserLocation(moveToUser: false);
    }

    // 1. Xác định điểm xuất phát: ƯU TIÊN HÀNG ĐẦU LÀ VỊ TRÍ GPS THỰC TẾ CỦA NGƯỜI DÙNG (_userLocation)
    LatLng? startPos;
    if (_userLocation != null) {
      final distToDest = const Distance().as(
        LengthUnit.Meter,
        _userLocation!,
        LatLng(r.latitude, r.longitude),
      );
      if (distToDest >= 20) {
        startPos = _userLocation;
      }
    }

    // 2. Nếu không có GPS (hoặc GPS trùng quán đích), kiểm tra điểm người dùng đã ghim thủ công
    if (startPos == null && _pinnedLocation != null) {
      final distToDest = const Distance().as(
        LengthUnit.Meter,
        _pinnedLocation!,
        LatLng(r.latitude, r.longitude),
      );
      if (distToDest >= 20) {
        startPos = _pinnedLocation;
      }
    }

    // 3. Nếu chưa có GPS và chưa có điểm ghim hợp lệ: Sử dụng vị trí trung tâm mặc định tại Gia Lâm
    if (startPos == null) {
      const defaultOrigin1 = LatLng(21.0046, 105.9387); // HVNN Gia Lâm
      final d1 = const Distance().as(LengthUnit.Meter, defaultOrigin1, LatLng(r.latitude, r.longitude));
      if (d1 >= 20) {
        startPos = defaultOrigin1;
      } else {
        startPos = const LatLng(20.9980, 105.9420); // Thị trấn Trâu Quỳ
      }
    }

    final currentRequestId = ++_routeRequestId;
    setState(() {
      _isLoadingRoute = true;
    });

    try {
      final routeData = await widget.api.getRestaurantWalkingRoute(
        restaurantId: r.id,
        userLat: startPos.latitude,
        userLon: startPos.longitude,
      );

      if (!mounted || currentRequestId != _routeRequestId) return;

      // Chuyển đổi toạ độ: GeoJSON [lon, lat] -> Flutter LatLng(lat, lon)
      final List<LatLng> points = routeData.rawCoordinates
          .map((c) => LatLng(c[1], c[0]))
          .toList();

      setState(() {
        _routePoints = points;
        _routeDistanceMeters = routeData.distanceMeters;
        _routeDurationSeconds = routeData.durationSeconds;
        _isRouteFallback = routeData.isFallback;
      });

      // Fit camera bao quát toàn bộ hành trình
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || currentRequestId != _routeRequestId || _routePoints.isEmpty) return;

        final bounds = LatLngBounds.fromPoints(_routePoints);
        final spanMeters = const Distance().as(
          LengthUnit.Meter,
          bounds.southWest,
          bounds.northEast,
        );

        if (spanMeters < 20) {
          _mapController.move(bounds.center, 16.5);
        } else {
          _mapController.fitCamera(
            CameraFit.bounds(
              bounds: bounds,
              maxZoom: 17.5,
              padding: const EdgeInsets.only(top: 90, bottom: 240, left: 50, right: 50),
            ),
          );
        }
      });
    } catch (e) {
      if (!mounted || currentRequestId != _routeRequestId) return;

      String message;
      final errStr = e.toString().replaceFirst('Exception: ', '').trim();
      if (errStr.toLowerCase().contains('timeout') || errStr.toLowerCase().contains('quá thời gian')) {
        message = tr('map_route_timeout');
      } else if (errStr.toLowerCase().contains('socketexception') || errStr.toLowerCase().contains('failed to fetch')) {
        message = tr('map_no_network');
      } else if (errStr.isNotEmpty) {
        message = errStr;
      } else {
        message = tr('map_system_error');
      }

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(message),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted && currentRequestId == _routeRequestId) {
        setState(() {
          _isLoadingRoute = false;
        });
      }
    }
  }


  @override
  void dispose() {
    _draggableSheetController.dispose();
    _searchCtrl.dispose();
    _tileProvider.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _draggableSheetController.addListener(() {
      if (_draggableSheetController.isAttached) {
        final s = _draggableSheetController.size;
        setState(() {
          _sheetSize = s;
        });
        if (s <= 0.18 && _selectedRestaurant != null) {
          setState(() {
            _selectedRestaurant = null;
          });
        }
      }
    });
    _mapController = MapController();
    _loadAllRestaurants();
    _loadFavoriteRestaurants();
    if (widget.initialLat != null && widget.initialLon != null) {
      _currentCenter = LatLng(widget.initialLat!, widget.initialLon!);
      if (widget.initialRestaurant != null) {
        if (widget.currentUser != null || widget.initialRestaurant!.isSponsor) {
          _selectedRestaurant = widget.initialRestaurant;
          _searchCtrl.text = widget.initialRestaurant!.name;
        }
      }
      _loadNearby(_currentCenter.latitude, _currentCenter.longitude);
      _detectUserLocation(moveToUser: false);
      if (widget.routeRequestId > 0 && widget.initialRestaurant != null) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && _selectedRestaurant != null) {
            _fetchWalkingRoute(_selectedRestaurant!);
          }
        });
      }
    } else {
      _loadNearby(_currentCenter.latitude, _currentCenter.longitude);
      // Tự động định vị vị trí thực tế của người dùng (GPS thiết bị / IP trực tuyến)
      _detectUserLocation(moveToUser: false);
    }
  }

  Future<void> _detectUserLocation({bool moveToUser = true}) async {
    if (_detectingLocation) return;
    setState(() {
      _detectingLocation = true;
    });

    try {
      String? name;

      // 1. Lấy toạ độ GPS chính xác từ thiết bị / trình duyệt (KHÔNG DÙNG IP FALLBACK)
      final devPos = await LocationService.getDeviceLocation();
      if (devPos != null) {
        final targetPos = LatLng(devPos['lat']!, devPos['lon']!);
        name = tr('your_location');

        // Phản hồi ngay lập tức: Di chuyển bản đồ & tải quán xung quanh không cần chờ mạng
        final inGiaLam = isPointInGiaLam(targetPos);
        if (mounted) {
          setState(() {
            _userLocation = targetPos;
            _userLocationName = name;
            _detectingLocation = false;
            if (inGiaLam && moveToUser) {
              _currentCenter = targetPos;
              _pinnedLocation = targetPos;
              _searchCtrl.text = name!;
              _selectedRestaurant = null;
            }
          });

          if (inGiaLam) {
            if (moveToUser) {
              _mapController.move(targetPos, 15.0);
              _loadNearby(targetPos.latitude, targetPos.longitude);
            }
          } else {
            if (moveToUser) {
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(tr('gps_outside_gialam_route')),
                  backgroundColor: const Color(0xFFE65100),
                  duration: const Duration(seconds: 4),
                ),
              );
            }
          }
        }

        // Tra cứu địa chỉ chi tiết ngầm trong nền để không chặn giao diện
        widget.api.reverseMap(targetPos.latitude, targetPos.longitude).then((addr) {
          if (mounted && addr.isNotEmpty) {
            setState(() {
              _userLocationName = addr;
              if (_pinnedLocation == targetPos) {
                _searchCtrl.text = addr;
              }
            });
          }
        }).catchError((_) {});
      } else {
        if (mounted && moveToUser) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(tr('gps_permission_browser')),
              duration: const Duration(seconds: 3),
            ),
          );
        }
      }
    } catch (_) {
      // Giữ nguyên toạ độ hiện tại, không gán cứng
    } finally {
      if (mounted) {
        setState(() {
          _detectingLocation = false;
        });
      }
    }
  }

  @override
  void didUpdateWidget(covariant MapScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser?.id != oldWidget.currentUser?.id) {
      if (widget.currentUser == null) {
        _savedRestaurantIds.clear();
        if (_selectedRestaurant != null && !_selectedRestaurant!.isSponsor) {
          setState(() {
            _selectedRestaurant = null;
          });
        }
      } else {
        _loadFavoriteRestaurants();
      }
      _loadAllRestaurants();
      _loadNearby(_currentCenter.latitude, _currentCenter.longitude);
    }
    final isNewRouteRequest = widget.routeRequestId > 0 && widget.routeRequestId != oldWidget.routeRequestId;
    if (widget.initialLat != null &&
        widget.initialLon != null &&
        (isNewRouteRequest ||
         widget.initialLat != oldWidget.initialLat ||
         widget.initialLon != oldWidget.initialLon ||
         widget.initialRestaurant != oldWidget.initialRestaurant)) {
      final newPos = LatLng(widget.initialLat!, widget.initialLon!);
      setState(() {
        _currentCenter = newPos;
        if (widget.initialRestaurant == null) {
          _pinnedLocation = newPos;
        } else {
          _selectedRestaurant = widget.initialRestaurant;
          _searchCtrl.text = widget.initialRestaurant!.name;
          // Nếu _pinnedLocation trước đó bị trùng với quán thì bỏ đi để tránh tự điều hướng về chính mình
          if (_pinnedLocation != null) {
            final d = const Distance().as(LengthUnit.Meter, _pinnedLocation!, newPos);
            if (d < 20) {
              _pinnedLocation = null;
            }
          }
        }
      });
      _mapController.move(newPos, 16.0);
      _loadNearby(newPos.latitude, newPos.longitude);
      if (isNewRouteRequest && widget.initialRestaurant != null) {
        // Tự động kích hoạt vẽ lộ trình chỉ đường đi bộ tới quán
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && _selectedRestaurant != null) {
            _fetchWalkingRoute(_selectedRestaurant!);
          }
        });
      } else {
        _clearRoute();
      }
      if (_userLocation == null) {
        _detectUserLocation(moveToUser: false);
      }
    }
  }

  Future<void> _loadAllRestaurants() async {
    try {
      final list = await widget.api.getRestaurants(limit: 500);
      if (mounted) {
        final giaLamOnly = list.where((r) => isPointInGiaLam(LatLng(r.latitude, r.longitude))).toList();
        setState(() {
          _allRestaurants = giaLamOnly;
        });
      }
    } catch (_) {}
  }

  Future<void> _loadNearby(double lat, double lon) async {
    try {
      final list = await widget.api.getNearbyRestaurants(lat: lat, lon: lon, radiusKm: _radiusKm);
      if (mounted) {
        final giaLamOnly = list.where((r) => isPointInGiaLam(LatLng(r.latitude, r.longitude))).toList();
        setState(() {
          _nearbyRestaurants = giaLamOnly;
        });
      }
    } catch (_) {}
  }

  Future<void> _onMapTap(LatLng point) async {
    if (_routePoints.isNotEmpty) {
      _clearRoute();
      return;
    }
    if (!isPointInGiaLam(point)) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(tr('out_of_bounds_district')),
          backgroundColor: const Color(0xFFE65100),
          duration: const Duration(seconds: 2),
        ),
      );
      return;
    }
    setState(() {
      _pinnedLocation = point;
      _selectedRestaurant = null;
      _searchCtrl.text = '${point.latitude.toStringAsFixed(4)}, ${point.longitude.toStringAsFixed(4)}';
    });

    _loadNearby(point.latitude, point.longitude);

    try {
      final addr = await widget.api.reverseMap(point.latitude, point.longitude);
      if (mounted && addr.isNotEmpty) {
        setState(() {
          _searchCtrl.text = addr;
        });
      }
    } catch (_) {}
  }


  void _showMenuBottomSheet(Restaurant r) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => Stack(
        children: [
          GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => Navigator.of(ctx).pop(),
            child: const SizedBox.expand(),
          ),
          DraggableScrollableSheet(
            initialChildSize: 0.92,
            minChildSize: 0.5,
            maxChildSize: 0.95,
            builder: (_, scrollController) {
              return Container(
                decoration: const BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
                ),
                child: RestaurantMenuWidget(
                  api: widget.api,
                  restaurant: r,
                  scrollController: scrollController,
                  currentUser: widget.currentUser,
                  onRequireLogin: widget.onRequireLogin,
                  onNavigateToMap: (lat, lon, [res]) {
                    final target = res ?? r;
                    setState(() {
                      _selectedRestaurant = target;
                    });
                    _mapController.move(LatLng(lat, lon), 16.0);
                    _fetchWalkingRoute(target);
                  },
                ),
              );
            },
          ),
        ],
      ),
    );
  }

  void _showRadiusPicker() {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) => Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(tr('radius_filter'), style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
                  Text('${_radiusKm.toStringAsFixed(0)} km', style: const TextStyle(fontWeight: FontWeight.bold, color: kPrimaryGreen, fontSize: 16)),
                ],
              ),
              const SizedBox(height: 16),
              Slider(
                value: _radiusKm,
                min: 1.0,
                max: 20.0,
                divisions: 19,
                activeColor: Colors.deepOrange,
                label: '${_radiusKm.toStringAsFixed(0)} km',
                onChanged: (val) {
                  setSheetState(() => _radiusKm = val);
                  setState(() => _radiusKm = val);
                },
                onChangeEnd: (val) {
                  if (_pinnedLocation != null) {
                    _loadNearby(_pinnedLocation!.latitude, _pinnedLocation!.longitude);
                  }
                },
              ),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  style: FilledButton.styleFrom(
                    backgroundColor: Colors.black,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  onPressed: () {
                    Navigator.pop(ctx);
                    if (_pinnedLocation != null) {
                      _loadNearby(_pinnedLocation!.latitude, _pinnedLocation!.longitude);
                    }
                  },
                  child: Text(tr('btn_apply')),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF7FAF7),
      body: Stack(
        children: [
          // 1. BẢN ĐỒ OPENSTREETMAP TƯƠNG TÁC GIA LÂM
          FlutterMap(
            mapController: _mapController,
            options: MapOptions(
              initialCenter: _currentCenter,
              initialZoom: 14.0,
              minZoom: 11.5,
              maxZoom: 20.0,
              cameraConstraint: CameraConstraint.containCenter(
                bounds: giaLamBounds,
              ),
              onPositionChanged: (pos, hasGesture) {
                final z = pos.zoom;
                final c = pos.center;
                if (!hasGesture) {
                  // Vừa thả ngón tay hoặc kết thúc gesture: cập nhật ngay tức thì
                  setState(() {
                    _currentZoom = z;
                    _currentCenter = c;
                  });
                } else {
                  // Trong lúc đang chạm vuốt: chỉ setState khi zoom lệch lớn (>= 0.6) để giữ 60fps mượt mà
                  if ((z - _currentZoom).abs() >= 0.6) {
                    setState(() {
                      _currentZoom = z;
                      _currentCenter = c;
                    });
                  }
                }
              },
              onTap: (tapPosition, point) => _onMapTap(point),
            ),
            children: [
              TileLayer(
                urlTemplate: 'https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png',
                subdomains: const ['a', 'b', 'c'],
                userAgentPackageName: 'com.ptc1.mobile',
                tileBounds: giaLamBounds,
                maxNativeZoom: 19,
                maxZoom: 20.0,
                tileProvider: _tileProvider,
                evictErrorTileStrategy: EvictErrorTileStrategy.notVisibleRespectMargin,
              ),
              // 1.1 LOP MAT NA CAT MIENG BANH GIA LAM - CHE PHU VINH VIEN 100% CAC VUNG NGOAI
              PolygonLayer(
                polygons: [
                  Polygon(
                    points: const [
                      LatLng(25.0, 102.0),
                      LatLng(25.0, 110.0),
                      LatLng(17.0, 110.0),
                      LatLng(17.0, 102.0),
                    ],
                    holePointsList: [giaLamBoundaryPolygon],
                    color: const Color(0xFFFAFAFA),
                    borderColor: Colors.transparent,
                    borderStrokeWidth: 0,
                  ),
                ],
              ),
              // 1.2 DUONG GAP KHUC RANH GIOI MIENG BANH GIA LAM
              PolylineLayer(
                polylines: [
                  Polyline(
                    points: [...giaLamBoundaryPolygon, giaLamBoundaryPolygon.first],
                    color: kPrimaryGreen,
                    strokeWidth: 3.5,
                  ),
                  if (_routePoints.isNotEmpty)
                    Polyline(
                      points: _routePoints,
                      color: const Color(0xFF2563EB),
                      strokeWidth: 5.0,
                      strokeCap: StrokeCap.round,
                      strokeJoin: StrokeJoin.round,
                    ),
                ],
              ),
              MarkerLayer(
                markers: [
                  if (_userLocation != null)
                    Marker(
                      point: _userLocation!,
                      width: 52,
                      height: 52,
                      child: Tooltip(
                        message: trArgs('your_location_with_name', {
                          'name': _userLocationName ?? tr('device_gps'),
                        }),
                        child: Stack(
                          alignment: Alignment.center,
                          children: [
                            Container(
                              width: 48,
                              height: 48,
                              decoration: BoxDecoration(
                                color: Colors.blue.withAlpha(64),
                                shape: BoxShape.circle,
                              ),
                            ),
                            Container(
                              width: 20,
                              height: 20,
                              decoration: BoxDecoration(
                                color: Colors.blue[600],
                                shape: BoxShape.circle,
                                border: Border.all(color: Colors.white, width: 3),
                                boxShadow: const [
                                  BoxShadow(color: Colors.black26, blurRadius: 4, offset: Offset(0, 2)),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),

                  // 1.3 Badge thời gian đi bộ nổi trên tuyến đường (Chuẩn Google Maps)
                  if (_routePoints.length > 1)
                    Marker(
                      point: _routePoints[_routePoints.length ~/ 2],
                      width: 120,
                      height: 38,
                      alignment: Alignment.center,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                        decoration: BoxDecoration(
                          color: const Color(0xFF1D4ED8),
                          borderRadius: BorderRadius.circular(20),
                          boxShadow: const [
                            BoxShadow(color: Colors.black38, blurRadius: 6, offset: Offset(0, 2)),
                          ],
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            const Icon(Icons.directions_walk, color: Colors.white, size: 16),
                            const SizedBox(width: 4),
                            Flexible(
                              child: Text(
                                _formatWalkingTimeOnly(),
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontWeight: FontWeight.bold,
                                  fontSize: 12,
                                ),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),

                  // Hiển thị danh sách quán ăn theo viewport và chống đè marker
                  ..._buildVisibleRestaurantMarkers(),
                ],
              ),
            ],
          ),

          // 2.1 KHUNG XUẤT PHÁT - ĐÍCH ĐẾN CHUẨN GOOGLE MAPS (KHI ĐANG CHỈ ĐƯỜNG)
          if (_routePoints.isNotEmpty)
            Positioned(
              top: 12,
              left: 16,
              right: 16,
              child: Card(
                elevation: 6,
                color: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(16),
                ),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  child: Row(
                    children: [
                      Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Container(
                            width: 12,
                            height: 12,
                            decoration: BoxDecoration(
                              color: const Color(0xFF2563EB),
                              shape: BoxShape.circle,
                              border: Border.all(color: Colors.white, width: 2),
                              boxShadow: const [
                                BoxShadow(color: Colors.black26, blurRadius: 2),
                              ],
                            ),
                          ),
                          Padding(
                            padding: const EdgeInsets.symmetric(vertical: 3),
                            child: Column(
                              children: List.generate(
                                3,
                                (_) => Container(
                                  width: 2,
                                  height: 2,
                                  margin: const EdgeInsets.symmetric(vertical: 1),
                                  decoration: const BoxDecoration(
                                    color: Color(0xFF94A3B8),
                                    shape: BoxShape.circle,
                                  ),
                                ),
                              ),
                            ),
                          ),
                          const Icon(Icons.location_on, color: Color(0xFFEA4335), size: 18),
                        ],
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              _userLocationName ?? tr('your_location'),
                              style: const TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w500,
                                color: Color(0xFF1E293B),
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const Padding(
                              padding: EdgeInsets.symmetric(vertical: 4),
                              child: Divider(height: 1, color: Color(0xFFE2E8F0)),
                            ),
                            Text(
                              _selectedRestaurant?.name ?? tr('destination'),
                              style: const TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.bold,
                                color: Color(0xFF1E293B),
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 8),
                      Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          InkWell(
                            onTap: () {
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(
                                  content: Text(tr('route_options')),
                                  duration: const Duration(seconds: 1),
                                ),
                              );
                            },
                            child: const Padding(
                              padding: EdgeInsets.all(4),
                              child: Icon(Icons.more_vert, size: 20, color: Color(0xFF64748B)),
                            ),
                          ),
                          const SizedBox(height: 4),
                          InkWell(
                            onTap: () {
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(
                                  content: Text(tr('reverse_route')),
                                  duration: const Duration(seconds: 1),
                                ),
                              );
                            },
                            child: const Padding(
                              padding: EdgeInsets.all(4),
                              child: Icon(Icons.swap_vert, size: 20, color: Color(0xFF64748B)),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),

          // 2. KHUNG TÌM KIẾM NỔI & HÀNG CHIP LỌC TRÊN BẢN ĐỒ
          if (_routePoints.isEmpty)
            Positioned(
              top: MediaQuery.of(context).padding.top + 8,
              left: 16,
              right: 16,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Align(
                    alignment: Alignment.topLeft,
                    child: SizedBox(
                      width: 0,
                      height: 0,
                      child: Text(
                        tr('map_title'),
                        style: TextStyle(fontSize: 0, color: Colors.transparent),
                      ),
                    ),
                  ),

                  // Thanh tìm kiếm nổi: một khung duy nhất, nền trắng, bo pill,
                  // placeholder "Tìm quán ăn, món ăn...", icon lọc ở bên phải. Bỏ nút "Tìm" xanh lá.
                  Container(
                    height: 48,
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(24),
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withOpacity(0.08),
                          blurRadius: 10,
                          offset: const Offset(0, 3),
                        ),
                      ],
                    ),
                    child: Row(
                      children: [
                        const Padding(
                          padding: EdgeInsets.only(left: 14, right: 10),
                          child: Icon(Icons.location_on_rounded, color: Color(0xFF0F766E), size: 22),
                        ),
                        Expanded(
                          child: TextField(
                            controller: _searchCtrl,
                            readOnly: true,
                            enableInteractiveSelection: false,
                            style: GoogleFonts.nunito(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: const Color(0xFF1E293B),
                            ),
                            decoration: const InputDecoration(
                              border: InputBorder.none,
                              enabledBorder: InputBorder.none,
                              focusedBorder: InputBorder.none,
                              disabledBorder: InputBorder.none,
                              errorBorder: InputBorder.none,
                              filled: false,
                              fillColor: Colors.transparent,
                              isDense: true,
                              contentPadding: EdgeInsets.symmetric(vertical: 12),
                            ),
                          ),
                        ),
                        if (_searchCtrl.text.isNotEmpty)
                          IconButton(
                            icon: const Icon(Icons.clear_rounded, size: 18, color: Color(0xFF94A3B8)),
                            onPressed: () {
                              _searchCtrl.clear();
                              setState(() {
                                _pinnedLocation = null;
                                _selectedRestaurant = null;
                                _clearRoute();
                              });
                            },
                          ),
                        InkWell(
                          onTap: _showRadiusPicker,
                          borderRadius: BorderRadius.circular(20),
                          child: const Padding(
                            padding: EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                            child: Icon(Icons.tune, color: Color(0xFF0F766E), size: 20),
                          ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 8),

                  // Hàng chip lọc ngay dưới: Gần tôi, Theo khu vực, Tất cả, Đang mở cửa, Phở/Bún, ...
                  // (gộp "Gần tôi / Theo khu vực" vào đây). Chip đang chọn nền teal #0F766E.
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        _buildFilterChipItem(
                          label: tr('cat_all'),
                          icon: Icons.restaurant_menu,
                          isSelected: _selectedCategory == 'Tất cả' && !_onlyOpenNow,
                          onTap: () {
                            setState(() {
                              _selectedCategory = 'Tất cả';
                              _onlyOpenNow = false;
                            });
                          },
                        ),
                        const SizedBox(width: 8),
                        _buildFilterChipItem(
                          label: tr('filter_near_me'),
                          icon: Icons.near_me_rounded,
                          isSelected: _isNearMeActive,
                          onTap: () {
                            setState(() => _isNearMeActive = !_isNearMeActive);
                            if (_isNearMeActive) {
                              if (_userLocation != null) {
                                _mapController.move(_userLocation!, 15.0);
                              } else {
                                _detectUserLocation(moveToUser: true);
                              }
                            }
                          },
                        ),
                        const SizedBox(width: 8),
                        _buildFilterChipItem(
                          label: tr('filter_by_area'),
                          trailingIcon: Icons.keyboard_arrow_down_rounded,
                          isSelected: false,
                          onTap: _showRadiusPicker,
                        ),
                        const SizedBox(width: 8),
                        _buildFilterChipItem(
                          label: tr('filter_open_now'),
                          icon: Icons.access_time_rounded,
                          isSelected: _onlyOpenNow,
                          onTap: () {
                            setState(() => _onlyOpenNow = !_onlyOpenNow);
                          },
                        ),
                        const SizedBox(width: 8),
                        ..._filterCategories.map((cat) {
                          final isSelected = _selectedCategory == cat.name;
                          return Padding(
                            padding: const EdgeInsets.only(right: 8),
                            child: _buildFilterChipItem(
                              label: _getCategoryLabel(cat.name),
                              icon: cat.icon,
                              isSelected: isSelected,
                              onTap: () {
                                setState(() {
                                  _selectedCategory = isSelected ? 'Tất cả' : cat.name;
                                });
                              },
                            ),
                          );
                        }),
                      ],
                    ),
                  ),

                  if (_error != null)
                    Container(
                      margin: const EdgeInsets.only(top: 8),
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: Colors.red.shade50,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(trArgs('err_with_detail', {'err': _error!}), style: const TextStyle(color: Colors.red)),
                    ),
                ],
              ),
            ),

          // NÚT CHÚ THÍCH MARKER (GÓC TRÁI DƯỚI) - Ẩn khi mở chi tiết quán
          if (_selectedRestaurant == null)
            AnimatedPositioned(
              duration: const Duration(milliseconds: 250),
              curve: Curves.easeOutCubic,
              left: 16,
              bottom: 24,
              child: Tooltip(
                message: tr('legend_tooltip'),
                child: Container(
                  height: 40,
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withOpacity(0.15),
                        blurRadius: 8,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: Material(
                    color: Colors.transparent,
                    borderRadius: BorderRadius.circular(20),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(20),
                      onTap: () => _showMarkerLegendBottomSheet(context),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 12),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.info_outline, color: Color(0xFF0F766E), size: 18),
                            const SizedBox(width: 6),
                            Text(
                              tr('legend_btn'),
                              style: const TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.bold,
                                color: Color(0xFF0F766E),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),

          // 3. NÚT ĐỊNH VỊ TỌA ĐỘ VỊ TRÍ, GÓC PHẢI DƯỚI - Ẩn khi mở chi tiết quán
          if (_selectedRestaurant == null)
            AnimatedPositioned(
              duration: const Duration(milliseconds: 250),
              curve: Curves.easeOutCubic,
              right: 16,
              bottom: 24,
              child: Tooltip(
                message: tr('my_location'),
                child: Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(
                    color: Colors.white,
                    shape: BoxShape.circle,
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withOpacity(0.18),
                        blurRadius: 8,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: Material(
                    color: Colors.transparent,
                    shape: const CircleBorder(),
                    child: InkWell(
                      customBorder: const CircleBorder(),
                      onTap: () {
                        if (_userLocation != null) {
                          _mapController.move(_userLocation!, 15.0);
                        }
                        _detectUserLocation(moveToUser: false);
                      },
                      child: Center(
                        child: _detectingLocation
                            ? const SizedBox(
                                width: 20,
                                height: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: Color(0xFF0F766E),
                                ),
                              )
                            : const Icon(Icons.my_location, color: Color(0xFF0F766E), size: 22),
                      ),
                    ),
                  ),
                ),
              ),
            ),

          // 4. SHEET ĐIỀU HƯỚNG CHỈ ĐƯỜNG HOẶC CHI TIẾT QUÁN ĂN (VỚI 3 SNAP POINTS)
          if (_selectedRestaurant != null)
            _routePoints.isNotEmpty
                ? Positioned(
                    left: 0,
                    right: 0,
                    bottom: 0,
                    child: Container(
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withAlpha(45),
                            blurRadius: 16,
                            offset: const Offset(0, -4),
                          ),
                        ],
                      ),
                      padding: const EdgeInsets.fromLTRB(20, 10, 20, 20),
                      child: SafeArea(
                        top: false,
                        child: _buildDirectionsOverviewSheet(),
                      ),
                    ),
                  )
                : DraggableScrollableSheet(
                    controller: _draggableSheetController,
                    initialChildSize: 0.28,
                    minChildSize: 0.12,
                    maxChildSize: 0.85,
                    snap: true,
                    snapSizes: const [0.28, 0.85],
                    builder: (context, scrollController) {
                      return Container(
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
                          boxShadow: [
                            BoxShadow(
                              color: Colors.black.withAlpha(45),
                              blurRadius: 16,
                              offset: const Offset(0, -4),
                            ),
                          ],
                        ),
                        child: SafeArea(
                          top: false,
                          child: _buildRestaurantDetailsSheet(scrollController),
                        ),
                      );
                    },
                  ),
        ],
      ),
    );
  }


  Widget _buildDirectionsOverviewSheet() {
    final walkTime = _formatWalkingTimeOnly();
    final walkDist = _formatWalkingDistanceOnly();


    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Thanh kéo drag handle
        Center(
          child: Container(
            width: 38,
            height: 4.5,
            margin: const EdgeInsets.only(bottom: 12),
            decoration: BoxDecoration(
              color: Colors.grey.shade300,
              borderRadius: BorderRadius.circular(3),
            ),
          ),
        ),

        // Hàng tiêu đề: "Đi bộ" và các nút tùy chọn, chia sẻ, đóng X
        Row(
          children: [
            Text(
              tr('walking'),
              style: const TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.bold,
                color: Color(0xFF1E293B),
              ),
            ),
            const Spacer(),
            InkWell(
              onTap: () {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(tr('route_options')),
                    duration: const Duration(seconds: 1),
                  ),
                );
              },
              borderRadius: BorderRadius.circular(20),
              child: Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: Colors.grey.shade100,
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.tune, size: 20, color: Color(0xFF475569)),
              ),
            ),
            const SizedBox(width: 8),
            InkWell(
              onTap: () {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text('${tr('share_route')} ${_selectedRestaurant!.name}'),
                    duration: const Duration(seconds: 1),
                  ),
                );
              },
              borderRadius: BorderRadius.circular(20),
              child: Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: Colors.grey.shade100,
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.share_outlined, size: 20, color: Color(0xFF475569)),
              ),
            ),
            const SizedBox(width: 8),
            InkWell(
              onTap: _clearRoute,
              borderRadius: BorderRadius.circular(20),
              child: Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: Colors.grey.shade100,
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.close, size: 20, color: Color(0xFF475569)),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),

        // Tóm tắt thời gian & cự ly lớn
        Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 8,
          children: [
            Text(
              '$walkTime ($walkDist)',
              style: const TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.bold,
                color: Color(0xFF1E293B),
              ),
            ),
            Text(
              tr('mostly_flat'),
              style: TextStyle(
                fontSize: 14,
                color: Colors.grey.shade600,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
        const SizedBox(height: 4),

        // Chi tiết tuyến đường / địa chỉ
        Text(
          _selectedRestaurant!.address != null && _selectedRestaurant!.address!.isNotEmpty
              ? trArgs('via_address', {'addr': _selectedRestaurant!.address!})
              : trArgs('shortest_walking_to', {'name': _selectedRestaurant!.name}),
          style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),

        if (_isRouteFallback) ...[
          const SizedBox(height: 4),
          Text(
            tr('straight_estimate_warn'),
            style: const TextStyle(fontSize: 12, color: Colors.orange, fontWeight: FontWeight.w600),
          ),
        ] else if ((_routeDistanceMeters ?? 0) > 15000) ...[
          const SizedBox(height: 4),
          Text(
            tr('far_distance_warn'),
            style: const TextStyle(fontSize: 12, color: Colors.deepOrange, fontWeight: FontWeight.w600),
          ),
        ],
        const SizedBox(height: 16),

        // Dãy nút hành động: [Bắt đầu] (Teal) | [Thực đơn] | [Chi tiết quán]
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFF0F766E),
                  foregroundColor: Colors.white,
                  elevation: 0,
                  padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                  shape: const StadiumBorder(),
                ),
                icon: const Icon(Icons.navigation, size: 18),
                label: Text(
                  tr('start'),
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                ),
                onPressed: () {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text('${tr('start_walking')} ${_selectedRestaurant!.name}'),
                      backgroundColor: const Color(0xFF0F766E),
                      duration: const Duration(seconds: 2),
                    ),
                  );
                },
              ),
              const SizedBox(width: 8),
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFFE0F2FE),
                  foregroundColor: const Color(0xFF0369A1),
                  elevation: 0,
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  shape: const StadiumBorder(),
                ),
                icon: const Icon(Icons.restaurant_menu, size: 18),
                label: Text(
                  AppLanguage.instance.isVietnamese ? 'Thực đơn' : 'Menu',
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                ),
                onPressed: () => _showMenuBottomSheet(_selectedRestaurant!),
              ),
              const SizedBox(width: 8),
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFFF1F5F9),
                  foregroundColor: const Color(0xFF475569),
                  elevation: 0,
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                  shape: const StadiumBorder(),
                ),
                icon: const Icon(Icons.info_outline, size: 18),
                label: Text(
                  AppLanguage.instance.isVietnamese ? 'Chi tiết quán' : 'Details',
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                ),
                onPressed: _clearRoute,
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildSafeImage({
    required double width,
    required double height,
    BorderRadius? borderRadius,
    String? imageUrl,
  }) {
    final clipRadius = borderRadius ?? BorderRadius.circular(14);
    if (imageUrl != null && imageUrl.isNotEmpty) {
      return ClipRRect(
        borderRadius: clipRadius,
        child: Image.network(
          imageUrl,
          width: width,
          height: height,
          fit: BoxFit.cover,
          errorBuilder: (_, __, ___) => _buildFallbackFoodImage(width, height, clipRadius),
        ),
      );
    }
    return _buildFallbackFoodImage(width, height, clipRadius);
  }

  Widget _buildFallbackFoodImage(double width, double height, BorderRadius radius) {
    return ClipRRect(
      borderRadius: radius,
      child: Image.asset(
        'assets/images/featured_food.jpg',
        width: width,
        height: height,
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => Container(
          width: width,
          height: height,
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              colors: [Color(0xFFFED7AA), Color(0xFFFDBA74)],
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
            ),
          ),
          child: const Center(
            child: Icon(Icons.restaurant_rounded, color: Color(0xFFC2410C), size: 34),
          ),
        ),
      ),
    );
  }

  Widget _buildRestaurantDetailsSheet(ScrollController scrollController) {
    final open = isOpenNow(_selectedRestaurant!.openTime, _selectedRestaurant!.closeTime);

    // Xác định toạ độ xuất phát từ vị trí GPS thực tế / điểm ghim / tâm bản đồ Gia Lâm
    final origin = _userLocation ??
        _pinnedLocation ??
        (isPointInGiaLam(_currentCenter) ? _currentCenter : const LatLng(21.0046, 105.9387));

    int distanceMeters;
    int walkMinutes;

    if (_routeDistanceMeters != null && _routeDurationSeconds != null && _routeDistanceMeters! > 0) {
      // 1. Tuyến đường thực tế đã tính qua OSRM
      distanceMeters = _routeDistanceMeters!.round();
      walkMinutes = ((_routeDurationSeconds! + 30) ~/ 60).clamp(1, 999);
    } else {
      // 2. Tính khoảng cách thực tế từ vị trí người dùng đến quán
      final straightMeters = const Distance().as(
        LengthUnit.Meter,
        origin,
        LatLng(_selectedRestaurant!.latitude, _selectedRestaurant!.longitude),
      );

      if (_selectedRestaurant!.distanceKm != null && _selectedRestaurant!.distanceKm! > 0) {
        distanceMeters = (_selectedRestaurant!.distanceKm! * 1000).round();
      } else if (straightMeters < 50) {
        distanceMeters = straightMeters.round();
      } else {
        // Hệ số uốn lượn đường sá đô thị thực tế (~1.2x đường chim bay)
        distanceMeters = (straightMeters * 1.2).round();
      }

      // Tốc độ đi bộ trung bình ~75m/phút (~4.5 km/h)
      walkMinutes = (distanceMeters / 75).ceil().clamp(1, 999);
    }

    final distanceLabel = distanceMeters < 1000
        ? '${distanceMeters}m'
        : '${(distanceMeters / 1000).toStringAsFixed(1)}km';

    return SingleChildScrollView(
      controller: scrollController,
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 20),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // 1. PEEK VIEW: Drag handle
          Center(
            child: Container(
              width: 36,
              height: 4,
              margin: const EdgeInsets.only(bottom: 8),
              decoration: BoxDecoration(
                color: const Color(0xFFCBD5E1),
                borderRadius: BorderRadius.circular(2),
              ),
            ),
          ),

          // 2. PEEK VIEW: Tên quán + Nút Báo cáo + Nút lưu + Nút đóng X
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Text(
                  _selectedRestaurant!.name,
                  style: GoogleFonts.nunito(
                    fontWeight: FontWeight.w800,
                    fontSize: 16,
                    color: const Color(0xFF0F291E),
                    height: 1.25,
                  ),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              const SizedBox(width: 8),
              // Nút Báo cáo quán đóng cửa / sai thông tin
              Tooltip(
                message: tr('report_place_tooltip'),
                child: InkWell(
                  onTap: () => _showReportClosureDialog(_selectedRestaurant!),
                  borderRadius: BorderRadius.circular(8),
                  child: Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(
                      color: const Color(0xFFFFF1F2),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: const Color(0xFFFECDD3), width: 0.8),
                    ),
                    child: const Icon(Icons.outlined_flag_rounded, size: 17, color: Color(0xFFE11D48)),
                  ),
                ),
              ),
              const SizedBox(width: 6),
              // Nút Bookmark / Yêu thích quán
              Builder(
                builder: (context) {
                  final isSaved = _selectedRestaurant != null && _savedRestaurantIds.contains(_selectedRestaurant!.id);
                  return Tooltip(
                    message: isSaved ? tr('saved_place') : tr('save_place'),
                    child: InkWell(
                      key: const ValueKey('restaurant_bookmark_btn'),
                      onTap: () => _toggleSaveRestaurant(_selectedRestaurant!),
                      borderRadius: BorderRadius.circular(8),
                      child: Container(
                        width: 32,
                        height: 32,
                        decoration: BoxDecoration(
                          color: isSaved ? const Color(0xFFE6F4F1) : const Color(0xFFF1F5F9),
                          borderRadius: BorderRadius.circular(8),
                          border: isSaved ? Border.all(color: kPrimaryGreen.withOpacity(0.4), width: 0.8) : null,
                        ),
                        child: Icon(
                          isSaved ? Icons.bookmark_rounded : Icons.bookmark_border_rounded,
                          size: 17,
                          color: isSaved ? kPrimaryGreen : const Color(0xFF475569),
                        ),
                      ),
                    ),
                  );
                },
              ),
              const SizedBox(width: 6),
              InkWell(
                onTap: () {
                  setState(() => _selectedRestaurant = null);
                },
                borderRadius: BorderRadius.circular(8),
                child: Container(
                  width: 32,
                  height: 32,
                  decoration: BoxDecoration(
                    color: const Color(0xFFF1F5F9),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Icon(Icons.close_rounded, size: 17, color: Color(0xFF475569)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),

          // 3. PEEK VIEW: Badge mở cửa + Rating + Khoảng cách/thời gian đi
          Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 8,
            runSpacing: 4,
            children: [
              if (!open)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2.5),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFEE2E2),
                    borderRadius: BorderRadius.circular(5),
                    border: Border.all(color: const Color(0xFFFECACA), width: 0.8),
                  ),
                  child: Text(
                    '${tr('closed_prefix')}${_selectedRestaurant!.openTime ?? "08:00"}',
                    style: GoogleFonts.nunito(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: const Color(0xFFDC2626),
                    ),
                  ),
                )
              else
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2.5),
                  decoration: BoxDecoration(
                    color: const Color(0xFFDCFCE7),
                    borderRadius: BorderRadius.circular(5),
                    border: Border.all(color: const Color(0xFFBBF7D0), width: 0.8),
                  ),
                  child: Text(
                    '${tr('open_now_prefix')}${_selectedRestaurant!.closeTime ?? "22:00"}',
                    style: GoogleFonts.nunito(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: const Color(0xFF16A34A),
                    ),
                  ),
                ),

              // Rating
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.star_rounded, size: 14, color: Color(0xFFF59E0B)),
                  const SizedBox(width: 2),
                  Text(
                    _selectedRestaurant!.rating != null && _selectedRestaurant!.rating! > 0
                        ? _selectedRestaurant!.rating!.toStringAsFixed(1)
                        : '4.5',
                    style: GoogleFonts.nunito(
                      fontWeight: FontWeight.w800,
                      fontSize: 11.5,
                      color: const Color(0xFF1E293B),
                    ),
                  ),
                ],
              ),

              // Khoảng cách & thời gian di chuyển
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(5),
                  border: Border.all(color: const Color(0xFFE2E8F0)),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.directions_walk_rounded, size: 12, color: Color(0xFF0F766E)),
                    const SizedBox(width: 3),
                    Text(
                      walkMinutes < 60
                          ? trArgs('walk_mins_distance', {
                              'm': walkMinutes,
                              'dist': distanceLabel,
                            })
                          : '~${DisplayFormat.durationLabel(walkMinutes)} ($distanceLabel)',
                      style: GoogleFonts.nunito(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: const Color(0xFF0F766E),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),

          // 4. PEEK VIEW: Nút chính [Chỉ đường] nổi bật + Các nút phụ tròn [Gọi quán] [Thực đơn/Chi tiết]
          Row(
            children: [
              // Nút chính: Chỉ đường (Primary CTA - To, nổi bật, dễ bấm)
              Expanded(
                child: Container(
                  height: 44,
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(14),
                    boxShadow: [
                      BoxShadow(
                        color: const Color(0xFF0F766E).withOpacity(0.22),
                        blurRadius: 8,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF0F766E),
                      foregroundColor: Colors.white,
                      elevation: 0,
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                    ),
                    icon: _isLoadingRoute
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                          )
                        : const Icon(Icons.navigation_rounded, size: 18, color: Colors.white),
                    label: Text(
                      tr('directions'),
                      style: GoogleFonts.nunito(
                        fontWeight: FontWeight.w800,
                        fontSize: 14.5,
                        color: Colors.white,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    onPressed: _isLoadingRoute ? null : () => _fetchWalkingRoute(_selectedRestaurant!),
                  ),
                ),
              ),
              const SizedBox(width: 8),

              // Nút phụ 1: Gọi quán (Nút vuông bo tròn 44x44, icon điện thoại)
              Tooltip(
                message: tr('call_restaurant'),
                child: Material(
                  color: Colors.transparent,
                  child: InkWell(
                    onTap: () {
                      final phone = DisplayFormat.phone(_selectedRestaurant!.phone);
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text('${tr('contact_phone')}$phone'),
                          duration: const Duration(seconds: 2),
                        ),
                      );
                    },
                    borderRadius: BorderRadius.circular(14),
                    child: Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: const Color(0xFFF1F5F9),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: const Color(0xFFE2E8F0)),
                      ),
                      child: const Center(
                        child: Icon(Icons.phone_rounded, color: Color(0xFF0F766E), size: 19),
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 8),

              // Nút phụ 2: Thực đơn & Chi tiết (Nút vuông bo tròn 44x44, icon menu)
              Tooltip(
                message: tr('view_details'),
                child: Material(
                  color: Colors.transparent,
                  child: InkWell(
                    onTap: () => _showMenuBottomSheet(_selectedRestaurant!),
                    borderRadius: BorderRadius.circular(14),
                    child: Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: const Color(0xFFE6F4F1),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: const Color(0xFFCCECE6)),
                      ),
                      child: Stack(
                        alignment: Alignment.center,
                        children: [
                          const Icon(Icons.restaurant_menu_rounded, color: Color(0xFF0F766E), size: 19),
                          const Opacity(
                            opacity: 0,
                            child: Text('Thực đơn', style: TextStyle(fontSize: 1)),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),

          // ----------------------------------------------------
          // 5. EXPANDED VIEW: Chỉ thấy khi vuốt lên (Ảnh, giá, địa chỉ, quán lân cận)
          // ----------------------------------------------------
          const SizedBox(height: 14),

          // Banner Ảnh Quán
          ClipRRect(
            borderRadius: BorderRadius.circular(14),
            child: Stack(
              children: [
                _buildSafeImage(
                  width: double.infinity,
                  height: 120,
                  imageUrl: _selectedRestaurant!.imageUrl,
                ),
                Positioned(
                  bottom: 8,
                  left: 8,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: Colors.black.withOpacity(0.55),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.camera_alt_outlined, color: Colors.white, size: 12),
                        const SizedBox(width: 4),
                        Text(tr('delicious_places'), style: GoogleFonts.nunito(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700)),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),

          // Địa chỉ quán & giá
          if (_selectedRestaurant!.address != null && _selectedRestaurant!.address!.isNotEmpty) ...[
            Row(
              children: [
                const Icon(Icons.location_on_outlined, size: 14, color: Color(0xFF64748B)),
                const SizedBox(width: 4),
                Expanded(
                  child: Text(
                    _selectedRestaurant!.address!,
                    style: GoogleFonts.nunito(
                      fontSize: 12,
                      color: const Color(0xFF64748B),
                      fontWeight: FontWeight.w500,
                    ),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
          ],

          // Danh sách quán lân cận
          _buildNearbyRestaurantsSection(),
        ],
      ),
    );
  }

  Widget _buildNearbyRestaurantsSection() {
    final all = _allRestaurants.isNotEmpty ? _allRestaurants : _nearbyRestaurants;
    final others = all.where((r) => r.id != _selectedRestaurant?.id).toList();

    if (_selectedRestaurant != null) {
      others.sort((a, b) {
        final da = _calculateDistanceKm(_selectedRestaurant!.latitude, _selectedRestaurant!.longitude, a.latitude, a.longitude);
        final db = _calculateDistanceKm(_selectedRestaurant!.latitude, _selectedRestaurant!.longitude, b.latitude, b.longitude);
        return da.compareTo(db);
      });
    }

    final topNearby = others.take(8).toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Divider(color: Color(0xFFE2E8F0), height: 1),
        const SizedBox(height: 14),
        Row(
          children: [
            const Icon(Icons.near_me_outlined, size: 18, color: Color(0xFF0F766E)),
            const SizedBox(width: 6),
            Text(
              tr('nearby_places_label'),
              style: GoogleFonts.nunito(
                fontSize: 15,
                fontWeight: FontWeight.w800,
                color: const Color(0xFF1E293B),
              ),
            ),
            const SizedBox(width: 6),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
              decoration: BoxDecoration(
                color: const Color(0xFFE0F2FE),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Text(
                '${topNearby.length}',
                style: GoogleFonts.nunito(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w800,
                  color: const Color(0xFF0369A1),
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        ListView.separated(
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          itemCount: topNearby.length,
          separatorBuilder: (_, __) => const SizedBox(height: 10),
          itemBuilder: (context, index) {
            final r = topNearby[index];
            final distKm = _calculateDistanceKm(
              _selectedRestaurant!.latitude,
              _selectedRestaurant!.longitude,
              r.latitude,
              r.longitude,
            );
            final distStr = distKm < 1 ? '${(distKm * 1000).round()}m' : '${distKm.toStringAsFixed(1)}km';
            final style = getCuisineStyle(r.name, r.description);

            return InkWell(
              onTap: () {
                setState(() {
                  _selectedRestaurant = r;
                  _sheetSize = 0.28;
                });
                _mapController.move(LatLng(r.latitude, r.longitude), 16.0);
                if (_draggableSheetController.isAttached) {
                  _draggableSheetController.animateTo(
                    0.28,
                    duration: const Duration(milliseconds: 200),
                    curve: Curves.easeOut,
                  );
                }
              },
              borderRadius: BorderRadius.circular(12),
              child: Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFFE2E8F0)),
                ),
                child: Row(
                  children: [
                    Container(
                      width: 40,
                      height: 40,
                      decoration: BoxDecoration(
                        color: style.color.withOpacity(0.15),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(style.icon, size: 20, color: style.color),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            r.name,
                            style: GoogleFonts.nunito(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w700,
                              color: const Color(0xFF1E293B),
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 2),
                          Row(
                            children: [
                              const Icon(Icons.star, size: 13, color: Color(0xFFF59E0B)),
                              const SizedBox(width: 3),
                              Text(
                                r.rating != null && r.rating! > 0 ? r.rating!.toStringAsFixed(1) : '4.5',
                                style: GoogleFonts.nunito(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFF475569),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Text(
                                trArgs('distance_away_prefix', {'dist': distStr}),
                                style: GoogleFonts.nunito(
                                  fontSize: 11.5,
                                  color: const Color(0xFF64748B),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right, size: 18, color: Color(0xFF94A3B8)),
                  ],
                ),
              ),
            );
          },
        ),
      ],
    );
  }

  void _showReportClosureDialog(Restaurant r) {
    showDialog(
      context: context,
      builder: (ctx) {
        return AlertDialog(
          backgroundColor: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          contentPadding: const EdgeInsets.fromLTRB(20, 20, 20, 16),
          title: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: const BoxDecoration(
                  color: Color(0xFFFFF1F2),
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.storefront_outlined, color: Color(0xFFE11D48), size: 20),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  tr('report_closed_title'),
                  style: GoogleFonts.nunito(
                    fontSize: 16.5,
                    fontWeight: FontWeight.w800,
                    color: const Color(0xFF1E293B),
                  ),
                ),
              ),
            ],
          ),
          content: Text(
            trArgs('report_closed_confirm_msg', {'name': r.name}),
            style: GoogleFonts.nunito(
              fontSize: 13.5,
              color: const Color(0xFF475569),
              height: 1.45,
            ),
          ),
          actionsPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(
                tr('report_btn_cancel'),
                style: GoogleFonts.nunito(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: const Color(0xFF64748B),
                ),
              ),
            ),
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: const Color(0xFFE11D48),
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              ),
              onPressed: () {
                Navigator.pop(ctx);
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Row(
                      children: [
                        const Icon(Icons.check_circle_outline, color: Colors.white, size: 20),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            tr('report_closed_success'),
                            style: GoogleFonts.nunito(fontWeight: FontWeight.w600),
                          ),
                        ),
                      ],
                    ),
                    backgroundColor: const Color(0xFF0F766E),
                    duration: const Duration(seconds: 3),
                    behavior: SnackBarBehavior.floating,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                );
              },
              child: Text(
                tr('report_closed_submit'),
                style: GoogleFonts.nunito(
                  fontSize: 13,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ],
        );
      },
    );
  }

  Future<void> _toggleSaveRestaurant(Restaurant restaurant) async {
    if (widget.currentUser == null) {
      showDialog(
        context: context,
        builder: (ctx) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: Row(
            children: [
              const Icon(Icons.lock_outline_rounded, color: kPrimaryGreen),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  tr('login_required'),
                  style: GoogleFonts.nunito(fontWeight: FontWeight.bold, fontSize: 18),
                ),
              ),
            ],
          ),
          content: Text(
            tr('login_required_desc'),
            style: GoogleFonts.nunito(fontSize: 14, height: 1.4),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(tr('maybe_later'), style: GoogleFonts.nunito(color: Colors.grey)),
            ),
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: kPrimaryGreen,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
              onPressed: () {
                Navigator.pop(ctx);
                widget.onRequireLogin();
              },
              child: Text(tr('btn_login_now'), style: GoogleFonts.nunito(fontWeight: FontWeight.w700)),
            ),
          ],
        ),
      );
      return;
    }

    final isAdded = await FavoriteRestaurantsService().toggleFavorite(widget.currentUser!.id, restaurant);
    if (!mounted) return;
    setState(() {
      if (isAdded) {
        _savedRestaurantIds.add(restaurant.id);
      } else {
        _savedRestaurantIds.remove(restaurant.id);
      }
    });

    final msg = isAdded ? tr('saved_restaurant_fav') : tr('removed_place_fav');

    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text(msg),
          duration: const Duration(seconds: 1),
        ),
      );
  }

  Future<void> _loadFavoriteRestaurants() async {
    if (widget.currentUser != null) {
      final list = await FavoriteRestaurantsService().getFavorites(widget.currentUser!.id);
      if (mounted) {
        setState(() {
          _savedRestaurantIds.clear();
          _savedRestaurantIds.addAll(list.map((r) => r.id));
        });
      }
    }
  }

  void _showMarkerLegendBottomSheet(BuildContext context) {
    final legends = [
      {'label': DisplayFormat.categoryLabel('Phở, Bún & Món nước'), 'icon': Icons.ramen_dining, 'color': const Color(0xFFE65100)},
      {'label': DisplayFormat.categoryLabel('Cơm & Xôi'), 'icon': Icons.rice_bowl, 'color': const Color(0xFFEF6C00)},
      {'label': DisplayFormat.categoryLabel('Lẩu & Nướng'), 'icon': Icons.outdoor_grill, 'color': const Color(0xFFD32F2F)},
      {'label': DisplayFormat.categoryLabel('Bánh truyền thống & Món cuốn'), 'icon': Icons.lunch_dining, 'color': const Color(0xFFF57C00)},
      {'label': DisplayFormat.categoryLabel('Ốc & Quán lai rai'), 'icon': Icons.sports_bar, 'color': const Color(0xFF0097A7)},
      {'label': DisplayFormat.categoryLabel('Ẩm thực Chay & Thực dưỡng'), 'icon': Icons.eco, 'color': const Color(0xFF1E8E3E)},
      {'label': DisplayFormat.categoryLabel('Chè & Tráng miệng'), 'icon': Icons.icecream, 'color': const Color(0xFFD81B60)},
      {'label': DisplayFormat.categoryLabel('Cà phê & Thức uống giải khát'), 'icon': Icons.local_cafe, 'color': const Color(0xFF795548)},
      {'label': DisplayFormat.categoryLabel('Bánh mì'), 'icon': Icons.bakery_dining, 'color': const Color(0xFFE65100)},
      {'label': DisplayFormat.categoryLabel('Đồ ăn vặt'), 'icon': Icons.fastfood, 'color': const Color(0xFFFA7B17)},
      {'label': tr('legend_sponsor_place'), 'icon': Icons.star, 'color': const Color(0xFFF59E0B), 'isSponsor': true},
      {'label': tr('legend_selected_place'), 'icon': Icons.restaurant, 'color': const Color(0xFFEA4335), 'isPin': true},
    ];

    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.info_outline, color: Color(0xFF0F766E), size: 22),
                        const SizedBox(width: 8),
                        Text(
                          tr('legend_modal_title'),
                          style: GoogleFonts.nunito(
                            fontSize: 16.5,
                            fontWeight: FontWeight.w800,
                            color: const Color(0xFF1E293B),
                          ),
                        ),
                      ],
                    ),
                    IconButton(
                      icon: const Icon(Icons.close_rounded, size: 20, color: Color(0xFF64748B)),
                      onPressed: () => Navigator.pop(ctx),
                      padding: EdgeInsets.zero,
                      constraints: const BoxConstraints(),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Flexible(
                  child: ListView.separated(
                    shrinkWrap: true,
                    itemCount: legends.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 8),
                    itemBuilder: (context, i) {
                      final item = legends[i];
                      final color = item['color'] as Color;
                      final icon = item['icon'] as IconData;
                      final label = item['label'] as String;
                      final isSponsor = item['isSponsor'] == true;
                      final isPin = item['isPin'] == true;

                      return Row(
                        children: [
                          GoogleMapsPinWidget(
                            pinColor: color,
                            icon: icon,
                            isSelected: isPin,
                            isSponsor: isSponsor,
                            width: isPin ? 28 : 24,
                            height: isPin ? 35 : 30,
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Text(
                              label,
                              style: GoogleFonts.nunito(
                                fontSize: 13.5,
                                fontWeight: FontWeight.w600,
                                color: const Color(0xFF334155),
                              ),
                            ),
                          ),
                        ],
                      );
                    },
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildFilterChipItem({
    required String label,
    IconData? icon,
    IconData? trailingIcon,
    required bool isSelected,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 7),
        decoration: BoxDecoration(
          color: isSelected ? const Color(0xFF0F766E) : Colors.white,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: isSelected ? const Color(0xFF0F766E) : const Color(0xFFCBD5E1),
            width: isSelected ? 1.5 : 1,
          ),
          boxShadow: [
            BoxShadow(
              color: isSelected ? const Color(0x330F766E) : Colors.black.withOpacity(0.06),
              blurRadius: 4,
              offset: const Offset(0, 1.5),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (icon != null) ...[
              Icon(
                icon,
                size: 15,
                color: isSelected ? Colors.white : const Color(0xFF0F766E),
              ),
              const SizedBox(width: 5),
            ],
            Text(
              label,
              style: GoogleFonts.nunito(
                fontSize: 12.5,
                fontWeight: isSelected ? FontWeight.w800 : FontWeight.w700,
                color: isSelected ? Colors.white : const Color(0xFF334155),
              ),
            ),
            if (trailingIcon != null) ...[
              const SizedBox(width: 3),
              Icon(
                trailingIcon,
                size: 16,
                color: isSelected ? Colors.white : const Color(0xFF64748B),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

typedef GeocodingScreen = MapScreen;
typedef NearbyScreen = MapScreen;

// ==========================================
// TAB 3: MÓN ĂN YÊU THÍCH (FAVOURITES - USER)
// ==========================================
