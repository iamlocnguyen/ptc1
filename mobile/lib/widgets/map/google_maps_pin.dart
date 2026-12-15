import 'package:flutter/material.dart';
import '../app_animations.dart';
import 'cuisine_kind.dart';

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

/// Biểu tượng Material Symbols dạng solid (đổ đặc) chuẩn Google Maps POI cho từng nhóm ẩm thực.
IconData iconForCuisineKind(CuisineKind kind) {
  switch (kind) {
    case CuisineKind.vegetarian:
      return Icons.eco_rounded;
    case CuisineKind.bar:
      return Icons.sports_bar_rounded;
    case CuisineKind.dessert:
      return Icons.icecream_rounded;
    case CuisineKind.traditional:
      return Icons.ramen_dining_rounded;
    case CuisineKind.noodle:
      return Icons.ramen_dining_rounded;
    case CuisineKind.rice:
      return Icons.rice_bowl_rounded;
    case CuisineKind.grill:
      return Icons.outdoor_grill_rounded;
    case CuisineKind.cafe:
      return Icons.local_cafe_rounded;
    case CuisineKind.bakery:
      return Icons.bakery_dining_rounded;
    case CuisineKind.fastFood:
      return Icons.fastfood_rounded;
    case CuisineKind.general:
      return Icons.restaurant_rounded;
  }
}

/// Phân loại phong cách ẩm thực từ tên và mô tả quán (nguồn sự thật duy nhất từ [CuisineKind]).
CuisineStyle getCuisineStyle(String? name, String? description) {
  final kind = resolveCuisineKind(name, description);
  final spec = kCuisineSpecs[kind]!;
  return CuisineStyle(
    kind: kind,
    icon: iconForCuisineKind(kind),
    color: spec.color,
    label: spec.label,
  );
}

/// Custom painter vẽ Marker hình hạt nước chuẩn Google Maps POI:
/// nền màu đặc sắc nét, viền trắng nổi bật trên cả nền Đường phố & Vệ tinh, và bóng tiếp đất 2 tầng mềm.
class GoogleMapsPinPainter extends CustomPainter {
  final Color pinColor;
  final Color borderColor;
  final double borderWidth;
  final bool hasShadow;
  final bool isSelected;

  const GoogleMapsPinPainter({
    required this.pinColor,
    this.borderColor = Colors.white,
    this.borderWidth = 1.9,
    this.hasShadow = true,
    this.isSelected = false,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty || size.width <= 0 || size.height <= 0) return;

    final w = size.width;
    final h = size.height;
    final r = w / 2;

    if (isSelected) {
      final haloFill = Paint()
        ..color = pinColor.withValues(alpha: 0.18)
        ..style = PaintingStyle.fill;
      canvas.drawCircle(Offset(r, r), r * 1.38, haloFill);

      final haloRing = Paint()
        ..color = pinColor.withValues(alpha: 0.42)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.4;
      canvas.drawCircle(Offset(r, r), r * 1.38, haloRing);
    }

    if (hasShadow) {
      // Đổ bóng chạm đất 2 tầng chuẩn Google Maps (không dùng MaskFilter.blur để giữ 60 FPS)
      final outerShadow = Paint()
        ..color = Color(isSelected ? 0x26000000 : 0x1A000000)
        ..style = PaintingStyle.fill;
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(r, h + 1.0),
          width: w * (isSelected ? 0.68 : 0.56),
          height: isSelected ? 4.4 : 3.6,
        ),
        outerShadow,
      );

      final coreShadow = Paint()
        ..color = Color(isSelected ? 0x3D000000 : 0x2E000000)
        ..style = PaintingStyle.fill;
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(r, h + 0.7),
          width: w * (isSelected ? 0.40 : 0.34),
          height: 2.2,
        ),
        coreShadow,
      );
    }

    // Hình giọt nước Google Maps chuẩn: đầu tròn đầy đặn, đuôi thuôn gọn về đúng điểm neo (r, h)
    final path = Path()
      ..moveTo(r, h)
      ..cubicTo(
        r * 0.30,
        h * 0.66,
        0,
        r * 1.38,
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
        r * 1.38,
        w - r * 0.30,
        h * 0.66,
        r,
        h,
      )
      ..close();

    // Nền màu đặc chuẩn Google Maps với độ chuyển sắc rất nhẹ tạo độ sắc nét
    final topTint = Color.lerp(pinColor, Colors.white, isSelected ? 0.08 : 0.05)!;
    final bottomTint = Color.lerp(pinColor, Colors.black, 0.10)!;
    final fillPaint = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [topTint, pinColor, bottomTint],
        stops: const [0.0, 0.62, 1.0],
      ).createShader(Rect.fromLTWH(0, 0, w, h))
      ..style = PaintingStyle.fill;
    canvas.drawPath(path, fillPaint);

    // Viền trắng sắc nét tách pin khỏi cả nền bản đồ đường phố lẫn ảnh vệ tinh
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

/// Widget pin bản đồ chuẩn Google Maps POI:
/// nền màu đặc + icon trắng đổ đặc (solid Material Symbols) + viền trắng sắc nét.
class GoogleMapsPinWidget extends StatelessWidget {
  final Color pinColor;
  final CuisineKind kind;
  final IconData? icon;
  final bool isSelected;
  final bool isSponsor;
  final bool isOpen;
  final double width;
  final double height;

  static const Color kSelectedPinColor = Color(0xFFEA4335);
  static const Color kSponsorPinColor = Color(0xFFF9AB00);
  static const Color kClosedPinColor = Color(0xFF94A3B8);

  const GoogleMapsPinWidget({
    super.key,
    required this.pinColor,
    this.kind = CuisineKind.general,
    this.icon,
    this.isSelected = false,
    this.isSponsor = false,
    this.isOpen = true,
    this.width = 28,
    this.height = 35,
  });

  @override
  Widget build(BuildContext context) {
    final headDiameter = width;
    final effectivePinColor = isSelected
        ? kSelectedPinColor
        : (!isOpen
            ? kClosedPinColor
            : (isSponsor ? kSponsorPinColor : pinColor));
    final effectiveIcon = icon ?? iconForCuisineKind(kind);
    final iconSize = (headDiameter * (isSelected ? 0.56 : 0.54)).clamp(11.0, 24.0);

    final pin = SizedBox(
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
              borderWidth: isSelected ? 2.4 : 1.9,
              hasShadow: true,
              isSelected: isSelected,
            ),
          ),
          // Icon trắng đổ đặc (solid) đặt trực tiếp giữa đầu pin chuẩn Google Maps POI
          Positioned(
            top: (headDiameter - iconSize) / 2,
            child: Icon(
              effectiveIcon,
              size: iconSize,
              color: Colors.white,
            ),
          ),
          // Huy hiệu sao tài trợ gọn ở góc trên phải (giữ độc lập, không che icon chính kể cả khi chọn)
          if (isSponsor)
            Positioned(
              top: -2.5,
              right: -2.5,
              child: Container(
                padding: const EdgeInsets.all(2.0),
                decoration: BoxDecoration(
                  color: kSponsorPinColor,
                  shape: BoxShape.circle,
                  border: Border.all(color: Colors.white, width: 1.4),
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

    return RepaintBoundary(
      child: AnimatedScale(
        scale: isSelected ? 1.12 : 1.0,
        alignment: Alignment.bottomCenter,
        duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 220)),
        curve: Curves.easeOutBack,
        child: pin,
      ),
    );
  }
}
