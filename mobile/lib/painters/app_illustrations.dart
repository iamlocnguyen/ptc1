import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Bộ họa hình Vector phong cách Anime / Foodie theo đúng bản thiết kế
class NoodleBowlArt extends StatelessWidget {
  final double size;
  const NoodleBowlArt({super.key, this.size = 200});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _NoodleBowlPainter(),
      ),
    );
  }
}

class _NoodleBowlPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Bóng đổ đáy bát
    final shadowPaint = Paint()
      ..color = const Color(0x200E6A69)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 12);
    canvas.drawOval(
      Rect.fromCenter(
        center: Offset(w * 0.5, h * 0.88),
        width: w * 0.75,
        height: h * 0.18,
      ),
      shadowPaint,
    );

    // Thân bát sứ ngoài (màu nâu sẫm ấm)
    final bowlPaint = Paint()
      ..shader = const LinearGradient(
        colors: [Color(0xFF3E2723), Color(0xFF5D4037), Color(0xFF2E1C14)],
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
      ).createShader(Rect.fromLTWH(0, 0, w, h));

    final bowlPath = Path()
      ..moveTo(w * 0.16, h * 0.46)
      ..quadraticBezierTo(w * 0.18, h * 0.82, w * 0.38, h * 0.85)
      ..lineTo(w * 0.62, h * 0.85)
      ..quadraticBezierTo(w * 0.82, h * 0.82, w * 0.84, h * 0.46)
      ..close();
    canvas.drawPath(bowlPath, bowlPaint);

    // Vành miệng bát
    final rimPaint = Paint()
      ..color = const Color(0xFF8D6E63)
      ..style = PaintingStyle.stroke
      ..strokeWidth = w * 0.035;
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.5, h * 0.46), width: w * 0.72, height: h * 0.26),
      rimPaint,
    );

    // Nước dùng thanh ngọt (vàng cam ấm)
    final brothPaint = Paint()
      ..shader = const RadialGradient(
        colors: [Color(0xFFFFB74D), Color(0xFFE65100)],
        radius: 0.8,
      ).createShader(Rect.fromLTWH(w * 0.18, h * 0.36, w * 0.64, h * 0.22));
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.5, h * 0.47), width: w * 0.66, height: h * 0.22),
      brothPaint,
    );

    // Sợi mì / bún vàng sóng sánh
    final noodlePaint = Paint()
      ..color = const Color(0xFFFFF9C4)
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = w * 0.03;

    final noodlePath = Path()
      ..moveTo(w * 0.30, h * 0.50)
      ..cubicTo(w * 0.35, h * 0.42, w * 0.45, h * 0.55, w * 0.52, h * 0.45)
      ..cubicTo(w * 0.58, h * 0.38, w * 0.65, h * 0.52, w * 0.70, h * 0.48);
    canvas.drawPath(noodlePath, noodlePaint);

    final noodlePath2 = Path()
      ..moveTo(w * 0.25, h * 0.46)
      ..cubicTo(w * 0.35, h * 0.54, w * 0.42, h * 0.44, w * 0.50, h * 0.52);
    canvas.drawPath(noodlePath2, noodlePaint);

    // Tôm sú đỏ hồng
    final shrimpPaint = Paint()
      ..shader = const LinearGradient(
        colors: [Color(0xFFFF7043), Color(0xFFD84315)],
      ).createShader(Rect.fromLTWH(w * 0.55, h * 0.40, w * 0.2, h * 0.16))
      ..style = PaintingStyle.fill;
    final shrimpPath = Path()
      ..moveTo(w * 0.56, h * 0.44)
      ..quadraticBezierTo(w * 0.68, h * 0.36, w * 0.72, h * 0.46)
      ..quadraticBezierTo(w * 0.66, h * 0.52, w * 0.58, h * 0.48)
      ..close();
    canvas.drawPath(shrimpPath, shrimpPaint);

    // Lá húng quế / hành lá xanh tươi
    final leafPaint = Paint()..color = const Color(0xFF43A047);
    final leafPath = Path()
      ..moveTo(w * 0.42, h * 0.42)
      ..quadraticBezierTo(w * 0.48, h * 0.34, w * 0.50, h * 0.40)
      ..quadraticBezierTo(w * 0.46, h * 0.46, w * 0.42, h * 0.42);
    canvas.drawPath(leafPath, leafPaint);

    // Lát chanh xanh tươi
    final limePaint = Paint()..color = const Color(0xFF81C784);
    canvas.drawCircle(Offset(w * 0.32, h * 0.42), w * 0.05, limePaint);
    final limeInner = Paint()..color = const Color(0xFFE8F5E9);
    canvas.drawCircle(Offset(w * 0.32, h * 0.42), w * 0.035, limeInner);

    // Làn khói nghi ngút thơm lừng (Anime steam)
    final steamPaint = Paint()
      ..color = const Color(0x66FFFFFF)
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = w * 0.025;

    final steam1 = Path()
      ..moveTo(w * 0.40, h * 0.32)
      ..quadraticBezierTo(w * 0.36, h * 0.24, w * 0.42, h * 0.16)
      ..quadraticBezierTo(w * 0.46, h * 0.10, w * 0.40, h * 0.04);
    canvas.drawPath(steam1, steamPaint);

    final steam2 = Path()
      ..moveTo(w * 0.55, h * 0.30)
      ..quadraticBezierTo(w * 0.60, h * 0.22, w * 0.54, h * 0.14)
      ..quadraticBezierTo(w * 0.50, h * 0.08, w * 0.56, h * 0.02);
    canvas.drawPath(steam2, steamPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Anime Chef Girl (Đầu bếp vui vẻ cho Weather Card)
class AnimeChefArt extends StatelessWidget {
  final double width;
  final double height;
  const AnimeChefArt({super.key, this.width = 110, this.height = 110});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      height: height,
      child: Image.asset(
        'assets/images/anime_chef.png',
        width: width,
        height: height,
        fit: BoxFit.contain,
        errorBuilder: (_, __, ___) => CustomPaint(
          painter: _AnimeChefPainter(),
        ),
      ),
    );
  }
}

class _AnimeChefPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Nón đầu bếp cao trắng tinh
    final hatPaint = Paint()..color = Colors.white;
    final hatPath = Path()
      ..moveTo(w * 0.35, h * 0.36)
      ..cubicTo(w * 0.20, h * 0.26, w * 0.25, h * 0.05, w * 0.48, h * 0.08)
      ..cubicTo(w * 0.65, h * 0.02, w * 0.80, h * 0.20, w * 0.65, h * 0.36)
      ..close();
    canvas.drawPath(hatPath, hatPaint);

    final hatBand = Paint()..color = const Color(0xFFF1F5F9);
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(w * 0.32, h * 0.33, w * 0.36, h * 0.08),
        const Radius.circular(4),
      ),
      hatBand,
    );

    // Tóc nâu sẫm anime
    final hairPaint = Paint()..color = const Color(0xFF4A3525);
    canvas.drawCircle(Offset(w * 0.5, h * 0.45), w * 0.24, hairPaint);

    // Khuôn mặt trái xoan trắng hồng
    final skinPaint = Paint()..color = const Color(0xFFFFE0BD);
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.5, h * 0.48), width: w * 0.36, height: h * 0.34),
      skinPaint,
    );

    // Tóc mái anime đáng yêu
    final bangsPath = Path()
      ..moveTo(w * 0.33, h * 0.40)
      ..quadraticBezierTo(w * 0.42, h * 0.48, w * 0.50, h * 0.42)
      ..quadraticBezierTo(w * 0.58, h * 0.48, w * 0.67, h * 0.39)
      ..close();
    canvas.drawPath(bangsPath, hairPaint);

    // Đôi mắt to tròn long lanh (Anime Eyes)
    final eyePaint = Paint()..color = const Color(0xFF2D1E12);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.42, h * 0.49), width: w * 0.06, height: h * 0.08), eyePaint);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.58, h * 0.49), width: w * 0.06, height: h * 0.08), eyePaint);
    final eyeSparkle = Paint()..color = Colors.white;
    canvas.drawCircle(Offset(w * 0.41, h * 0.48), w * 0.02, eyeSparkle);
    canvas.drawCircle(Offset(w * 0.57, h * 0.48), w * 0.02, eyeSparkle);

    // Má hồng baby blush
    final blushPaint = Paint()..color = const Color(0x55FF6B8B);
    canvas.drawCircle(Offset(w * 0.37, h * 0.54), w * 0.04, blushPaint);
    canvas.drawCircle(Offset(w * 0.63, h * 0.54), w * 0.04, blushPaint);

    // Nụ cười tươi
    final smilePaint = Paint()
      ..color = const Color(0xFFD81B60)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2
      ..strokeCap = StrokeCap.round;
    final smilePath = Path()
      ..moveTo(w * 0.46, h * 0.55)
      ..quadraticBezierTo(w * 0.50, h * 0.59, w * 0.54, h * 0.55);
    canvas.drawPath(smilePath, smilePaint);

    // Khăn quàng cổ đầu bếp đỏ cam
    final scarfPaint = Paint()..color = const Color(0xFFFF5252);
    final scarfPath = Path()
      ..moveTo(w * 0.42, h * 0.64)
      ..lineTo(w * 0.58, h * 0.64)
      ..lineTo(w * 0.50, h * 0.72)
      ..close();
    canvas.drawPath(scarfPath, scarfPaint);

    // Áo đầu bếp trắng
    final coatPaint = Paint()..color = Colors.white;
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(w * 0.30, h * 0.66, w * 0.40, h * 0.34),
        const Radius.circular(8),
      ),
      coatPaint,
    );

    // Đĩa món ăn nóng hổi cầm trên tay
    final platePaint = Paint()..color = const Color(0xFF795548);
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.74, h * 0.72), width: w * 0.42, height: h * 0.20),
      platePaint,
    );
    final foodPaint = Paint()..color = const Color(0xFFFF9800);
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.74, h * 0.70), width: w * 0.32, height: h * 0.14),
      foodPaint,
    );
    final herbPaint = Paint()..color = const Color(0xFF4CAF50);
    canvas.drawCircle(Offset(w * 0.74, h * 0.68), w * 0.035, herbPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Anime Healthy Foodie Girl (cho Màn Khảo Sát Thể Chất / Dinh Dưỡng Screen 4)
class AnimeHealthyGirlArt extends StatelessWidget {
  final double size;
  const AnimeHealthyGirlArt({super.key, this.size = 140});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _AnimeHealthyGirlPainter(),
      ),
    );
  }
}

