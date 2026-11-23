import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' show PointMode;
import 'package:flutter/material.dart';
import '../theme/app_colors.dart';

enum WeatherCardType { sunny, rain, cloudy, storm }

/// Chuẩn hoá chuỗi condition/description từ API thời tiết thành [WeatherCardType].
WeatherCardType resolveWeatherCardType(String? condition, {String? description}) {
  final combined = '${condition ?? ''} ${description ?? ''}'.trim().toLowerCase();
  if (combined.isEmpty) return WeatherCardType.cloudy;
  if (combined.contains('storm') ||
      combined.contains('thunder') ||
      combined.contains('dông') ||
      combined.contains('sấm')) {
    return WeatherCardType.storm;
  }
  if (combined.contains('rain') ||
      combined.contains('drizzle') ||
      combined.contains('shower') ||
      combined.contains('mưa')) {
    return WeatherCardType.rain;
  }
  if (combined.contains('clear') ||
      combined.contains('sun') ||
      combined.contains('nắng') ||
      combined.contains('quang')) {
    return WeatherCardType.sunny;
  }
  return WeatherCardType.cloudy;
}

List<Color> weatherCardGradientColors(WeatherCardType type) {
  switch (type) {
    case WeatherCardType.sunny:
      return kWeatherSunnyColors;
    case WeatherCardType.rain:
      return kWeatherRainColors;
    case WeatherCardType.cloudy:
      return kWeatherCloudyColors;
    case WeatherCardType.storm:
      return kWeatherStormColors;
  }
}

// ---------------------------------------------------------------------------
// Shared deterministic procedural helpers (zero Random in paint(), zero seam)
// ---------------------------------------------------------------------------

double _frac(double x) => x - x.floorToDouble();

/// Hash tất định trả về [0, 1) theo chỉ số để tái lập cùng khung hình tại cùng t.
double _hash01(int i, [int salt = 0]) {
  var h = (i * 374761393 + salt * 668265263) & 0x7fffffff;
  h = ((h ^ (h >> 13)) * 1274126177) & 0x7fffffff;
  return ((h ^ (h >> 16)) & 0xffff) / 65535.0;
}

/// Sóng sin tuần hoàn chu kỳ 1 với tần số nguyên [m] đảm bảo f(0) == f(1).
double _wave(double t, int m, [double phase = 0.0]) =>
    math.sin(2.0 * math.pi * (m * t + phase));

/// Widget nền thời tiết động 60 FPS thuần Flutter cho thẻ thời tiết Trang chủ.
/// Dùng 1 AnimationController tuần hoàn 24s với hệ số nguyên k để nối vòng 1.0 -> 0.0 mượt 0% giật.
/// Tự động dừng ở [_staticT] trong môi trường test hoặc reduce-motion để `pumpAndSettle()` kết thúc tức thì.
class AnimatedWeatherBackground extends StatefulWidget {
  final WeatherCardType type;
  final bool animate;

  const AnimatedWeatherBackground({
    super.key,
    required this.type,
    this.animate = true,
  });

  @override
  State<AnimatedWeatherBackground> createState() => _AnimatedWeatherBackgroundState();
}

