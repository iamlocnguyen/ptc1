import 'package:flutter/material.dart';
import 'cuisine_glyphs.dart';
import 'cuisine_kind.dart';

export 'cuisine_glyphs.dart';
export 'cuisine_kind.dart';

class CuisineStyle {
  final CuisineKind kind;
  final IconData icon;
  final Color color;
  final String label;

  const CuisineStyle({
    required this.kind,
    required this.icon,
    required this.color,
    required this.label,
  });
}

IconData _legacyFallbackIconFor(CuisineKind kind) {
  switch (kind) {
    case CuisineKind.vegetarian:
      return Icons.eco;
    case CuisineKind.bar:
      return Icons.sports_bar;
    case CuisineKind.dessert:
      return Icons.icecream;
    case CuisineKind.traditional:
      return Icons.lunch_dining;
    case CuisineKind.noodle:
      return Icons.ramen_dining;
    case CuisineKind.rice:
      return Icons.rice_bowl;
    case CuisineKind.grill:
      return Icons.outdoor_grill;
    case CuisineKind.cafe:
      return Icons.local_cafe;
    case CuisineKind.bakery:
      return Icons.bakery_dining;
    case CuisineKind.fastFood:
      return Icons.fastfood;
    case CuisineKind.general:
      return Icons.restaurant;
  }
}

/// Phân loại phong cách ẩm thực từ tên và mô tả quán (nguồn sự thật duy nhất từ [CuisineKind]).
CuisineStyle getCuisineStyle(String? name, String? description) {
  final kind = resolveCuisineKind(name, description);
  final spec = kCuisineSpecs[kind]!;
  return CuisineStyle(
    kind: kind,
    icon: _legacyFallbackIconFor(kind),
    color: spec.color,
    label: spec.label,
  );
}

/// Custom painter vẽ Marker hình hạt nước hiện đại, viền sắc nét và đổ bóng nhẹ.
class GoogleMapsPinPainter extends CustomPainter {
  final Color pinColor;
  final Color borderColor;
  final double borderWidth;
  final bool hasShadow;
  final bool isSelected;

  const GoogleMapsPinPainter({
    required this.pinColor,
    this.borderColor = Colors.white,
    this.borderWidth = 1.6,
    this.hasShadow = true,
    this.isSelected = false,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty || size.width <= 0 || size.height <= 0) return;

    final w = size.width;
    final h = size.height;
    final r = w / 2;

    if (hasShadow) {
      // Đổ bóng hạt nước mềm trên mặt đường (không dùng MaskFilter.blur để giữ 60 FPS)
      final outerShadow = Paint()
        ..color = const Color(0x18000000)
        ..style = PaintingStyle.fill;
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(r, h + 1.0),
          width: w * 0.62,
          height: 4.0,
        ),
        outerShadow,
      );

      final coreShadow = Paint()
        ..color = const Color(0x2E000000)
        ..style = PaintingStyle.fill;
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(r, h + 0.8),
          width: w * 0.38,
          height: 2.2,
        ),
        coreShadow,
      );
    }

    // Đường cong hạt nước ghim bản đồ cân đối
    final path = Path()
      ..moveTo(r, h)
      ..cubicTo(
        r * 0.24,
        h * 0.62,
        0,
        r * 1.32,
        0,
        r,
      )
      ..arcToPoint(
        Offset(w, r),
        radius: Radius.circular(r),
        clockwise: true,
      )
      ..cubicTo(
        w,
        r * 1.32,
        w - r * 0.24,
        h * 0.62,
        r,
        h,
      )
      ..close();

    // Đổ màu pin với chuyển sắc nhẹ tạo chiều sâu tinh tế
    final topHighlight = Color.lerp(pinColor, Colors.white, isSelected ? 0.14 : 0.10)!;
    final bottomShade = Color.lerp(pinColor, Colors.black, 0.12)!;
    final fillPaint = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [topHighlight, pinColor, bottomShade],
        stops: const [0.0, 0.55, 1.0],
      ).createShader(Rect.fromLTWH(0, 0, w, h))
      ..style = PaintingStyle.fill;
    canvas.drawPath(path, fillPaint);

    // Viền trắng sắc nét
    if (borderWidth > 0) {
      final borderPaint = Paint()
        ..color = borderColor
        ..style = PaintingStyle.stroke
        ..strokeWidth = borderWidth
        ..strokeJoin = StrokeJoin.round;
      canvas.drawPath(path, borderPaint);
    }
  }

  @override
  bool shouldRepaint(covariant GoogleMapsPinPainter oldDelegate) =>
      oldDelegate.pinColor != pinColor ||
      oldDelegate.borderColor != borderColor ||
      oldDelegate.borderWidth != borderWidth ||
      oldDelegate.hasShadow != hasShadow ||
      oldDelegate.isSelected != isSelected;
}

/// Widget pin bản đồ tích hợp biểu tượng vector ẩm thực tinh tế và badge tài trợ / chọn quán.
class GoogleMapsPinWidget extends StatelessWidget {
  final Color pinColor;
  final CuisineKind kind;
  final IconData? icon;
  final bool isSelected;
  final bool isSponsor;
  final double width;
  final double height;

  static const Color kSelectedPinColor = Color(0xFFB83232);
  static const Color kSponsorPinColor = Color(0xFFB8893A);

  const GoogleMapsPinWidget({
    super.key,
    required this.pinColor,
    this.kind = CuisineKind.general,
    this.icon,
    this.isSelected = false,
    this.isSponsor = false,
    this.width = 28,
    this.height = 35,
  });

  @override
  Widget build(BuildContext context) {
    final headDiameter = width;
    final effectivePinColor = isSelected
        ? kSelectedPinColor
        : (isSponsor ? kSponsorPinColor : pinColor);
    final glyphSize = isSelected ? width * 0.44 : width * 0.50;
    final innerCircleSize = width * 0.72;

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
              borderWidth: isSelected ? 2.0 : 1.5,
              hasShadow: true,
              isSelected: isSelected,
            ),
          ),
          // Biểu tượng vector bên trong đầu ghim
          Positioned(
            top: (headDiameter - (isSelected ? innerCircleSize : glyphSize)) / 2,
            child: isSelected
                ? Container(
                    width: innerCircleSize,
                    height: innerCircleSize,
                    decoration: const BoxDecoration(
                      color: Colors.white,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: Color(0x22000000),
                          blurRadius: 1.5,
                          offset: Offset(0, 0.5),
                        ),
                      ],
                    ),
                    child: Center(
                      child: CuisineGlyph(
                        kind: kind,
                        size: glyphSize,
                        color: kSelectedPinColor,
                        strokeWidth: 2.1,
                      ),
                    ),
                  )
                : CuisineGlyph(
                    kind: kind,
                    size: glyphSize,
                    color: Colors.white,
                    strokeWidth: 2.0,
                  ),
          ),
          // Ngôi sao tài trợ nổi bật ở góc trên phải
          if (isSponsor && !isSelected)
            Positioned(
              top: -2,
              right: -2,
              child: Container(
                padding: const EdgeInsets.all(2.0),
                decoration: BoxDecoration(
                  color: kSponsorPinColor,
                  shape: BoxShape.circle,
                  border: Border.all(color: Colors.white, width: 1.3),
                  boxShadow: const [
                    BoxShadow(color: Color(0x33000000), blurRadius: 2),
                  ],
                ),
                child: const Icon(
                  Icons.star_rounded,
                  size: 8.5,
                  color: Colors.white,
                ),
              ),
            ),
        ],
      ),
    );
  }
}