class _AnimeHealthyGirlPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Vòng hào quang xanh tươi mát phía sau
    final auraPaint = Paint()
      ..color = const Color(0xFFE8F6F4)
      ..style = PaintingStyle.fill;
    canvas.drawCircle(Offset(w * 0.5, h * 0.5), w * 0.46, auraPaint);

    // Trái tim bay bổng
    final heartPaint = Paint()..color = const Color(0xFFFF6B6B);
    final heartPath = Path()
      ..moveTo(w * 0.22, h * 0.28)
      ..cubicTo(w * 0.18, h * 0.20, w * 0.24, h * 0.16, w * 0.28, h * 0.22)
      ..cubicTo(w * 0.32, h * 0.16, w * 0.38, h * 0.20, w * 0.34, h * 0.28)
      ..lineTo(w * 0.28, h * 0.34)
      ..close();
    canvas.drawPath(heartPath, heartPaint);

    // Tóc nâu hạt dẻ
    final hairPaint = Paint()..color = const Color(0xFF5D4037);
    canvas.drawCircle(Offset(w * 0.5, h * 0.42), w * 0.25, hairPaint);

    // Băng đô xanh mint
    final headband = Paint()
      ..color = const Color(0xFF0E6A69)
      ..style = PaintingStyle.stroke
      ..strokeWidth = w * 0.05;
    canvas.drawArc(
      Rect.fromCenter(center: Offset(w * 0.5, h * 0.40), width: w * 0.46, height: h * 0.42),
      math.pi * 1.1,
      math.pi * 0.8,
      false,
      headband,
    );

    // Khuôn mặt
    final skinPaint = Paint()..color = const Color(0xFFFFE0BD);
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.5, h * 0.46), width: w * 0.34, height: h * 0.32),
      skinPaint,
    );

    // Tóc mái xéo xinh xắn
    final bangsPath = Path()
      ..moveTo(w * 0.34, h * 0.38)
      ..quadraticBezierTo(w * 0.44, h * 0.46, w * 0.54, h * 0.40)
      ..quadraticBezierTo(w * 0.60, h * 0.45, w * 0.66, h * 0.37)
      ..close();
    canvas.drawPath(bangsPath, hairPaint);

    // Mắt híp cười tít mắt vui vẻ (Smiling anime eyes)
    final eyeSmile = Paint()
      ..color = const Color(0xFF3E2723)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.5
      ..strokeCap = StrokeCap.round;
    final leftEye = Path()
      ..moveTo(w * 0.40, h * 0.46)
      ..quadraticBezierTo(w * 0.44, h * 0.42, w * 0.47, h * 0.46);
    final rightEye = Path()
      ..moveTo(w * 0.53, h * 0.46)
      ..quadraticBezierTo(w * 0.56, h * 0.42, w * 0.60, h * 0.46);
    canvas.drawPath(leftEye, eyeSmile);
    canvas.drawPath(rightEye, eyeSmile);

    // Má hồng
    final blush = Paint()..color = const Color(0x66FF4081);
    canvas.drawCircle(Offset(w * 0.38, h * 0.50), w * 0.035, blush);
    canvas.drawCircle(Offset(w * 0.62, h * 0.50), w * 0.035, blush);

    // Miệng cười
    final mouth = Path()
      ..moveTo(w * 0.47, h * 0.52)
      ..quadraticBezierTo(w * 0.50, h * 0.55, w * 0.53, h * 0.52);
    canvas.drawPath(mouth, eyeSmile);

    // Áo thun trắng viền xanh
    final shirtPaint = Paint()..color = Colors.white;
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.34, h * 0.62, w * 0.32, h * 0.32), const Radius.circular(8)),
      shirtPaint,
    );

    // Bát salad xanh tươi ngon
    final bowlPaint = Paint()..color = const Color(0xFFFFB74D);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.50, h * 0.78), width: w * 0.42, height: h * 0.22), bowlPaint);

    final saladGreens = Paint()..color = const Color(0xFF66BB6A);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.50, h * 0.74), width: w * 0.36, height: h * 0.16), saladGreens);

    final tomato = Paint()..color = const Color(0xFFEF5350);
    canvas.drawCircle(Offset(w * 0.44, h * 0.73), w * 0.03, tomato);
    canvas.drawCircle(Offset(w * 0.54, h * 0.72), w * 0.03, tomato);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Anime Eating Boy (cho Màn Khách Vãng Lai Screen 8)
class AnimeEaterArt extends StatelessWidget {
  final double size;
  const AnimeEaterArt({super.key, this.size = 180});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _AnimeEaterPainter(),
      ),
    );
  }
}

class _AnimeEaterPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Hào quang nền thành phố & vị trí
    final bgGlow = Paint()
      ..shader = const RadialGradient(
        colors: [Color(0xFFE0F2FE), Color(0xFFF0FDF4), Colors.transparent],
        stops: [0.3, 0.7, 1.0],
      ).createShader(Rect.fromLTWH(0, 0, w, h));
    canvas.drawCircle(Offset(w * 0.5, h * 0.5), w * 0.48, bgGlow);

    // Ghim bản đồ đỏ nổi bật phía sau
    final pinPaint = Paint()..color = const Color(0xFFFF5252);
    final pinPath = Path()
      ..moveTo(w * 0.80, h * 0.35)
      ..cubicTo(w * 0.72, h * 0.20, w * 0.88, h * 0.20, w * 0.80, h * 0.35)
      ..lineTo(w * 0.80, h * 0.42)
      ..close();
    canvas.drawPath(pinPath, pinPaint);
    canvas.drawCircle(Offset(w * 0.80, h * 0.28), w * 0.04, Paint()..color = Colors.white);

    // Tóc đen tỉa layer cá tính anime
    final hairPaint = Paint()..color = const Color(0xFF263238);
    canvas.drawCircle(Offset(w * 0.48, h * 0.38), w * 0.24, hairPaint);

    // Khuôn mặt
    final skinPaint = Paint()..color = const Color(0xFFFFE0BD);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.48, h * 0.42), width: w * 0.32, height: h * 0.30), skinPaint);

    // Tóc mái nhọn anime
    final hairSpikes = Path()
      ..moveTo(w * 0.32, h * 0.32)
      ..lineTo(w * 0.38, h * 0.40)
      ..lineTo(w * 0.45, h * 0.34)
      ..lineTo(w * 0.52, h * 0.41)
      ..lineTo(w * 0.60, h * 0.34)
      ..lineTo(w * 0.66, h * 0.40)
      ..close();
    canvas.drawPath(hairSpikes, hairPaint);

    // Đôi mắt hạnh phúc thưởng thức đồ ăn ngon (crescent eyes)
    final eyePaint = Paint()
      ..color = const Color(0xFF1E293B)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.5
      ..strokeCap = StrokeCap.round;
    final lEye = Path()..moveTo(w * 0.40, h * 0.42)..quadraticBezierTo(w * 0.44, h * 0.38, w * 0.47, h * 0.42);
    final rEye = Path()..moveTo(w * 0.51, h * 0.42)..quadraticBezierTo(w * 0.54, h * 0.38, w * 0.58, h * 0.42);
    canvas.drawPath(lEye, eyePaint);
    canvas.drawPath(rEye, eyePaint);

    // Má hồng phấn khích
    final blush = Paint()..color = const Color(0x66FF5252);
    canvas.drawCircle(Offset(w * 0.37, h * 0.46), w * 0.035, blush);
    canvas.drawCircle(Offset(w * 0.61, h * 0.46), w * 0.035, blush);

    // Miệng nhai nhồm nhoàm đáng yêu
    final mouth = Path()..moveTo(w * 0.46, h * 0.48)..quadraticBezierTo(w * 0.49, h * 0.52, w * 0.52, h * 0.48);
    canvas.drawPath(mouth, eyePaint);

    // Áo hoodie xanh dương pastel phong cách
    final hoodiePaint = Paint()..color = const Color(0xFF38BDF8);
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.28, h * 0.58, w * 0.44, h * 0.38), const Radius.circular(12)),
      hoodiePaint,
    );

    // Bát ăn ngon lành trên tay
    final bowl = Paint()..color = const Color(0xFF475569);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.48, h * 0.74), width: w * 0.36, height: h * 0.18), bowl);
    final food = Paint()..color = const Color(0xFFFBBF24);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.48, h * 0.70), width: w * 0.30, height: h * 0.12), food);

    // Đôi đũa gắp thức ăn
    final stickPaint = Paint()
      ..color = const Color(0xFF854D0E)
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(w * 0.30, h * 0.58), Offset(w * 0.46, h * 0.66), stickPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Icon Thời tiết 3D thích ứng (Mặt trời vàng rực rỡ / Mưa giọt ngọc / Dông bão) theo thời tiết thực tế
class WeatherSunCloudArt extends StatelessWidget {
  final double width;
  final double height;
  final String? condition;
  const WeatherSunCloudArt({
    super.key,
    this.width = 46,
    this.height = 42,
    this.condition,
  });

