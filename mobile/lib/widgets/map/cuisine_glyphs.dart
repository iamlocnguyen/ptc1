import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'cuisine_kind.dart';

class GlyphPaths {
  final Path stroke;
  final Path fill;

  const GlyphPaths({required this.stroke, required this.fill});
}

/// Kho lưu trữ 11 biểu tượng ẩm thực vector tinh gọn trên hệ tọa độ `24x24`.
/// Toàn bộ [Path] được dựng tĩnh một lần và tái sử dụng khi paint để giữ 60 FPS.
class CuisineGlyphs {
  CuisineGlyphs._();

  static final Map<CuisineKind, GlyphPaths> _cache = <CuisineKind, GlyphPaths>{};

  static GlyphPaths of(CuisineKind kind) {
    return _cache.putIfAbsent(kind, () => _build(kind));
  }

  static GlyphPaths _build(CuisineKind kind) {
    switch (kind) {
      case CuisineKind.vegetarian:
        // Chiếc lá thanh thoát + gân lá giữa
        final stroke = Path()
          ..moveTo(5.5, 19.0)
          ..quadraticBezierTo(4.5, 8.0, 12.5, 5.0)
          ..quadraticBezierTo(19.8, 4.5, 19.2, 12.2)
          ..quadraticBezierTo(18.5, 18.2, 11.2, 18.8)
          ..quadraticBezierTo(7.8, 19.0, 5.5, 19.0)
          ..close()
          ..moveTo(4.5, 20.0)
          ..quadraticBezierTo(10.0, 14.2, 15.8, 9.2);
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.cafe:
        // Ly cà phê + quai + 2 làn hương
        final stroke = Path()
          ..moveTo(5.0, 10.2)
          ..lineTo(15.2, 10.2)
          ..lineTo(14.3, 17.5)
          ..quadraticBezierTo(14.0, 19.4, 12.2, 19.4)
          ..lineTo(8.0, 19.4)
          ..quadraticBezierTo(6.2, 19.4, 5.9, 17.5)
          ..close()
          ..moveTo(15.2, 11.6)
          ..quadraticBezierTo(19.0, 11.6, 19.0, 14.3)
          ..quadraticBezierTo(19.0, 16.8, 14.6, 16.8)
          ..moveTo(7.8, 7.2)
          ..quadraticBezierTo(7.0, 5.8, 8.0, 4.4)
          ..moveTo(11.6, 7.2)
          ..quadraticBezierTo(10.8, 5.8, 11.8, 4.4);
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.bar:
        // Ly bia / đồ uống lai rai có bọt và quai
        final stroke = Path()
          ..moveTo(6.0, 8.5)
          ..lineTo(15.5, 8.5)
          ..lineTo(14.8, 18.8)
          ..quadraticBezierTo(14.6, 20.0, 13.4, 20.0)
          ..lineTo(8.1, 20.0)
          ..quadraticBezierTo(6.9, 20.0, 6.7, 18.8)
          ..close()
          ..moveTo(15.4, 10.8)
          ..lineTo(18.2, 10.8)
          ..quadraticBezierTo(19.2, 10.8, 19.2, 12.0)
          ..lineTo(19.2, 15.2)
          ..quadraticBezierTo(19.2, 16.4, 18.0, 16.4)
          ..lineTo(15.0, 16.4)
          ..moveTo(5.6, 8.5)
          ..quadraticBezierTo(5.8, 5.4, 8.5, 5.4)
          ..quadraticBezierTo(10.8, 4.0, 13.2, 5.4)
          ..quadraticBezierTo(15.9, 5.4, 15.9, 8.5)
          ..moveTo(9.2, 11.5)
          ..lineTo(9.2, 16.8)
          ..moveTo(12.2, 11.5)
          ..lineTo(12.2, 16.8);
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.dessert:
        // Cốc chè / kem 2 tầng + thìa nhỏ
        final stroke = Path()
          ..moveTo(6.0, 11.5)
          ..lineTo(18.0, 11.5)
          ..lineTo(16.2, 18.2)
          ..quadraticBezierTo(15.8, 19.4, 14.5, 19.4)
          ..lineTo(9.5, 19.4)
          ..quadraticBezierTo(8.2, 19.4, 7.8, 18.2)
          ..close()
          ..moveTo(8.6, 21.0)
          ..lineTo(15.4, 21.0)
          ..moveTo(12.0, 19.4)
          ..lineTo(12.0, 21.0)
          ..moveTo(7.2, 11.5)
          ..arcToPoint(const Offset(16.8, 11.5), radius: const Radius.circular(4.8), clockwise: true)
          ..moveTo(15.4, 7.8)
          ..lineTo(18.4, 4.4);
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.bakery:
        // Ổ bánh mì giòn với 3 đường rạch chéo
        final stroke = Path()
          ..moveTo(4.2, 15.6)
          ..quadraticBezierTo(3.8, 10.6, 8.5, 8.0)
          ..quadraticBezierTo(14.5, 5.2, 19.4, 8.6)
          ..quadraticBezierTo(20.8, 12.8, 16.4, 16.0)
          ..quadraticBezierTo(10.5, 19.2, 4.2, 15.6)
          ..close()
          ..moveTo(8.4, 9.8)
          ..lineTo(10.2, 13.0)
          ..moveTo(11.6, 8.6)
          ..lineTo(13.4, 11.8)
          ..moveTo(14.8, 8.2)
          ..lineTo(16.2, 10.8);
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.grill:
        // Ngọn lửa nướng & vỉ than
        final stroke = Path()
          ..moveTo(12.2, 3.8)
          ..quadraticBezierTo(17.8, 8.4, 17.6, 13.2)
          ..quadraticBezierTo(17.4, 17.8, 12.0, 18.2)
          ..quadraticBezierTo(6.6, 17.8, 6.4, 13.2)
          ..quadraticBezierTo(6.4, 9.8, 9.2, 7.6)
          ..quadraticBezierTo(9.4, 10.2, 11.0, 10.8)
          ..quadraticBezierTo(10.6, 6.8, 12.2, 3.8)
          ..close()
          ..moveTo(6.0, 20.6)
          ..lineTo(18.0, 20.6);
        final fill = Path()
          ..moveTo(12.0, 11.8)
          ..quadraticBezierTo(14.2, 13.8, 14.0, 15.5)
          ..quadraticBezierTo(13.8, 17.0, 12.0, 17.0)
          ..quadraticBezierTo(10.2, 17.0, 10.0, 15.5)
          ..quadraticBezierTo(9.8, 13.8, 12.0, 11.8)
          ..close();
        return GlyphPaths(stroke: stroke, fill: fill);

      case CuisineKind.traditional:
        // Đĩa bánh cuốn / món cuốn truyền thống
        final stroke = Path()
          ..addOval(const Rect.fromLTRB(4.0, 8.2, 20.0, 18.6))
          ..moveTo(7.4, 12.4)
          ..lineTo(14.8, 10.6)
          ..moveTo(8.6, 15.4)
          ..lineTo(16.4, 13.4);
        final fill = Path()
          ..addOval(Rect.fromCircle(center: const Offset(16.6, 10.4), radius: 1.2));
        return GlyphPaths(stroke: stroke, fill: fill);

      case CuisineKind.noodle:
        // Tô phở/bún + đôi đũa gác chéo
        final stroke = Path()
          ..moveTo(4.0, 12.2)
          ..lineTo(20.0, 12.2)
          ..quadraticBezierTo(19.4, 19.2, 12.0, 19.2)
          ..quadraticBezierTo(4.6, 19.2, 4.0, 12.2)
          ..close()
          ..moveTo(8.4, 21.0)
          ..lineTo(15.6, 21.0)
          ..moveTo(6.0, 5.2)
          ..lineTo(18.4, 9.6)
          ..moveTo(6.4, 8.4)
          ..lineTo(18.4, 11.2);
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.rice:
        // Bát cơm đầy đặn với đường viền miệng bát
        final stroke = Path()
          ..moveTo(4.0, 12.4)
          ..lineTo(20.0, 12.4)
          ..quadraticBezierTo(19.4, 19.0, 12.0, 19.0)
          ..quadraticBezierTo(4.6, 19.0, 4.0, 12.4)
          ..close()
          ..moveTo(8.5, 20.8)
          ..lineTo(15.5, 20.8)
          ..moveTo(6.0, 12.4)
          ..arcToPoint(const Offset(18.0, 12.4), radius: const Radius.circular(6.2), clockwise: true);
        final fill = Path()
          ..addArc(const Rect.fromLTRB(6.6, 6.8, 17.4, 17.2), math.pi, math.pi);
        return GlyphPaths(stroke: stroke, fill: fill);

      case CuisineKind.fastFood:
        // Burger 2 lớp tối giản sắc nét
        final stroke = Path()
          ..moveTo(5.0, 10.8)
          ..quadraticBezierTo(5.4, 5.4, 12.0, 5.4)
          ..quadraticBezierTo(18.6, 5.4, 19.0, 10.8)
          ..close()
          ..moveTo(4.5, 13.6)
          ..lineTo(19.5, 13.6)
          ..moveTo(5.4, 16.4)
          ..lineTo(18.6, 16.4)
          ..quadraticBezierTo(18.6, 19.2, 16.0, 19.2)
          ..lineTo(8.0, 19.2)
          ..quadraticBezierTo(5.4, 19.2, 5.4, 16.4)
          ..close();
        return GlyphPaths(stroke: stroke, fill: Path());

      case CuisineKind.general:
        // Bộ dao nĩa tối giản Editorial
        final stroke = Path()
          ..moveTo(7.5, 4.5)
          ..lineTo(7.5, 10.2)
          ..moveTo(5.8, 4.5)
          ..lineTo(5.8, 8.8)
          ..quadraticBezierTo(5.8, 10.8, 7.5, 10.8)
          ..quadraticBezierTo(9.2, 10.8, 9.2, 8.8)
          ..lineTo(9.2, 4.5)
          ..moveTo(7.5, 10.8)
          ..lineTo(7.5, 19.8)
          ..moveTo(16.2, 4.5)
          ..lineTo(16.2, 19.8)
          ..moveTo(16.2, 4.5)
          ..quadraticBezierTo(19.2, 6.2, 19.0, 11.8)
          ..lineTo(16.2, 11.8);
        return GlyphPaths(stroke: stroke, fill: Path());
    }
  }
}