class _AnimatedWeatherBackgroundState extends State<AnimatedWeatherBackground>
    with SingleTickerProviderStateMixin {
  static const double _staticT = 0.35;

  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 24),
  );

  int _switchRevision = 0;

  bool get _isWidgetTest =>
      WidgetsBinding.instance.runtimeType.toString().contains('TestWidgetsFlutterBinding');

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncAnimationState();
  }

  @override
  void didUpdateWidget(covariant AnimatedWeatherBackground oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.type != widget.type) {
      _switchRevision++;
    }
    if (oldWidget.animate != widget.animate) {
      _syncAnimationState();
    }
  }

  void _syncAnimationState() {
    final shouldAnimate = widget.animate &&
        !MediaQuery.disableAnimationsOf(context) &&
        !_isWidgetTest;
    if (shouldAnimate) {
      if (!_controller.isAnimating) {
        _controller.repeat();
      }
    } else {
      _controller
        ..stop()
        ..value = _staticT;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  CustomPainter _buildPainter(WeatherCardType type) {
    switch (type) {
      case WeatherCardType.rain:
        return WeatherRainCardPainter(animation: _controller);
      case WeatherCardType.storm:
        return WeatherStormCardPainter(animation: _controller);
      case WeatherCardType.sunny:
        return WeatherSunnyCardPainter(animation: _controller);
      case WeatherCardType.cloudy:
        return WeatherCloudyCardPainter(animation: _controller);
    }
  }

  @override
  Widget build(BuildContext context) {
    return RepaintBoundary(
      child: AnimatedSwitcher(
        duration: const Duration(milliseconds: 300),
        child: KeyedSubtree(
          key: ValueKey('${widget.type.name}_$_switchRevision'),
          child: CustomPaint(
            isComplex: true,
            willChange: widget.animate,
            painter: _buildPainter(widget.type),
            size: Size.infinite,
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// 1. MƯA (Atmospheric Rain: 3 parallax layers x 3 alpha buckets + wind gusts + mist + crown splashes)
// ---------------------------------------------------------------------------

class _RainLayerConfig {
  final int count;
  final int kMin;
  final int kMax;
  final double minLen;
  final double maxLen;
  final double strokeWidth;
  final double baseSlope;
  final double gustFactor;
  final List<double> alphas;
  final int salt;

  const _RainLayerConfig({
    required this.count,
    required this.kMin,
    required this.kMax,
    required this.minLen,
    required this.maxLen,
    required this.strokeWidth,
    required this.baseSlope,
    required this.gustFactor,
    required this.alphas,
    required this.salt,
  });
}

class _RainLayerBuffers {
  final _RainLayerConfig config;
  final List<Float32List> bucketPoints;
  final List<int> bucketCounts;
  final List<Paint> bucketPaints;

  _RainLayerBuffers(this.config, Color baseColor)
      : bucketPoints = List.generate(3, (_) => Float32List(config.count * 4)),
        bucketCounts = List.filled(3, 0),
        bucketPaints = List.generate(
          3,
          (b) => Paint()
            ..strokeCap = StrokeCap.round
            ..strokeWidth = config.strokeWidth
            ..color = baseColor.withValues(alpha: config.alphas[b]),
        );
}

void _paintBucketedRain(
  Canvas canvas,
  Size size,
  double t,
  double gust,
  List<_RainLayerBuffers> layers,
) {
  final double w = size.width;
  final double h = size.height;

  for (int li = 0; li < layers.length; li++) {
    final layer = layers[li];
    final cfg = layer.config;
    final double slant = cfg.baseSlope + gust * cfg.gustFactor;

    for (int b = 0; b < 3; b++) {
      layer.bucketCounts[b] = 0;
    }

    for (int i = 0; i < cfg.count; i++) {
      final int b = (_hash01(i, cfg.salt) * 3.0).floor().clamp(0, 2);
      final int kRange = (cfg.kMax - cfg.kMin + 1);
      final int k = cfg.kMin + (_hash01(i, cfg.salt + 17) * kRange).floor();
      final double len = cfg.minLen + _hash01(i, cfg.salt + 31) * (cfg.maxLen - cfg.minLen);
      final double y0 = _hash01(i, cfg.salt + 47);
      final double x0 = _hash01(i, cfg.salt + 61);

      final double yy = -len + _frac(y0 + k * t) * (h + 2.0 * len);
      double xx = (x0 * w + slant * yy) % w;
      if (xx < 0) xx += w;

      final int idx = layer.bucketCounts[b] * 4;
      final buf = layer.bucketPoints[b];
      buf[idx] = xx;
      buf[idx + 1] = yy;
      buf[idx + 2] = xx - slant * len;
      buf[idx + 3] = yy - len;
      layer.bucketCounts[b]++;
    }

    for (int b = 0; b < 3; b++) {
      final int count = layer.bucketCounts[b];
      if (count == 0) continue;
      canvas.drawRawPoints(
        PointMode.lines,
        Float32List.sublistView(layer.bucketPoints[b], 0, count * 4),
        layer.bucketPaints[b],
      );
    }
  }
}

/// Painter hiệu ứng mưa khí quyển: 3 tầng parallax phá tính đồng đều, gió giật tự nhiên,
/// sương ẩm mờ ở chân thẻ và sóng nước loang kèm giọt bắn parabol.
class WeatherRainCardPainter extends CustomPainter {
  final Animation<double> animation;

  static const List<_RainLayerConfig> _configs = [
    _RainLayerConfig(
      count: 42,
      kMin: 30,
      kMax: 42,
      minLen: 7,
      maxLen: 12,
      strokeWidth: 0.85,
      baseSlope: 0.12,
      gustFactor: 0.55,
      alphas: [0.14, 0.21, 0.28],
      salt: 101,
    ),
    _RainLayerConfig(
      count: 32,
      kMin: 44,
      kMax: 60,
      minLen: 13,
      maxLen: 21,
      strokeWidth: 1.25,
      baseSlope: 0.18,
      gustFactor: 0.85,
      alphas: [0.24, 0.35, 0.46],
      salt: 202,
    ),
    _RainLayerConfig(
      count: 18,
      kMin: 64,
      kMax: 82,
      minLen: 20,
      maxLen: 32,
      strokeWidth: 1.75,
      baseSlope: 0.24,
      gustFactor: 1.15,
      alphas: [0.38, 0.52, 0.68],
      salt: 303,
    ),
  ];

  final List<_RainLayerBuffers> _layers =
      _configs.map((c) => _RainLayerBuffers(c, const Color(0xFFE2F1FF))).toList();

  final Paint _groundHazePaint = Paint();
  final Paint _mistGlowPaint = Paint();
  final Paint _ripplePaint = Paint()..style = PaintingStyle.stroke;
  final Paint _splashPaint = Paint()
    ..strokeCap = StrokeCap.round
    ..strokeWidth = 1.6
    ..color = const Color(0x88E2F1FF);
  final Float32List _splashPoints = Float32List(7 * 3 * 2);

  Size? _cachedSize;

  WeatherRainCardPainter({required this.animation}) : super(repaint: animation);

  void _ensureSizeCache(Size size) {
    if (_cachedSize == size) return;
    _cachedSize = size;

    _groundHazePaint.shader = const LinearGradient(
      begin: Alignment.topCenter,
      end: Alignment.bottomCenter,
      colors: [
        Color(0x00A5C8E4),
        Color(0x16A5C8E4),
        Color(0x33CFE6F7),
      ],
      stops: [0.45, 0.78, 1.0],
    ).createShader(Offset.zero & size);

    _mistGlowPaint.shader = RadialGradient(
      colors: [
        Colors.white.withValues(alpha: 0.13),
        Colors.white.withValues(alpha: 0.04),
        Colors.white.withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.55, 1.0],
    ).createShader(
      Rect.fromCenter(
        center: Offset(size.width * 0.68, size.height * 0.18),
        width: size.width * 0.85,
        height: size.height * 0.9,
      ),
    );
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureSizeCache(size);

    final double t = animation.value;
    final double gust = 0.055 * _wave(t, 1) + 0.025 * _wave(t, 3, 0.31);

    // 1. Khí quyển ẩm & sương mù trôi nhẹ
    canvas.drawRect(Offset.zero & size, _groundHazePaint);

    final double mistDx = _wave(t, 1, 0.12) * 16.0;
    final double mistDy = _wave(t, 2, 0.4) * 4.0;
    canvas.save();
    canvas.translate(mistDx, mistDy);
    canvas.drawRect(Offset.zero & size, _mistGlowPaint);
    canvas.restore();

    // 2. 3 tầng mưa parallax + gió giật
    _paintBucketedRain(canvas, size, t, gust, _layers);

    // 3. Sóng nước loang & hạt bắn parabol ở chân thẻ
    const int rippleCount = 7;
    int splashIdx = 0;
    for (int i = 0; i < rippleCount; i++) {
      final int k = 5 + (i % 3);
      final double p = _frac(_hash01(i, 701) + k * t);
      final double fade = (1.0 - p) * (1.0 - p);
      if (fade <= 0.02) continue;

      final double cx = size.width * (0.12 + 0.78 * _hash01(i, 709));
      final double cy = size.height * (0.85 + 0.09 * _hash01(i, 719));
      final double rx = 3.5 + p * (14.0 + (i % 2) * 5.0);
      final double ry = rx * 0.28;

      _ripplePaint
        ..strokeWidth = 1.35 * (1.0 - 0.55 * p)
        ..color = const Color(0xFFD6ECFF).withValues(alpha: fade * 0.44);
      canvas.drawOval(
        Rect.fromCenter(center: Offset(cx, cy), width: rx * 2.0, height: ry * 2.0),
        _ripplePaint,
      );

      // Giọt bắn hình vương miện nhỏ trong nửa đầu chu kỳ ripple
      if (p < 0.55) {
        final double u = p / 0.55;
        for (int s = 0; s < 3; s++) {
          final double vx = (s - 1) * (6.0 + _hash01(i * 3 + s, 733) * 4.0);
          final double vy = 10.0 + _hash01(i * 3 + s, 743) * 5.0;
          final double sx = cx + vx * u;
          final double sy = cy - (vy * u - 11.0 * u * u);
          _splashPoints[splashIdx++] = sx;
          _splashPoints[splashIdx++] = sy;
        }
      }
    }

    if (splashIdx > 0) {
      canvas.drawRawPoints(
        PointMode.points,
        Float32List.sublistView(_splashPoints, 0, splashIdx),
        _splashPaint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant WeatherRainCardPainter oldDelegate) =>
      oldDelegate.animation != animation;
}

// ---------------------------------------------------------------------------
// 2. DÔNG BÃO (Storm: Midpoint-displacement lightning variants + cloud illumination + heavy gust rain)
// ---------------------------------------------------------------------------

class _LightningVariant {
  final Path mainPath;
  final Path branchPath;
  final Offset origin;

  const _LightningVariant({
    required this.mainPath,
    required this.branchPath,
    required this.origin,
  });
}

/// Painter hiệu ứng dông bão: mưa dông nghiêng mạnh theo gió giật, mây bão tối cuộn trôi,
/// 3 biến thể tia sét midpoint-displacement và hiệu ứng sét chiếu sáng nội mây.
class WeatherStormCardPainter extends CustomPainter {
  final Animation<double> animation;

  static const List<_RainLayerConfig> _configs = [
    _RainLayerConfig(
      count: 44,
      kMin: 40,
      kMax: 54,
      minLen: 9,
      maxLen: 15,
      strokeWidth: 0.95,
      baseSlope: 0.22,
      gustFactor: 0.75,
      alphas: [0.16, 0.24, 0.32],
      salt: 401,
    ),
    _RainLayerConfig(
      count: 34,
      kMin: 58,
      kMax: 76,
      minLen: 15,
      maxLen: 24,
      strokeWidth: 1.4,
      baseSlope: 0.28,
      gustFactor: 1.1,
      alphas: [0.28, 0.40, 0.52],
      salt: 502,
    ),
    _RainLayerConfig(
      count: 20,
      kMin: 80,
      kMax: 100,
      minLen: 22,
      maxLen: 34,
      strokeWidth: 1.9,
      baseSlope: 0.34,
      gustFactor: 1.4,
      alphas: [0.42, 0.58, 0.74],
      salt: 603,
    ),
  ];

  final List<_RainLayerBuffers> _layers =
      _configs.map((c) => _RainLayerBuffers(c, const Color(0xFFEDE9FE))).toList();

  final Paint _stormCloudPaint = Paint();
  final Paint _cloudIllumPaint = Paint();
  final Paint _flashBgPaint = Paint();
  final Paint _boltAuraPaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 9.0;
  final Paint _boltMidGlowPaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 4.2;
  final Paint _boltCorePaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 1.6;

  Size? _cachedSize;
  Shader? _unitCloudShader;
  List<_LightningVariant> _bolts = const [];

  WeatherStormCardPainter({required this.animation}) : super(repaint: animation);

  List<Offset> _subdivideBolt(int seed, Offset a, Offset b, double disp, int depth) {
    if (depth == 0) return [a, b];
    final Offset midBase = Offset.lerp(a, b, 0.5)!;
    final Offset delta = b - a;
    final double dist = delta.distance;
    if (dist <= 0.001) return [a, b];
    final Offset normal = Offset(-delta.dy / dist, delta.dx / dist);
    final double offset = (_hash01(seed + depth * 13, 881) - 0.5) * 2.0 * disp;
    final Offset mid = midBase + normal * offset;
    return [
      ..._subdivideBolt(seed * 2 + 1, a, mid, disp * 0.55, depth - 1),
      ..._subdivideBolt(seed * 2 + 2, mid, b, disp * 0.55, depth - 1).skip(1),
    ];
  }

  _LightningVariant _buildBoltVariant(Size size, int variantIdx) {
    final double startX = size.width * (0.64 + 0.11 * variantIdx);
    final Offset p0 = Offset(startX, size.height * 0.02);
    final Offset p1 = Offset(
      startX - 18.0 + (variantIdx - 1) * 8.0,
      size.height * (0.72 + (variantIdx % 2) * 0.12),
    );
    final List<Offset> pts = _subdivideBolt(900 + variantIdx * 37, p0, p1, 14.0, 3);
    final Path mainPath = Path()..moveTo(pts.first.dx, pts.first.dy);
    for (int i = 1; i < pts.length; i++) {
      mainPath.lineTo(pts[i].dx, pts[i].dy);
    }

    // Nhánh phụ rẽ từ khoảng 40% thân sét
    final Offset branchStart = pts[pts.length ~/ 2];
    final Offset branchEnd = branchStart + Offset(-24.0 - variantIdx * 4.0, size.height * 0.24);
    final List<Offset> bPts = _subdivideBolt(1200 + variantIdx * 53, branchStart, branchEnd, 7.0, 2);
    final Path branchPath = Path()..moveTo(bPts.first.dx, bPts.first.dy);
    for (int i = 1; i < bPts.length; i++) {
      branchPath.lineTo(bPts[i].dx, bPts[i].dy);
    }

    return _LightningVariant(mainPath: mainPath, branchPath: branchPath, origin: p0);
  }

  void _ensureSizeCache(Size size) {
    if (_cachedSize == size) return;
    _cachedSize = size;
    _unitCloudShader ??= const RadialGradient(
      colors: [
        Color(0x40120B24),
        Color(0x1E120B24),
        Color(0x00120B24),
      ],
      stops: [0.0, 0.55, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));
    _stormCloudPaint.shader = _unitCloudShader;

    _bolts = List.generate(3, (i) => _buildBoltVariant(size, i));
  }

  /// Envelope chớp tự nhiên: 1 đỉnh chính + 2 đỉnh phụ suy giảm, bằng 0 ở 2 biên [0, 1].
  double _flashEnvelope(double u) {
    if (u <= 0.0 || u >= 1.0) return 0.0;
    double g(double c, double w) {
      final double d = (u - c) / w;
      return math.exp(-d * d);
    }

    return (g(0.14, 0.07) + 0.65 * g(0.42, 0.09) + 0.28 * g(0.72, 0.13)).clamp(0.0, 1.0);
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureSizeCache(size);

    final double t = animation.value;
    final double gust = 0.08 * _wave(t, 1) + 0.04 * _wave(t, 4, 0.2);

    // 1. Mây bão tối cuộn trôi ở tầng trên
    final double wrapW = size.width + 180.0;
    for (int i = 0; i < 4; i++) {
      final double cx = _frac(i / 4.0 + t) * wrapW - 90.0;
      final double cy = size.height * (0.12 + (i % 2) * 0.12);
      canvas.save();
      canvas.translate(cx, cy);
      canvas.scale(78.0, 34.0);
      canvas.drawCircle(Offset.zero, 1.0, _stormCloudPaint);
      canvas.restore();
    }

    // 2. Xác định sự kiện chớp sét hiện tại (3 sự kiện trải đều, cách xa biên t=0/t=1)
    const List<List<double>> windows = [
      [0.06, 0.15],
      [0.41, 0.50],
      [0.74, 0.84],
    ];
    int activeVariant = -1;
    double flash = 0.0;
    for (int i = 0; i < windows.length; i++) {
      final double start = windows[i][0];
      final double end = windows[i][1];
      if (t >= start && t <= end) {
        activeVariant = i;
        flash = _flashEnvelope((t - start) / (end - start));
        break;
      }
    }

    // Ánh sáng nội mây nhẹ giữa các cơn sét + chiếu sáng bừng khi sét đánh
    final double cloudFlicker = (0.04 + 0.03 * _wave(t, 7, 0.15)).clamp(0.0, 0.08);
    if (flash > 0.01 && activeVariant >= 0) {
      final Offset origin = _bolts[activeVariant].origin;
      _cloudIllumPaint.shader = RadialGradient(
        colors: [
          const Color(0xFFF3E8FF).withValues(alpha: flash * 0.34),
          const Color(0xFFC084FC).withValues(alpha: flash * 0.14),
          const Color(0x00C084FC),
        ],
        stops: const [0.0, 0.45, 1.0],
      ).createShader(Rect.fromCircle(center: origin, radius: size.width * 0.55));
      canvas.drawRect(Offset.zero & size, _cloudIllumPaint);

      _flashBgPaint.color = const Color(0xFFE9D5FF).withValues(alpha: flash * 0.12);
      canvas.drawRect(Offset.zero & size, _flashBgPaint);
    } else if (cloudFlicker > 0.02) {
      _flashBgPaint.color = const Color(0xFFC4B5FD).withValues(alpha: cloudFlicker * 0.45);
      canvas.drawRect(
        Rect.fromLTWH(size.width * 0.45, 0, size.width * 0.55, size.height * 0.45),
        _flashBgPaint,
      );
    }

    // 3. Mưa dông nghiêng mạnh theo gió giật
    _paintBucketedRain(canvas, size, t, gust, _layers);

    // 4. Vẽ tia sét 3 lớp glow (không MaskFilter.blur)
    if (flash > 0.02 && activeVariant >= 0) {
      final bolt = _bolts[activeVariant];
      _boltAuraPaint.color = const Color(0xFFC084FC).withValues(alpha: flash * 0.22);
      _boltMidGlowPaint.color = const Color(0xFFE9D5FF).withValues(alpha: flash * 0.52);
      _boltCorePaint.color = const Color(0xFFFFFFFF).withValues(alpha: flash * 0.96);

      canvas.drawPath(bolt.mainPath, _boltAuraPaint);
      canvas.drawPath(bolt.branchPath, _boltAuraPaint);
      canvas.drawPath(bolt.mainPath, _boltMidGlowPaint);
      canvas.drawPath(bolt.branchPath, _boltMidGlowPaint);
      canvas.drawPath(bolt.mainPath, _boltCorePaint);
      canvas.drawPath(bolt.branchPath, _boltCorePaint);
    }
  }

  @override
  bool shouldRepaint(covariant WeatherStormCardPainter oldDelegate) =>
      oldDelegate.animation != animation;
}

// ---------------------------------------------------------------------------
// 3. TRỜI NẮNG (Sunny: Volumetric Soft God-Rays + Atmospheric Bloom + Lens Flare + Bokeh/Dust)
// ---------------------------------------------------------------------------

/// Painter hiệu ứng trời nắng tự nhiên: vầng hào quang 2 lớp, dải god-rays hình nêm mềm
/// dao động góc hẹp & thở độc lập, đốm lens flare và hạt bụi nắng Lissajous.
class WeatherSunnyCardPainter extends CustomPainter {
  final Animation<double> animation;

  final Paint _warmWashPaint = Paint();
  final Paint _coronaPaint = Paint();
  final Paint _corePaint = Paint();
  final Paint _godRayPaint = Paint();
  final Paint _flarePaint = Paint();
  final Paint _bokehFillPaint = Paint();
  final Paint _bokehRimPaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeWidth = 1.0;
  final Paint _dustPaint = Paint()
    ..strokeCap = StrokeCap.round
    ..strokeWidth = 2.0
    ..color = const Color(0x55FFF3B0);
  final Float32List _dustPoints = Float32List(18 * 2);

  Size? _cachedSize;
  Path? _cachedWedgePath;
  Shader? _cachedWedgeShader;

  WeatherSunnyCardPainter({required this.animation}) : super(repaint: animation);

  void _ensureSizeCache(Size size) {
    if (_cachedSize == size) return;
    _cachedSize = size;

    final Offset sunCenter = Offset(size.width * 0.87, size.height * 0.20);

    _warmWashPaint.shader = const LinearGradient(
      begin: Alignment.topRight,
      end: Alignment.bottomLeft,
      colors: [
        Color(0x2EFFC857),
        Color(0x0EFF9F1C),
        Color(0x00FF9F1C),
      ],
      stops: [0.0, 0.5, 1.0],
    ).createShader(Offset.zero & size);

    _coronaPaint.shader = RadialGradient(
      colors: [
        const Color(0xFFFFD166).withValues(alpha: 0.44),
        const Color(0xFFFF9F1C).withValues(alpha: 0.16),
        const Color(0xFFFF9F1C).withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.42, 1.0],
    ).createShader(Rect.fromCircle(center: sunCenter, radius: size.height * 1.25));

    _corePaint.shader = RadialGradient(
      colors: [
        const Color(0xFFFFF8D6).withValues(alpha: 0.78),
        const Color(0xFFFFD166).withValues(alpha: 0.24),
        const Color(0xFFFFCA3A).withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.45, 1.0],
    ).createShader(Rect.fromCircle(center: sunCenter, radius: 38.0));

    // Hình nêm god-ray chuẩn hướng theo trục +X, sẽ xoay tới hướng tỏa nắng bằng canvas.rotate
    final double rayLen = size.width * 0.85;
    _cachedWedgePath = Path()
      ..moveTo(10.0, -5.0)
      ..lineTo(rayLen, -32.0)
      ..lineTo(rayLen, 32.0)
      ..lineTo(10.0, 5.0)
      ..close();

    _cachedWedgeShader = const LinearGradient(
      begin: Alignment.centerLeft,
      end: Alignment.centerRight,
      colors: [
        Color(0x38FFE8A3),
        Color(0x16FFD166),
        Color(0x00FFD166),
      ],
      stops: [0.0, 0.45, 1.0],
    ).createShader(Rect.fromLTWH(10.0, -32.0, rayLen - 10.0, 64.0));
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureSizeCache(size);

    final double t = animation.value;
    final Offset sunCenter = Offset(size.width * 0.87, size.height * 0.20);
    final double breathe = 1.0 + 0.06 * _wave(t, 4);

    // 1. Ánh nắng ấm phủ toàn nền
    canvas.drawRect(Offset.zero & size, _warmWashPaint);

    // 2. Vầng nhật hoa thở êm
    canvas.save();
    canvas.translate(sunCenter.dx, sunCenter.dy);
    canvas.scale(breathe);
    canvas.translate(-sunCenter.dx, -sunCenter.dy);
    canvas.drawCircle(sunCenter, size.height * 1.25, _coronaPaint);
    canvas.restore();

    // 3. 7 dải god-rays hình nêm mềm dao động góc hẹp & thở độ sáng độc lập (không xoay 360°)
    const List<double> baseAngles = [2.15, 2.34, 2.52, 2.71, 2.89, 3.07, 3.24];
    for (int i = 0; i < baseAngles.length; i++) {
      final int m = (i % 3) + 1;
      final double phase = _hash01(i, 911);
      final double sway = 0.045 * _wave(t, 1, phase);
      final double intensity = 0.55 + 0.45 * _wave(t, m, phase);
      final double widthScale = 0.75 + 0.45 * _hash01(i, 919);

      canvas.save();
      canvas.translate(sunCenter.dx, sunCenter.dy);
      canvas.rotate(baseAngles[i] + sway);
      canvas.scale(1.0, widthScale);
      _godRayPaint
        ..shader = _cachedWedgeShader
        ..color = Colors.white.withValues(alpha: intensity * 0.85);
      canvas.drawPath(_cachedWedgePath!, _godRayPaint);
      canvas.restore();
    }

    // 4. Lõi mặt trời rực ấm
    canvas.drawCircle(sunCenter, 38.0, _corePaint);

    // 5. 3 đốm lens flare nhẹ dọc trục chiếu từ mặt trời về góc dưới trái
    final Offset axis = Offset(size.width * 0.25, size.height * 0.85) - sunCenter;
    const List<double> flareT = [0.24, 0.46, 0.70];
    const List<double> flareR = [14.0, 22.0, 10.0];
    for (int i = 0; i < flareT.length; i++) {
      final Offset center = sunCenter +
          axis * flareT[i] +
          Offset(_wave(t, 2, i * 0.25) * 3.0, _wave(t, 1, i * 0.3) * 2.0);
      final double alpha = 0.055 + 0.025 * _wave(t, 3, i * 0.2);
      _flarePaint.color = const Color(0xFFFFE599).withValues(alpha: alpha);
      canvas.drawCircle(center, flareR[i], _flarePaint);
    }

    // 6. Bokeh viền sáng trôi nhẹ
    const int bokehCount = 7;
    for (int i = 0; i < bokehCount; i++) {
      final int cycles = (i % 2) + 1;
      final double p = _frac(_hash01(i, 941) + cycles * t);
      final double bx = size.width * (0.34 + 0.58 * _hash01(i, 947)) +
          _wave(t, 2, i * 0.17) * 7.0;
      final double by = size.height * (1.06 - 1.12 * p);
      final double fade = math.sin(p * math.pi);
      if (fade <= 0.05) continue;
      final double r = 3.2 + (i % 3) * 2.2;
      final Offset c = Offset(bx, by);
      _bokehFillPaint.color = const Color(0xFFFFE8A3).withValues(alpha: fade * 0.08);
      _bokehRimPaint.color = const Color(0xFFFFF3B0).withValues(alpha: fade * 0.20);
      canvas.drawCircle(c, r, _bokehFillPaint);
      canvas.drawCircle(c, r, _bokehRimPaint);
    }

    // 7. 18 hạt bụi nắng Lissajous lơ lửng
    for (int i = 0; i < 18; i++) {
      final double phi = _hash01(i, 967);
      final double dx = size.width * (0.28 + 0.68 * _hash01(i, 971)) + _wave(t, 2, phi) * 8.0;
      final double dy = size.height * (0.12 + 0.78 * _hash01(i, 977)) + _wave(t, 3, phi * 1.3) * 5.0;
      _dustPoints[i * 2] = dx;
      _dustPoints[i * 2 + 1] = dy;
    }
    canvas.drawRawPoints(PointMode.points, _dustPoints, _dustPaint);
  }

  @override
  bool shouldRepaint(covariant WeatherSunnyCardPainter oldDelegate) =>
      oldDelegate.animation != animation;
}

// ---------------------------------------------------------------------------
// 4. NHIỀU MÂY (Cloudy: Multi-lobe Volumetric Clouds with 3D Shading + 3-layer Parallax)
// ---------------------------------------------------------------------------

class _CloudPuffOffset {
  final double dx;
  final double dy;
  final double rx;
  final double ry;
  final int tone; // 0 = highlight top, 1 = mid body, 2 = cool shadow base

  const _CloudPuffOffset(this.dx, this.dy, this.rx, this.ry, this.tone);
}

/// Painter hiệu ứng nhiều mây: cụm mây đa khối chồng lấn (6 puff/cụm) với shading sáng-tối
/// tạo thể khối 3D giả, trôi 3 tầng parallax mượt và biến dạng thở nhẹ.
class WeatherCloudyCardPainter extends CustomPainter {
  final Animation<double> animation;

  static const List<_CloudPuffOffset> _clusterPuffs = [
    _CloudPuffOffset(-34, 4, 34, 20, 2),
    _CloudPuffOffset(32, 6, 32, 19, 2),
    _CloudPuffOffset(0, 8, 42, 22, 2),
    _CloudPuffOffset(-18, -6, 30, 22, 1),
    _CloudPuffOffset(16, -4, 28, 20, 1),
    _CloudPuffOffset(0, -14, 26, 20, 0),
  ];

  final List<Paint> _farPaints = [];
  final List<Paint> _midPaints = [];
  final List<Paint> _nearPaints = [];
  final Paint _skyGlowPaint = Paint();
  Size? _cachedSize;

  WeatherCloudyCardPainter({required this.animation}) : super(repaint: animation) {
    _initLayerPaints(_farPaints, 0.11);
    _initLayerPaints(_midPaints, 0.16);
    _initLayerPaints(_nearPaints, 0.22);
  }

  void _initLayerPaints(List<Paint> target, double baseAlpha) {
    // 0: đỉnh sáng, 1: thân mây trung tính, 2: đáy mây hơi trầm tạo chiều sâu khối
    final List<Color> tones = [
      Colors.white.withValues(alpha: baseAlpha),
      const Color(0xFFE2E8F0).withValues(alpha: baseAlpha * 0.85),
      const Color(0xFF94A3B8).withValues(alpha: baseAlpha * 0.65),
    ];

    for (final c in tones) {
      final Shader toneShader = RadialGradient(
        colors: [
          c,
          c.withValues(alpha: c.a * 0.52),
          c.withValues(alpha: 0.0),
        ],
        stops: const [0.0, 0.52, 1.0],
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));
      target.add(Paint()..shader = toneShader);
    }
  }

  void _ensureSizeCache(Size size) {
    if (_cachedSize == size) return;
    _cachedSize = size;
    _skyGlowPaint.shader = const RadialGradient(
      colors: [
        Color(0x20F8FAFC),
        Color(0x0AF8FAFC),
        Color(0x00F8FAFC),
      ],
      stops: [0.0, 0.5, 1.0],
    ).createShader(
      Rect.fromCircle(
        center: Offset(size.width * 0.78, size.height * 0.18),
        radius: size.width * 0.55,
      ),
    );
  }

  void _drawCloudCluster(
    Canvas canvas,
    Offset center,
    double scale,
    double t,
    int seed,
    List<Paint> paints,
  ) {
    for (int p = 0; p < _clusterPuffs.length; p++) {
      final puff = _clusterPuffs[p];
      final double breathe = 1.0 + 0.035 * _wave(t, 2, (seed + p) * 0.19);
      canvas.save();
      canvas.translate(center.dx + puff.dx * scale, center.dy + puff.dy * scale);
      canvas.scale(puff.rx * scale * breathe, puff.ry * scale * breathe);
      canvas.drawCircle(Offset.zero, 1.0, paints[puff.tone]);
      canvas.restore();
    }
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureSizeCache(size);

    final double t = animation.value;

    // 1. Ánh sáng dịu xuyên qua tầng mây
    canvas.drawRect(Offset.zero & size, _skyGlowPaint);

    final double wrapW = size.width + 240.0;

    // 2. Tầng xa (k = 1, nhỏ & mờ)
    for (int i = 0; i < 3; i++) {
      final double cx = _frac(i / 3.0 + t) * wrapW - 120.0;
      final double cy = size.height * (0.20 + (i % 2) * 0.14);
      _drawCloudCluster(canvas, Offset(cx, cy), 0.72, t, i * 11, _farPaints);
    }

    // 3. Tầng giữa (k = 2)
    for (int i = 0; i < 3; i++) {
      final double cx = _frac(i / 3.0 + 0.22 + 2.0 * t) * wrapW - 120.0;
      final double cy = size.height * (0.45 + (i % 2) * 0.16);
      _drawCloudCluster(canvas, Offset(cx, cy), 0.92, t, 30 + i * 13, _midPaints);
    }

    // 4. Tầng gần (k = 3, lớn & rõ khối nhất)
    for (int i = 0; i < 2; i++) {
      final double cx = _frac(i / 2.0 + 0.45 + 3.0 * t) * wrapW - 120.0;
      final double cy = size.height * (0.72 + (i % 2) * 0.12);
      _drawCloudCluster(canvas, Offset(cx, cy), 1.08, t, 60 + i * 17, _nearPaints);
    }
  }

  @override
  bool shouldRepaint(covariant WeatherCloudyCardPainter oldDelegate) =>
      oldDelegate.animation != animation;
}