  @override
  Widget build(BuildContext context) {
    final cond = condition?.toLowerCase() ?? '';
    final isRain = cond.contains('mưa') || cond.contains('rain') || cond.contains('drizzle');
    final isThunder = cond.contains('dông') || cond.contains('sấm') || cond.contains('storm');
    return SizedBox(
      width: width,
      height: height,
      child: CustomPaint(
        painter: _WeatherSunCloudPainter(isRain: isRain, isThunder: isThunder),
      ),
    );
  }
}

class _WeatherSunCloudPainter extends CustomPainter {
  final bool isRain;
  final bool isThunder;
  _WeatherSunCloudPainter({this.isRain = false, this.isThunder = false});

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    if (!isRain) {
      // 1. Mặt trời 3D vàng cam rạng rỡ (nằm góc trên bên trái khi không mưa)
      final sunCenter = Offset(w * 0.42, h * 0.38);
      final sunRadius = w * 0.28;

      // Tia nắng mặt trời nhẹ nhàng
      final rayPaint = Paint()
        ..color = const Color(0xFFFFB300)
        ..strokeWidth = 2.0
        ..strokeCap = StrokeCap.round;

      for (int i = 0; i < 8; i++) {
        final angle = (i * 45) * math.pi / 180;
        final p1 = Offset(
          sunCenter.dx + math.cos(angle) * (sunRadius + 2.5),
          sunCenter.dy + math.sin(angle) * (sunRadius + 2.5),
        );
        final p2 = Offset(
          sunCenter.dx + math.cos(angle) * (sunRadius + 6.0),
          sunCenter.dy + math.sin(angle) * (sunRadius + 6.0),
        );
        canvas.drawLine(p1, p2, rayPaint);
      }

      // Gradient hình cầu 3D mặt trời
      final sunShader = const RadialGradient(
        center: Alignment(-0.35, -0.35),
        colors: [
          Color(0xFFFFF59D),
          Color(0xFFFFCA28),
          Color(0xFFF57C00),
        ],
        stops: [0.0, 0.6, 1.0],
      ).createShader(Rect.fromCircle(center: sunCenter, radius: sunRadius));

      final sunPaint = Paint()..shader = sunShader;
      canvas.drawCircle(sunCenter, sunRadius, sunPaint);
    } else {
      // Đám mây xám xanh phía sau khi trời mưa
      final backCloudShader = const LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [Color(0xFFB0BEC5), Color(0xFF78909C)],
      ).createShader(Rect.fromLTWH(w * 0.15, h * 0.18, w * 0.65, h * 0.45));
      final backCloudPaint = Paint()..shader = backCloudShader;
      final backCloudPath = Path();
      backCloudPath.addOval(Rect.fromCircle(center: Offset(w * 0.38, h * 0.38), radius: w * 0.22));
      backCloudPath.addOval(Rect.fromCircle(center: Offset(w * 0.58, h * 0.32), radius: w * 0.24));
      canvas.drawPath(backCloudPath, backCloudPaint);
    }

    // 2. Đám mây 3D bồng bềnh nằm phía trước
    final cloudShadow = Paint()
      ..color = const Color(0x201E3A8A)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4);

    // Đổ bóng đáy mây
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(w * 0.12, h * 0.48, w * 0.80, h * 0.40),
        const Radius.circular(16),
      ),
      cloudShadow,
    );

    final cloudColors = isRain
        ? const [Color(0xFFF1F5F9), Color(0xFFCBD5E1), Color(0xFF94A3B8)]
        : const [Color(0xFFFFFFFF), Color(0xFFF0F7FF), Color(0xFFD6E8F7)];

    final cloudShader = LinearGradient(
      begin: Alignment.topCenter,
      end: Alignment.bottomCenter,
      colors: cloudColors,
      stops: const [0.0, 0.6, 1.0],
    ).createShader(Rect.fromLTWH(0, h * 0.28, w, h * 0.65));

    final cloudPaint = Paint()..shader = cloudShader;

    // Các búi mây tròn 3D kết hợp
    final cloudPath = Path();
    cloudPath.addOval(Rect.fromCircle(center: Offset(w * 0.32, h * 0.62), radius: w * 0.20));
    cloudPath.addOval(Rect.fromCircle(center: Offset(w * 0.52, h * 0.50), radius: w * 0.24));
    cloudPath.addOval(Rect.fromCircle(center: Offset(w * 0.74, h * 0.64), radius: w * 0.18));
    cloudPath.addRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(w * 0.16, h * 0.54, w * 0.70, h * 0.32),
        const Radius.circular(12),
      ),
    );

    canvas.drawPath(cloudPath, cloudPaint);

    // Điểm nhấn viền sáng trên đỉnh mây (Highlight)
    final highlightPaint = Paint()
      ..color = Colors.white.withValues(alpha: 0.9)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5;
    final highlightPath = Path()
      ..addArc(
        Rect.fromCircle(center: Offset(w * 0.52, h * 0.50), radius: w * 0.23),
        -math.pi * 0.8,
        math.pi * 0.6,
      );
    canvas.drawPath(highlightPath, highlightPaint);

    // 3. Giọt mưa ngọc xanh biếc rơi sinh động khi trời mưa
    if (isRain) {
      final rainPaint = Paint()
        ..color = const Color(0xFF0284C7)
        ..strokeWidth = 2.4
        ..strokeCap = StrokeCap.round;

      // 4 giọt mưa chéo nhẹ
      canvas.drawLine(Offset(w * 0.28, h * 0.82), Offset(w * 0.22, h * 0.98), rainPaint);
      canvas.drawLine(Offset(w * 0.46, h * 0.84), Offset(w * 0.40, h * 1.00), rainPaint);
      canvas.drawLine(Offset(w * 0.64, h * 0.82), Offset(w * 0.58, h * 0.98), rainPaint);
      canvas.drawLine(Offset(w * 0.78, h * 0.84), Offset(w * 0.72, h * 0.96), rainPaint);
    }
  }

  @override
  bool shouldRepaint(covariant _WeatherSunCloudPainter oldDelegate) =>
      oldDelegate.isRain != isRain || oldDelegate.isThunder != isThunder;
}

/// Cảnh nền Morning Scenic (Skyline phố xá pastel + vòm cây xanh ngắt) bao quanh Top Header HomeScreen
class HomeHeaderScenicBackground extends StatefulWidget {
  final Widget? child;
  const HomeHeaderScenicBackground({super.key, this.child});

  @override
  State<HomeHeaderScenicBackground> createState() => _HomeHeaderScenicBackgroundState();
}

class _HomeHeaderScenicBackgroundState extends State<HomeHeaderScenicBackground> {
  bool _hasCustomAsset = true;

  @override
  void initState() {
    super.initState();
    _checkCustomAsset();
  }