/// CustomPainter vẽ vector glyph [CuisineKind] co giãn chuẩn theo `size`.
class CuisineGlyphPainter extends CustomPainter {
  final CuisineKind kind;
  final Color color;
  final double strokeWidth;

  const CuisineGlyphPainter({
    required this.kind,
    required this.color,
    this.strokeWidth = 1.9,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty || size.width <= 0 || size.height <= 0) return;

    final glyph = CuisineGlyphs.of(kind);
    final scaleX = size.width / 24.0;
    final scaleY = size.height / 24.0;
    final scale = math.min(scaleX, scaleY);

    canvas.save();
    canvas.translate(
      (size.width - 24.0 * scale) / 2.0,
      (size.height - 24.0 * scale) / 2.0,
    );
    canvas.scale(scale, scale);

    if (!glyph.fill.getBounds().isEmpty) {
      final fillPaint = Paint()
        ..color = color.withValues(alpha: 0.28)
        ..style = PaintingStyle.fill;
      canvas.drawPath(glyph.fill, fillPaint);
    }

    final strokePaint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    canvas.drawPath(glyph.stroke, strokePaint);

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant CuisineGlyphPainter oldDelegate) =>
      oldDelegate.kind != kind ||
      oldDelegate.color != color ||
      oldDelegate.strokeWidth != strokeWidth;
}

/// Widget hiển thị biểu tượng ẩm thực vector sắc nét ở mọi kích thước.
class CuisineGlyph extends StatelessWidget {
  final CuisineKind kind;
  final Color color;
  final double size;
  final double strokeWidth;

  const CuisineGlyph({
    super.key,
    required this.kind,
    required this.color,
    this.size = 16.0,
    this.strokeWidth = 1.9,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: CuisineGlyphPainter(
          kind: kind,
          color: color,
          strokeWidth: strokeWidth,
        ),
      ),
    );
  }
}
