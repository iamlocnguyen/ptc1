import 'package:flutter/material.dart';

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
      // Đổ bóng hạt nước trên mặt đường
      final shadowPaint = Paint()
        ..color = const Color(0x28000000)
        ..style = PaintingStyle.fill;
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