  Future<void> _checkCustomAsset() async {
    try {
      final manifest = await AssetManifest.loadFromAssetBundle(rootBundle);
      final assets = manifest.listAssets();
      final hasAsset = assets.contains('assets/images/home_header_bg.png') ||
          assets.contains('assets/images/home_header_bg.jpg');
      if (mounted && _hasCustomAsset != hasAsset) {
        setState(() {
          _hasCustomAsset = hasAsset;
        });
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      fit: StackFit.expand,
      children: [
        if (_hasCustomAsset)
          Image.asset(
            'assets/images/home_header_bg.png',
            fit: BoxFit.cover,
            alignment: const Alignment(0, -0.4), // Đẩy ảnh lên cao 50px để lấy trọn trời xanh, mây và đỉnh tháp
            errorBuilder: (_, __, ___) => CustomPaint(
              size: Size.infinite,
              painter: _HomeHeaderScenicPainter(),
            ),
          )
        else
          CustomPaint(
            size: Size.infinite,
            painter: _HomeHeaderScenicPainter(),
          ),
        // Lớp phủ trắng 10% làm sáng nhẹ ảnh và dịu nền
        Container(
          color: Colors.white.withValues(alpha: 0.10),
        ),
        // Gradient mờ dần hoàn toàn sang #F8FAFC trước khi tới thanh tìm kiếm (~y=290-300)
        Container(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              colors: [
                Colors.transparent,
                Colors.transparent,
                Color(0x99F8FAFC),
                Color(0xFFF8FAFC),
                Color(0xFFF8FAFC),
              ],
              stops: [0.0, 0.35, 0.55, 0.68, 1.0],
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
            ),
          ),
        ),
        if (widget.child != null) widget.child!,
      ],
    );
  }
}

class _HomeHeaderScenicPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // 1. Bầu trời xanh trong trẻo chuyển êm dịu xuống nền sáng (không vệt ngang, không đổi tầng)
    final skyPaint = Paint()
      ..shader = const LinearGradient(
        colors: [
          Color(0xFFCEEBFC), // Xanh trời sáng trong pastel
          Color(0xFFE5F4FE),
          Color(0xFFF3FAFE),
          Color(0xFFF8FAFC), // Hòa quyện liền mạch 100% vào nền app
        ],
        stops: [0.0, 0.32, 0.65, 1.0],
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
      ).createShader(Rect.fromLTWH(0, 0, w, h));
    canvas.drawRect(Rect.fromLTWH(0, 0, w, h), skyPaint);

    // 2. Tòa nhà cao tầng phía xa mờ ảo (Distant Skyline pastel nhẹ)
    final distantSkylinePaint = Paint()
      ..color = const Color(0xFFC5E8FC).withValues(alpha: 0.55);

    final distantPath = Path();
    distantPath.moveTo(w * 0.26, h * 0.44);
    distantPath.lineTo(w * 0.26, h * 0.18);
    distantPath.lineTo(w * 0.33, h * 0.18);
    distantPath.lineTo(w * 0.33, h * 0.44);

    distantPath.moveTo(w * 0.36, h * 0.44);
    distantPath.lineTo(w * 0.36, h * 0.14);
    distantPath.lineTo(w * 0.42, h * 0.14);
    distantPath.lineTo(w * 0.42, h * 0.44);

    distantPath.moveTo(w * 0.65, h * 0.44);
    distantPath.lineTo(w * 0.65, h * 0.16);
    distantPath.lineTo(w * 0.72, h * 0.16);
    distantPath.lineTo(w * 0.72, h * 0.44);
    canvas.drawPath(distantPath, distantSkylinePaint);

    // 3. Khối tòa nhà thành phố trung tâm (Kéo dài xuống sau thẻ thời tiết để tạo hiệu ứng blur kính mờ)
    final skylinePaint = Paint()
      ..shader = LinearGradient(
        colors: [
          const Color(0xFFA6DCF8).withValues(alpha: 0.70),
          const Color(0xFFC7EBFD).withValues(alpha: 0.40),
        ],
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
      ).createShader(Rect.fromLTWH(0, h * 0.05, w, h * 0.42));

    final skylinePath = Path();
    skylinePath.addRect(Rect.fromLTWH(w * 0.31, h * 0.20, w * 0.07, h * 0.24));

    // Tháp nhọn kim trung tâm (Landmark)
    skylinePath.moveTo(w * 0.48, h * 0.44);
    skylinePath.lineTo(w * 0.48, h * 0.15);
    skylinePath.lineTo(w * 0.493, h * 0.12);
    skylinePath.lineTo(w * 0.497, h * 0.05);
    skylinePath.lineTo(w * 0.503, h * 0.05);
    skylinePath.lineTo(w * 0.507, h * 0.12);
    skylinePath.lineTo(w * 0.52, h * 0.15);
    skylinePath.lineTo(w * 0.52, h * 0.44);

    skylinePath.addRect(Rect.fromLTWH(w * 0.54, h * 0.18, w * 0.07, h * 0.26));
    skylinePath.addRect(Rect.fromLTWH(w * 0.62, h * 0.22, w * 0.06, h * 0.22));
    canvas.drawPath(skylinePath, skylinePaint);

    // Kim ăng-ten tháp
    final antennaPaint = Paint()
      ..color = const Color(0xFF7CC5ED).withValues(alpha: 0.7)
      ..strokeWidth = 1.8
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(w * 0.50, h * 0.05), Offset(w * 0.50, h * 0.02), antennaPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

// ============================================================================
// VECTOR ARTWORKS CHO 5 TAB CHÍNH (PIXEL-PERFECT DESIGN MOCKUP)
// ============================================================================

/// Tranh Phong cảnh Hà Nội & Tháp Rùa Hồ Gươm (Thẻ thời tiết & Chân trang Cá nhân)
class HanoiScenicCardArt extends StatelessWidget {
  final double width;
  final double height;

  const HanoiScenicCardArt({
    super.key,
    this.width = double.infinity,
    this.height = 90,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      height: height,
      child: CustomPaint(
        painter: _HanoiScenicPainter(),
      ),
    );
  }
}

class _HanoiScenicPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Mặt nước Hồ Gươm xanh biếc
    final waterPaint = Paint()
      ..shader = const LinearGradient(
        colors: [Color(0xFFE0F2FE), Color(0xFFBAE6FD)],
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
      ).createShader(Rect.fromLTWH(0, h * 0.55, w, h * 0.45));
    canvas.drawRect(Rect.fromLTWH(0, h * 0.55, w, h * 0.45), waterPaint);

    // Đảo rùa xanh ngọc
    final islandPaint = Paint()..color = const Color(0xFF86EFAC);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.50, h * 0.72), width: w * 0.55, height: h * 0.28), islandPaint);

    // Tháp Rùa cổ kính (3 tầng)
    final towerPaint = Paint()..color = const Color(0xFF94A3B8);
    final roofPaint = Paint()..color = const Color(0xFF64748B);

    // Tầng 1
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.43, h * 0.48, w * 0.14, h * 0.16), const Radius.circular(2)),
      towerPaint,
    );
    canvas.drawRect(Rect.fromLTWH(w * 0.42, h * 0.46, w * 0.16, h * 0.03), roofPaint);

    // Tầng 2
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.45, h * 0.34, w * 0.10, h * 0.13), const Radius.circular(2)),
      towerPaint,
    );
    canvas.drawRect(Rect.fromLTWH(w * 0.44, h * 0.32, w * 0.12, h * 0.03), roofPaint);

    // Đỉnh tháp
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.47, h * 0.24, w * 0.06, h * 0.09), const Radius.circular(1)),
      towerPaint,
    );
    canvas.drawRect(Rect.fromLTWH(w * 0.46, h * 0.22, w * 0.08, h * 0.03), roofPaint);

    // Cửa vòm Tháp Rùa
    final archPaint = Paint()..color = const Color(0xFF475569);
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.47, h * 0.54, w * 0.06, h * 0.10), const Radius.circular(4)),
      archPaint,
    );

    // Cành liễu rủ hai bên bờ hồ
    final willowPaint = Paint()
      ..color = const Color(0xFF34D399)
      ..strokeWidth = 2.0
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final lWillow = Path()
      ..moveTo(w * 0.15, h * 0.20)
      ..quadraticBezierTo(w * 0.25, h * 0.35, w * 0.22, h * 0.65);
    final rWillow = Path()
      ..moveTo(w * 0.85, h * 0.20)
      ..quadraticBezierTo(w * 0.75, h * 0.35, w * 0.78, h * 0.65);
    canvas.drawPath(lWillow, willowPaint);
    canvas.drawPath(rWillow, willowPaint);

    final leafDot = Paint()..color = const Color(0xFF10B981);
    for (int i = 0; i < 5; i++) {
      canvas.drawCircle(Offset(w * 0.18 + i * w * 0.015, h * 0.30 + i * h * 0.07), 3, leafDot);
      canvas.drawCircle(Offset(w * 0.82 - i * w * 0.015, h * 0.30 + i * h * 0.07), 3, leafDot);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Mèo Chibi ôm tim đỏ với bóng thoại "Lưu món ngon, đừng bỏ lỡ nhé!" (Chân trang Yêu thích)
class CuteCatHeartArt extends StatelessWidget {
  final double width;
  final double height;

  const CuteCatHeartArt({super.key, this.width = 240, this.height = 100});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      height: height,
      child: CustomPaint(
        painter: _CuteCatHeartPainter(),
      ),
    );
  }
}

class _CuteCatHeartPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Vị trí mèo nằm ở bên phải (x: 0.60 -> 0.95), bóng thoại ở bên trái (x: 0.05 -> 0.55)
    final catCenterX = w * 0.78;
    final catCenterY = h * 0.62;

    // Bóng đáy mèo
    final shadow = Paint()
      ..color = const Color(0x18000000)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4);
    canvas.drawOval(Rect.fromCenter(center: Offset(catCenterX, h * 0.90), width: w * 0.35, height: h * 0.15), shadow);

    // Thân mèo vàng cam chubby
    final catBody = Paint()..color = const Color(0xFFFDBA74);
    canvas.drawCircle(Offset(catCenterX, catCenterY), w * 0.14, catBody);

    // Tai mèo tam giác
    final earPath = Path()
      ..moveTo(catCenterX - w * 0.10, catCenterY - w * 0.10)
      ..lineTo(catCenterX - w * 0.14, catCenterY - w * 0.20)
      ..lineTo(catCenterX - w * 0.04, catCenterY - w * 0.13)
      ..close();
    final rEarPath = Path()
      ..moveTo(catCenterX + w * 0.04, catCenterY - w * 0.13)
      ..lineTo(catCenterX + w * 0.14, catCenterY - w * 0.20)
      ..lineTo(catCenterX + w * 0.10, catCenterY - w * 0.10)
      ..close();
    canvas.drawPath(earPath, catBody);
    canvas.drawPath(rEarPath, catBody);

    // Lòng tai hồng
    final innerEar = Paint()..color = const Color(0xFFFCA5A5);
    final inEarPath = Path()
      ..moveTo(catCenterX - w * 0.09, catCenterY - w * 0.11)
      ..lineTo(catCenterX - w * 0.12, catCenterY - w * 0.18)
      ..lineTo(catCenterX - w * 0.05, catCenterY - w * 0.13)
      ..close();
    canvas.drawPath(inEarPath, innerEar);

    // Mắt híp vui vẻ (curved arcs)
    final eyePaint = Paint()
      ..color = const Color(0xFF1E293B)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.0
      ..strokeCap = StrokeCap.round;
    final lEye = Path()..moveTo(catCenterX - w * 0.07, catCenterY - w * 0.02)..quadraticBezierTo(catCenterX - w * 0.04, catCenterY - w * 0.05, catCenterX - w * 0.01, catCenterY - w * 0.02);
    final rEye = Path()..moveTo(catCenterX + w * 0.01, catCenterY - w * 0.02)..quadraticBezierTo(catCenterX + w * 0.04, catCenterY - w * 0.05, catCenterX + w * 0.07, catCenterY - w * 0.02);
    canvas.drawPath(lEye, eyePaint);
    canvas.drawPath(rEye, eyePaint);

    // Má hồng tròn
    final blush = Paint()..color = const Color(0x66F43F5E);
    canvas.drawCircle(Offset(catCenterX - w * 0.08, catCenterY + w * 0.02), w * 0.025, blush);
    canvas.drawCircle(Offset(catCenterX + w * 0.08, catCenterY + w * 0.02), w * 0.025, blush);

    // Trái tim đỏ to bự ôm trước ngực
    final heartPaint = Paint()..color = const Color(0xFFEF4444);
    final heartPath = Path();
    final hx = catCenterX;
    final hy = catCenterY + w * 0.08;
    final hw = w * 0.16;
    heartPath.moveTo(hx, hy);
    heartPath.cubicTo(hx - hw, hy - hw * 0.8, hx - hw * 1.3, hy + hw * 0.3, hx, hy + hw * 1.1);
    heartPath.cubicTo(hx + hw * 1.3, hy + hw * 0.3, hx + hw, hy - hw * 0.8, hx, hy);
    canvas.drawPath(heartPath, heartPaint);

    // Tay mèo trắng vịn trái tim
    final pawPaint = Paint()..color = Colors.white;
    canvas.drawCircle(Offset(hx - hw * 0.65, hy + hw * 0.2), w * 0.035, pawPaint);
    canvas.drawCircle(Offset(hx + hw * 0.65, hy + hw * 0.2), w * 0.035, pawPaint);

    // Bóng thoại hình mây bên trái
    final bubbleBg = Paint()..color = Colors.white;
    final bubbleBorder = Paint()
      ..color = const Color(0xFFCCFBF1)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5;

    final bubbleRect = RRect.fromRectAndRadius(
      Rect.fromLTWH(w * 0.06, h * 0.18, w * 0.48, h * 0.56),
      const Radius.circular(16),
    );
    canvas.drawRRect(bubbleRect, bubbleBg);
    canvas.drawRRect(bubbleRect, bubbleBorder);

    // Mũi nhọn bóng thoại trỏ về mèo
    final tail = Path()
      ..moveTo(w * 0.54, h * 0.44)
      ..lineTo(catCenterX - w * 0.14, h * 0.50)
      ..lineTo(w * 0.52, h * 0.56)
      ..close();
    canvas.drawPath(tail, bubbleBg);
    canvas.drawLine(Offset(w * 0.54, h * 0.44), Offset(catCenterX - w * 0.14, h * 0.50), bubbleBorder);
    canvas.drawLine(Offset(catCenterX - w * 0.14, h * 0.50), Offset(w * 0.52, h * 0.56), bubbleBorder);

    // Chữ trong bóng thoại: "Lưu món ngon,\nđừng bỏ lỡ nhé!"
    final tp = TextPainter(
      text: const TextSpan(
        text: 'Lưu món ngon,\nđừng bỏ lỡ nhé!',
        style: TextStyle(
          color: Color(0xFF0F766E),
          fontSize: 11.5,
          fontWeight: FontWeight.w800,
          height: 1.25,
          fontFamily: 'Nunito',
        ),
      ),
      textAlign: TextAlign.center,
      textDirection: TextDirection.ltr,
    )..layout(maxWidth: w * 0.44);
    tp.paint(canvas, Offset(w * 0.09, h * 0.26));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Icon 3D Xúc xắc Mint cho Gacha Banner "Ăn Gì Cũng Được!"
class Dice3DArt extends StatelessWidget {
  final double size;
  const Dice3DArt({super.key, this.size = 50});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _Dice3DPainter(),
      ),
    );
  }
}

class _Dice3DPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width;
    // Đổ bóng
    final shadowPaint = Paint()
      ..color = const Color(0x33000000)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 6);
    canvas.drawOval(Rect.fromCenter(center: Offset(s * 0.5, s * 0.88), width: s * 0.8, height: s * 0.2), shadowPaint);

    // Thân xúc xắc màu ngọc bích / mint gradient
    final dicePaint = Paint()
      ..shader = const LinearGradient(
        colors: [Color(0xFF2DD4BF), Color(0xFF0F766E)],
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
      ).createShader(Rect.fromLTWH(s * 0.1, s * 0.1, s * 0.8, s * 0.8));

    final rrect = RRect.fromRectAndRadius(Rect.fromLTWH(s * 0.1, s * 0.1, s * 0.8, s * 0.8), Radius.circular(s * 0.22));
    canvas.drawRRect(rrect, dicePaint);

    // Chấm xúc xắc trắng nổi
    final dotPaint = Paint()..color = Colors.white;
    canvas.drawCircle(Offset(s * 0.32, s * 0.32), s * 0.08, dotPaint);
    canvas.drawCircle(Offset(s * 0.68, s * 0.32), s * 0.08, dotPaint);
    canvas.drawCircle(Offset(s * 0.50, s * 0.50), s * 0.09, dotPaint);
    canvas.drawCircle(Offset(s * 0.32, s * 0.68), s * 0.08, dotPaint);
    canvas.drawCircle(Offset(s * 0.68, s * 0.68), s * 0.08, dotPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Họa tiết cành lá xanh thiên nhiên thanh nhã ở các góc màn hình
class CornerFoliageArt extends StatelessWidget {
  final double width;
  final double height;
  final bool isRight;
  final bool isBottom;

  const CornerFoliageArt({
    super.key,
    this.width = 90,
    this.height = 80,
    this.isRight = true,
    this.isBottom = false,
  });

  @override
  Widget build(BuildContext context) {
    return Transform.scale(
      scaleX: isRight ? 1.0 : -1.0,
      scaleY: isBottom ? -1.0 : 1.0,
      child: SizedBox(
        width: width,
        height: height,
        child: CustomPaint(
          painter: _CornerFoliagePainter(),
        ),
      ),
    );
  }
}

class _CornerFoliagePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Cành cây cong nhẹ
    final stemPaint = Paint()
      ..color = const Color(0xFF6EE7B7).withValues(alpha: 0.4)
      ..strokeWidth = 2.0
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final stem = Path()
      ..moveTo(w, 0)
      ..quadraticBezierTo(w * 0.5, h * 0.3, w * 0.2, h * 0.85);
    canvas.drawPath(stem, stemPaint);

    void drawLeaf(Offset center, double radiusX, double radiusY, double angle, Color color) {
      canvas.save();
      canvas.translate(center.dx, center.dy);
      canvas.rotate(angle);
      final p = Paint()..color = color;
      final leaf = Path()
        ..moveTo(0, -radiusY)
        ..quadraticBezierTo(radiusX, 0, 0, radiusY)
        ..quadraticBezierTo(-radiusX, 0, 0, -radiusY)
        ..close();
      canvas.drawPath(leaf, p);
      canvas.restore();
    }

    // Các cụm lá xanh ngọc bích pastel trong veo
    drawLeaf(Offset(w * 0.78, h * 0.18), 7, 14, -0.6, const Color(0x7734D399));
    drawLeaf(Offset(w * 0.65, h * 0.28), 9, 17, 0.4, const Color(0x8810B981));
    drawLeaf(Offset(w * 0.50, h * 0.40), 8, 15, -0.8, const Color(0x66059669));
    drawLeaf(Offset(w * 0.40, h * 0.55), 10, 18, 0.5, const Color(0x7734D399));
    drawLeaf(Offset(w * 0.24, h * 0.72), 8, 14, -0.4, const Color(0x8810B981));
    drawLeaf(Offset(w * 0.16, h * 0.85), 6, 12, 0.2, const Color(0x66059669));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Tranh vẽ Quầy Quán Ăn Mini 3D cho Gacha Banner
class MiniShopBoothArt extends StatelessWidget {
  final double width;
  final double height;

  const MiniShopBoothArt({super.key, this.width = 65, this.height = 55});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      height: height,
      child: CustomPaint(
        painter: _MiniShopBoothPainter(),
      ),
    );
  }
}

class _MiniShopBoothPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Bóng đáy
    final shadow = Paint()
      ..color = const Color(0x1F000000)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.5, h * 0.90), width: w * 0.85, height: h * 0.18), shadow);

    // Thân quầy quán
    final bodyPaint = Paint()..color = Colors.white;
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.15, h * 0.42, w * 0.70, h * 0.45), const Radius.circular(6)),
      bodyPaint,
    );

    // Cửa sổ quầy kính
    final windowPaint = Paint()..color = const Color(0xFFE0F2FE);
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.22, h * 0.48, w * 0.56, h * 0.32), const Radius.circular(4)),
      windowPaint,
    );

    // Mái che sọc xanh mint và trắng
    final roofL = w * 0.08;
    final roofW = w * 0.84;
    final roofH = h * 0.22;
    final stripeW = roofW / 5;

    for (int i = 0; i < 5; i++) {
      final stripePaint = Paint()..color = (i % 2 == 0) ? const Color(0xFF38BDF8) : Colors.white;
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromLTWH(roofL + i * stripeW, h * 0.24, stripeW, roofH),
          const Radius.circular(3),
        ),
        stripePaint,
      );
    }

    // Ghim vị trí đỏ trên nóc quán
    final pinPaint = Paint()..color = const Color(0xFFEF4444);
    canvas.drawCircle(Offset(w * 0.50, h * 0.14), w * 0.08, pinPaint);
    final pinDot = Paint()..color = Colors.white;
    canvas.drawCircle(Offset(w * 0.50, h * 0.14), w * 0.03, pinDot);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Minh họa 4 danh mục món ăn trên HomeScreen: Phở, Bún, Cơm, Đồ uống
class FoodCategoryArt extends StatelessWidget {
  final String categoryKey; // 'pho' | 'bun' | 'com' | 'drink'
  final double size;

  const FoodCategoryArt({
    super.key,
    required this.categoryKey,
    this.size = 44,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _FoodCategoryPainter(categoryKey),
      ),
    );
  }
}

class _FoodCategoryPainter extends CustomPainter {
  final String categoryKey;
  _FoodCategoryPainter(this.categoryKey);

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    if (categoryKey == 'drink') {
      // Ly trà đào / đồ uống giải khát với ống hút & lát cam
      final straw = Paint()
        ..color = const Color(0xFF0F766E)
        ..strokeWidth = w * 0.08
        ..strokeCap = StrokeCap.round;
      canvas.drawLine(Offset(w * 0.62, h * 0.10), Offset(w * 0.52, h * 0.42), straw);

      final cupPath = Path()
        ..moveTo(w * 0.28, h * 0.30)
        ..lineTo(w * 0.72, h * 0.30)
        ..lineTo(w * 0.64, h * 0.86)
        ..lineTo(w * 0.36, h * 0.86)
        ..close();
      final drinkPaint = Paint()
        ..shader = const LinearGradient(
          colors: [Color(0xFFFDBA74), Color(0xFFEA580C)],
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
        ).createShader(Rect.fromLTWH(0, h * 0.3, w, h * 0.56));
      canvas.drawPath(cupPath, drinkPaint);

      // Đá viên mờ
      final ice = Paint()..color = Colors.white.withValues(alpha: 0.55);
      canvas.drawRRect(
        RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.38, h * 0.40, w * 0.12, h * 0.12), const Radius.circular(3)),
        ice,
      );
      canvas.drawRRect(
        RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.50, h * 0.52, w * 0.11, h * 0.11), const Radius.circular(3)),
        ice,
      );

      // Nắp / viền ly
      final rim = Paint()
        ..color = Colors.white
        ..style = PaintingStyle.stroke
        ..strokeWidth = w * 0.06;
      canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.50, h * 0.30), width: w * 0.46, height: h * 0.12), rim);
      // Lá bạc hà
      canvas.drawOval(
        Rect.fromCenter(center: Offset(w * 0.38, h * 0.26), width: w * 0.16, height: h * 0.10),
        Paint()..color = const Color(0xFF22C55E),
      );
      return;
    }

    // Bóng đổ đáy tô/đĩa
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.50, h * 0.82), width: w * 0.74, height: h * 0.18),
      Paint()..color = const Color(0x1A0F172A),
    );

    if (categoryKey == 'com') {
      // Đĩa cơm trắng tròn + trứng ốp la & rau
      canvas.drawOval(
        Rect.fromCenter(center: Offset(w * 0.50, h * 0.58), width: w * 0.82, height: h * 0.44),
        Paint()..color = Colors.white,
      );
      canvas.drawOval(
        Rect.fromCenter(center: Offset(w * 0.50, h * 0.58), width: w * 0.82, height: h * 0.44),
        Paint()
          ..color = const Color(0xFFCBD5E1)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.5,
      );
      // Cơm trắng vồng lên
      canvas.drawOval(
        Rect.fromCenter(center: Offset(w * 0.44, h * 0.52), width: w * 0.44, height: h * 0.34),
        Paint()..color = const Color(0xFFFFFBEB),
      );
      // Miếng sườn/thịt nướng vàng nâu
      canvas.drawOval(
        Rect.fromCenter(center: Offset(w * 0.64, h * 0.56), width: w * 0.26, height: h * 0.18),
        Paint()..color = const Color(0xFFB45309),
      );
      // Lòng đỏ trứng & rau xanh
      canvas.drawCircle(Offset(w * 0.44, h * 0.48), w * 0.08, Paint()..color = const Color(0xFFF59E0B));
      canvas.drawCircle(Offset(w * 0.30, h * 0.60), w * 0.07, Paint()..color = const Color(0xFF22C55E));
      canvas.drawCircle(Offset(w * 0.70, h * 0.46), w * 0.06, Paint()..color = const Color(0xFFEF4444));
      return;
    }

    // Phở hoặc Bún: Tô sứ có nước dùng + topping
    final bowlColor = categoryKey == 'pho' ? const Color(0xFF1E293B) : const Color(0xFF0F766E);
    final brothColor = categoryKey == 'pho' ? const Color(0xFFFDE68A) : const Color(0xFFFDBA74);

    final bowlPath = Path()
      ..moveTo(w * 0.14, h * 0.48)
      ..quadraticBezierTo(w * 0.18, h * 0.82, w * 0.50, h * 0.82)
      ..quadraticBezierTo(w * 0.82, h * 0.82, w * 0.86, h * 0.48)
      ..close();
    canvas.drawPath(bowlPath, Paint()..color = bowlColor);

    // Miệng tô & nước dùng
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.50, h * 0.48), width: w * 0.72, height: h * 0.28),
      Paint()..color = Colors.white,
    );
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.50, h * 0.48), width: w * 0.64, height: h * 0.22),
      Paint()..color = brothColor,
    );

    // Sợi phở / bún trắng
    final noodlePaint = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.0
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(Rect.fromCenter(center: Offset(w * 0.48, h * 0.49), width: w * 0.38, height: h * 0.12), 0.2, 2.5, false, noodlePaint);
    canvas.drawArc(Rect.fromCenter(center: Offset(w * 0.52, h * 0.46), width: w * 0.30, height: h * 0.10), 0.4, 2.2, false, noodlePaint);

    // Thịt bò / chả & hành lá
    canvas.drawOval(
      Rect.fromCenter(center: Offset(w * 0.38, h * 0.46), width: w * 0.18, height: h * 0.10),
      Paint()..color = categoryKey == 'pho' ? const Color(0xFF92400E) : const Color(0xFFEA580C),
    );
    canvas.drawCircle(Offset(w * 0.60, h * 0.46), w * 0.06, Paint()..color = const Color(0xFF22C55E));
    canvas.drawCircle(Offset(w * 0.50, h * 0.52), w * 0.045, Paint()..color = const Color(0xFFEF4444));
  }

  @override
  bool shouldRepaint(covariant _FoodCategoryPainter oldDelegate) => oldDelegate.categoryKey != categoryKey;
}

/// Minh họa 4 đĩa món ăn theo thể trạng trên ExploreScreen (Chuẩn Thể Trạng & Calo)
class CalorieMealArt extends StatelessWidget {
  final String goalKey; // 'weight_loss' | 'muscle_gain' | 'cooling' | 'warming'
  final double width;
  final double height;

  const CalorieMealArt({
    super.key,
    required this.goalKey,
    this.width = 68,
    this.height = 46,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      height: height,
      child: CustomPaint(
        painter: _CalorieMealPainter(goalKey),
      ),
    );
  }
}

class _CalorieMealPainter extends CustomPainter {
  final String goalKey;
  _CalorieMealPainter(this.goalKey);

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final cx = w * 0.5;
    final cy = h * 0.54;
    final r = math.min(w, h) * 0.42;

    // Bóng đổ đĩa
    canvas.drawOval(
      Rect.fromCenter(center: Offset(cx, cy + r * 0.45), width: r * 2.2, height: r * 0.9),
      Paint()..color = const Color(0x160F172A),
    );

    // Đĩa / tô tròn
    canvas.drawCircle(Offset(cx, cy), r * 1.05, Paint()..color = Colors.white);
    canvas.drawCircle(
      Offset(cx, cy),
      r * 1.05,
      Paint()
        ..color = const Color(0xFFE2E8F0)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.4,
    );

    if (goalKey == 'weight_loss') {
      // Salad xanh + cà chua bi + ức gà
      canvas.drawCircle(Offset(cx, cy), r * 0.85, Paint()..color = const Color(0xFFDCFCE7));
      canvas.drawCircle(Offset(cx - r * 0.30, cy - r * 0.15), r * 0.34, Paint()..color = const Color(0xFF4ADE80));
      canvas.drawCircle(Offset(cx + r * 0.25, cy + r * 0.12), r * 0.32, Paint()..color = const Color(0xFF22C55E));
      canvas.drawOval(
        Rect.fromCenter(center: Offset(cx + r * 0.10, cy - r * 0.18), width: r * 0.72, height: r * 0.38),
        Paint()..color = const Color(0xFFFDE68A),
      );
      canvas.drawCircle(Offset(cx - r * 0.22, cy + r * 0.26), r * 0.15, Paint()..color = const Color(0xFFEF4444));
    } else if (goalKey == 'muscle_gain') {
      // Đĩa thịt viên / steak giàu đạm + bông cải
      canvas.drawCircle(Offset(cx, cy), r * 0.85, Paint()..color = const Color(0xFFFEF3C7));
      canvas.drawCircle(Offset(cx - r * 0.25, cy - r * 0.10), r * 0.26, Paint()..color = const Color(0xFFB45309));
      canvas.drawCircle(Offset(cx + r * 0.18, cy - r * 0.18), r * 0.24, Paint()..color = const Color(0xFF92400E));
      canvas.drawCircle(Offset(cx + r * 0.05, cy + r * 0.22), r * 0.25, Paint()..color = const Color(0xFFD97706));
      canvas.drawCircle(Offset(cx - r * 0.34, cy + r * 0.25), r * 0.18, Paint()..color = const Color(0xFF16A34A));
    } else if (goalKey == 'cooling') {
      // Tô canh / bún thanh nhiệt nhiều rau củ tươi
      canvas.drawCircle(Offset(cx, cy), r * 0.85, Paint()..color = const Color(0xFFE0F2FE));
      canvas.drawCircle(Offset(cx - r * 0.18, cy), r * 0.34, Paint()..color = const Color(0xFF34D399));
      canvas.drawCircle(Offset(cx + r * 0.26, cy - r * 0.12), r * 0.24, Paint()..color = const Color(0xFFFB7185));
      canvas.drawCircle(Offset(cx + r * 0.15, cy + r * 0.26), r * 0.20, Paint()..color = const Color(0xFFFBBF24));
    } else {
      // Tô súp/phở giữ ấm nước dùng vàng cam ấm áp
      canvas.drawCircle(Offset(cx, cy), r * 0.85, Paint()..color = const Color(0xFFFED7AA));
      canvas.drawCircle(Offset(cx, cy), r * 0.65, Paint()..color = const Color(0xFFFB923C));
      canvas.drawOval(
        Rect.fromCenter(center: Offset(cx - r * 0.15, cy - r * 0.08), width: r * 0.55, height: r * 0.32),
        Paint()..color = const Color(0xFFFFFBEB),
      );
      canvas.drawCircle(Offset(cx + r * 0.24, cy + r * 0.16), r * 0.16, Paint()..color = const Color(0xFF22C55E));
    }
  }

  @override
  bool shouldRepaint(covariant _CalorieMealPainter oldDelegate) => oldDelegate.goalKey != goalKey;
}

/// Avatar minh họa nhân vật thân thiện phong cách Teal Foodie cho AccountScreen
class UserAvatarArt extends StatelessWidget {
  final double size;

  const UserAvatarArt({super.key, this.size = 80});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: ClipOval(
        child: CustomPaint(
          painter: _UserAvatarPainter(),
        ),
      ),
    );
  }
}

class _UserAvatarPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // 1. Nền tròn gradient pastel xanh ngọc dịu dàng chuẩn mockup
    final bgPaint = Paint()
      ..shader = const RadialGradient(
        center: Alignment(-0.2, -0.3),
        radius: 0.95,
        colors: [
          Color(0xFFE8FBF0),
          Color(0xFFDCFCE7),
          Color(0xFFD1FAE5),
        ],
      ).createShader(Rect.fromLTWH(0, 0, w, h));
    canvas.drawRect(Rect.fromLTWH(0, 0, w, h), bgPaint);

    // 2. Tóc phía sau đầu (khối tóc phồng tự nhiên màu nâu chocolate ấm)
    final backHairPaint = Paint()..color = const Color(0xFF382318);
    final backHairPath = Path()
      ..moveTo(w * 0.16, h * 0.60)
      ..cubicTo(w * 0.08, h * 0.42, w * 0.12, h * 0.18, w * 0.35, h * 0.12)
      ..cubicTo(w * 0.45, h * 0.06, w * 0.65, h * 0.06, w * 0.78, h * 0.14)
      ..cubicTo(w * 0.94, h * 0.22, w * 0.94, h * 0.48, w * 0.84, h * 0.62)
      ..cubicTo(w * 0.80, h * 0.70, w * 0.68, h * 0.68, w * 0.50, h * 0.68)
      ..cubicTo(w * 0.32, h * 0.68, w * 0.20, h * 0.70, w * 0.16, h * 0.60)
      ..close();
    canvas.drawPath(backHairPath, backHairPaint);

    // Lọn tóc nhọn vểnh ra phía sau bên trái & phải
    final tuftPaint = Paint()..color = const Color(0xFF382318);
    final leftTuft = Path()
      ..moveTo(w * 0.15, h * 0.40)
      ..quadraticBezierTo(w * 0.06, h * 0.38, w * 0.08, h * 0.48)
      ..quadraticBezierTo(w * 0.12, h * 0.48, w * 0.17, h * 0.52)
      ..close();
    canvas.drawPath(leftTuft, tuftPaint);

    final rightTuft = Path()
      ..moveTo(w * 0.85, h * 0.38)
      ..quadraticBezierTo(w * 0.95, h * 0.36, w * 0.92, h * 0.46)
      ..quadraticBezierTo(w * 0.88, h * 0.46, w * 0.83, h * 0.50)
      ..close();
    canvas.drawPath(rightTuft, tuftPaint);

    // 3. Hai tai nhỏ xinh ở hai bên
    final skinTone = const Color(0xFFFFE0CA);
    final earPaint = Paint()..color = skinTone;
    final earShadow = Paint()..color = const Color(0xFFFCA5A5).withValues(alpha: 0.45);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.22, h * 0.54), width: w * 0.11, height: h * 0.14), earPaint);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.78, h * 0.54), width: w * 0.11, height: h * 0.14), earPaint);
    canvas.drawCircle(Offset(w * 0.22, h * 0.54), w * 0.025, earShadow);
    canvas.drawCircle(Offset(w * 0.78, h * 0.54), w * 0.025, earShadow);

    // 4. Áo Hoodie màu xanh ngọc/rừng đậm (Green Hoodie) & dây áo
    final hoodieDark = Paint()..color = const Color(0xFF14532D);
    final hoodieMain = Paint()..color = const Color(0xFF166534);
    final hoodieLight = Paint()..color = const Color(0xFF15803D);

    // Thân áo hoodie
    final hoodieBody = Path()
      ..moveTo(w * 0.08, h * 1.05)
      ..cubicTo(w * 0.12, h * 0.76, w * 0.30, h * 0.72, w * 0.50, h * 0.72)
      ..cubicTo(w * 0.70, h * 0.72, w * 0.88, h * 0.76, w * 0.92, h * 1.05)
      ..close();
    canvas.drawPath(hoodieBody, hoodieMain);

    // Cổ áo hoodie (cowl/hood fold)
    final hoodCollar = Path()
      ..moveTo(w * 0.28, h * 0.72)
      ..cubicTo(w * 0.32, h * 0.82, w * 0.42, h * 0.88, w * 0.50, h * 0.88)
      ..cubicTo(w * 0.58, h * 0.88, w * 0.68, h * 0.82, w * 0.72, h * 0.72)
      ..cubicTo(w * 0.64, h * 0.78, w * 0.36, h * 0.78, w * 0.28, h * 0.72)
      ..close();
    canvas.drawPath(hoodCollar, hoodieDark);

    // Viền sáng vai áo
    final shoulderHighlight = Path()
      ..moveTo(w * 0.15, h * 0.96)
      ..quadraticBezierTo(w * 0.25, h * 0.77, w * 0.40, h * 0.76);
    canvas.drawPath(
      shoulderHighlight,
      Paint()
        ..color = const Color(0xFF22C55E)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.0
        ..strokeCap = StrokeCap.round,
    );

    // Cổ & cằm
    final neckPaint = Paint()..color = const Color(0xFFF8CCA8);
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromCenter(center: Offset(w * 0.50, h * 0.69), width: w * 0.20, height: h * 0.16), const Radius.circular(8)),
      neckPaint,
    );

    // Khuôn mặt anime mềm mại bo tròn má
    final facePath = Path()
      ..moveTo(w * 0.25, h * 0.45)
      ..cubicTo(w * 0.24, h * 0.60, w * 0.32, h * 0.72, w * 0.50, h * 0.72)
      ..cubicTo(w * 0.68, h * 0.72, w * 0.76, h * 0.60, w * 0.75, h * 0.45)
      ..cubicTo(w * 0.74, h * 0.30, w * 0.26, h * 0.30, w * 0.25, h * 0.45)
      ..close();
    canvas.drawPath(facePath, Paint()..color = skinTone);

    // Dây áo hoodie màu trắng (Hoodie drawstrings)
    final stringPaint = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.2
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(w * 0.43, h * 0.80), Offset(w * 0.42, h * 0.95), stringPaint);
    canvas.drawLine(Offset(w * 0.57, h * 0.80), Offset(w * 0.58, h * 0.95), stringPaint);
    // Đầu bọc dây kim loại
    final agletPaint = Paint()..color = const Color(0xFFCBD5E1);
    canvas.drawCircle(Offset(w * 0.42, h * 0.95), 1.6, agletPaint);
    canvas.drawCircle(Offset(w * 0.58, h * 0.95), 1.6, agletPaint);

    // 5. Tóc mái xếp tầng (Layered anime bangs)
    final bangsPaint = Paint()..color = const Color(0xFF452B1B);
    final hairHighlightPaint = Paint()..color = const Color(0xFF6B442B);

    // Mái chính giữa và 2 bên
    final bangsPath = Path()
      // Góc trái
      ..moveTo(w * 0.22, h * 0.46)
      ..quadraticBezierTo(w * 0.24, h * 0.30, w * 0.32, h * 0.24)
      ..quadraticBezierTo(w * 0.45, h * 0.18, w * 0.65, h * 0.22)
      ..quadraticBezierTo(w * 0.76, h * 0.30, w * 0.78, h * 0.46)
      // Lọn phải
      ..quadraticBezierTo(w * 0.74, h * 0.40, w * 0.70, h * 0.46)
      ..quadraticBezierTo(w * 0.66, h * 0.35, w * 0.60, h * 0.44)
      // Lọn giữa nhọn
      ..quadraticBezierTo(w * 0.55, h * 0.35, w * 0.50, h * 0.48)
      ..quadraticBezierTo(w * 0.46, h * 0.36, w * 0.40, h * 0.46)
      // Lọn trái
      ..quadraticBezierTo(w * 0.36, h * 0.38, w * 0.30, h * 0.45)
      ..quadraticBezierTo(w * 0.26, h * 0.40, w * 0.22, h * 0.46)
      ..close();
    canvas.drawPath(bangsPath, bangsPaint);

    // Vệt bóng sáng highlight trên đỉnh tóc
    final hairGleam = Path()
      ..moveTo(w * 0.35, h * 0.24)
      ..quadraticBezierTo(w * 0.50, h * 0.20, w * 0.65, h * 0.24)
      ..quadraticBezierTo(w * 0.50, h * 0.22, w * 0.35, h * 0.24)
      ..close();
    canvas.drawPath(hairGleam, hairHighlightPaint);

    // 6. Lông mày anime nhỏ xinh
    final browPaint = Paint()
      ..color = const Color(0xFF382318)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.8
      ..strokeCap = StrokeCap.round;
    final leftBrow = Path()
      ..moveTo(w * 0.34, h * 0.41)
      ..quadraticBezierTo(w * 0.40, h * 0.39, w * 0.44, h * 0.41);
    final rightBrow = Path()
      ..moveTo(w * 0.56, h * 0.41)
      ..quadraticBezierTo(w * 0.60, h * 0.39, w * 0.66, h * 0.41);
    canvas.drawPath(leftBrow, browPaint);
    canvas.drawPath(rightBrow, browPaint);

    // 7. Đôi mắt Anime long lanh, to tròn, rạng rỡ (Big sparkling anime eyes)
    final eyeWhite = Paint()..color = Colors.white;
    final eyeBlack = Paint()..color = const Color(0xFF1E1B18);
    final eyeIris = Paint()..color = const Color(0xFF3B2516);

    // Mắt trái
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.39, h * 0.49), width: w * 0.12, height: h * 0.13), eyeWhite);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.39, h * 0.49), width: w * 0.10, height: h * 0.12), eyeIris);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.39, h * 0.48), width: w * 0.07, height: h * 0.08), eyeBlack);
    // Đốm sáng phản chiếu mắt (Double Catchlights)
    canvas.drawCircle(Offset(w * 0.37, h * 0.46), w * 0.022, Paint()..color = Colors.white);
    canvas.drawCircle(Offset(w * 0.41, h * 0.51), w * 0.010, Paint()..color = Colors.white);
    // Mi trên đậm nét
    final lashPaint = Paint()
      ..color = const Color(0xFF1E1B18)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.4
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(Rect.fromCenter(center: Offset(w * 0.39, h * 0.47), width: w * 0.13, height: h * 0.10), 3.4, 2.5, false, lashPaint);

    // Mắt phải
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.61, h * 0.49), width: w * 0.12, height: h * 0.13), eyeWhite);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.61, h * 0.49), width: w * 0.10, height: h * 0.12), eyeIris);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.61, h * 0.48), width: w * 0.07, height: h * 0.08), eyeBlack);
    // Đốm sáng phản chiếu mắt
    canvas.drawCircle(Offset(w * 0.59, h * 0.46), w * 0.022, Paint()..color = Colors.white);
    canvas.drawCircle(Offset(w * 0.63, h * 0.51), w * 0.010, Paint()..color = Colors.white);
    canvas.drawArc(Rect.fromCenter(center: Offset(w * 0.61, h * 0.47), width: w * 0.13, height: h * 0.10), 3.5, 2.5, false, lashPaint);

    // 8. Đôi má ửng hồng phấn siêu đáng yêu (Anime blush)
    final blushPaint = Paint()..color = const Color(0xFFFF7A85).withValues(alpha: 0.55);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.33, h * 0.56), width: w * 0.11, height: h * 0.05), blushPaint);
    canvas.drawOval(Rect.fromCenter(center: Offset(w * 0.67, h * 0.56), width: w * 0.11, height: h * 0.05), blushPaint);

    // 9. Nụ cười tươi hở răng/lưỡi vui vẻ chuẩn mẫu
    final mouthCavity = Paint()..color = const Color(0xFF991B1B);
    final tonguePaint = Paint()..color = const Color(0xFFF87171);
    final mouthPath = Path()
      ..moveTo(w * 0.43, h * 0.58)
      ..quadraticBezierTo(w * 0.50, h * 0.68, w * 0.57, h * 0.58)
      ..close();
    canvas.drawPath(mouthPath, mouthCavity);

    // Lưỡi hồng trong miệng
    final tonguePath = Path()
      ..moveTo(w * 0.46, h * 0.62)
      ..quadraticBezierTo(w * 0.50, h * 0.67, w * 0.54, h * 0.62)
      ..close();
    canvas.drawPath(tonguePath, tonguePaint);

    // Viền môi mỏng
    final lipPaint = Paint()
      ..color = const Color(0xFF7F1D1D)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.4
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(Rect.fromCenter(center: Offset(w * 0.50, h * 0.58), width: w * 0.14, height: h * 0.09), 0.2, math.pi - 0.4, false, lipPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
