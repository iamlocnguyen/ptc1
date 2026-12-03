import 'dart:math' as math;
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import '../theme/app_colors.dart';

enum WeatherCardType { sunny, rain, cloudy, storm }

/// Trạng thái tải GLSL FragmentProgram cho lớp khí quyển thời tiết.
enum WeatherShaderStatus { idle, loading, ready, failed }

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

const Duration kWeatherIconMaxAge = Duration(minutes: 30);

/// Trả true nếu giờ địa phương thuộc ban đêm (18:00–05:59).
bool isNightByClock(DateTime now) {
  final int h = now.toLocal().hour;
  return h >= 18 || h < 6;
}

/// Quyết định chế độ ban đêm cho thẻ thời tiết:
/// - Chỉ tin hậu tố `d`/`n` của mã icon OpenWeatherMap khi dữ liệu live và còn mới <= 30 phút.
/// - Ngược lại (fallback, dữ liệu cũ/tương lai, icon null/rỗng/sai định dạng) tính theo đồng hồ.
bool resolveIsNight({
  required DateTime now,
  String? icon,
  bool isLive = true,
  DateTime? fetchedAt,
}) {
  final match = RegExp(r'^\d{2}([dn])$').firstMatch(icon?.trim().toLowerCase() ?? '');
  final Duration age = fetchedAt == null ? Duration.zero : now.difference(fetchedAt);
  final bool fresh = !age.isNegative && age <= kWeatherIconMaxAge;
  if (isLive && fresh && match != null) {
    return match.group(1) == 'n';
  }
  return isNightByClock(now);
}

List<Color> weatherCardGradientColors(WeatherCardType type, {bool isNight = false}) {
  if (isNight) {
    switch (type) {
      case WeatherCardType.sunny:
        return kWeatherClearNightColors;
      case WeatherCardType.rain:
        return kWeatherRainNightColors;
      case WeatherCardType.cloudy:
        return kWeatherCloudyNightColors;
      case WeatherCardType.storm:
        return kWeatherStormNightColors;
    }
  }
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

/// Quản lý cache và vòng đời [ui.FragmentProgram] cho lớp khí quyển GLSL.
/// Đảm bảo không load lại mỗi frame và tự động fallback an toàn nếu lỗi/test mode.
class WeatherShaderManager {
  WeatherShaderManager._();

  static const String shaderAssetPath = 'shaders/weather_atmosphere.frag';

  static WeatherShaderStatus _status = WeatherShaderStatus.idle;
  static ui.FragmentProgram? _program;
  static Future<ui.FragmentProgram?>? _inFlight;

  static WeatherShaderStatus get status => _status;
  static ui.FragmentProgram? get cachedProgram => _program;

  static Future<ui.FragmentProgram?> load({bool forceFallback = false}) {
    if (forceFallback || _status == WeatherShaderStatus.failed) {
      return Future<ui.FragmentProgram?>.value(null);
    }
    if (_status == WeatherShaderStatus.ready && _program != null) {
      return Future<ui.FragmentProgram?>.value(_program);
    }
    if (_inFlight != null) return _inFlight!;

    _status = WeatherShaderStatus.loading;
    _inFlight = _loadInternal();
    return _inFlight!;
  }

  static Future<ui.FragmentProgram?> _loadInternal() async {
    try {
      final program = await ui.FragmentProgram.fromAsset(shaderAssetPath);
      _program = program;
      _status = WeatherShaderStatus.ready;
      return program;
    } catch (_) {
      _program = null;
      _status = WeatherShaderStatus.failed;
      return null;
    } finally {
      _inFlight = null;
    }
  }

  @visibleForTesting
  static void resetForTesting({WeatherShaderStatus status = WeatherShaderStatus.idle}) {
    _program = null;
    _inFlight = null;
    _status = status;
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

class _StormFlashState {
  final int activeVariant;
  final double intensity;
  final double originNormX;
  final double originNormY;

  const _StormFlashState({
    required this.activeVariant,
    required this.intensity,
    required this.originNormX,
    required this.originNormY,
  });

  static const _StormFlashState none = _StormFlashState(
    activeVariant: -1,
    intensity: 0.0,
    originNormX: 0.72,
    originNormY: 0.04,
  );
}

/// Envelope chớp tự nhiên: 1 đỉnh chính + 2 đỉnh phụ suy giảm, bằng 0 ở 2 biên [0, 1].
double _stormFlashEnvelope(double u) {
  if (u <= 0.0 || u >= 1.0) return 0.0;
  double g(double c, double w) {
    final double d = (u - c) / w;
    return math.exp(-d * d);
  }

  return (g(0.14, 0.07) + 0.62 * g(0.42, 0.09) + 0.26 * g(0.72, 0.13)).clamp(0.0, 1.0);
}

/// Đồng bộ thời điểm & vị trí chớp sét giữa GLSL atmosphere và tia sét Canvas tiền cảnh.
_StormFlashState _computeStormFlash(double rawT) {
  final double t = rawT.clamp(0.0, 1.0);
  const List<List<double>> windows = [
    [0.06, 0.15],
    [0.41, 0.50],
    [0.74, 0.84],
  ];
  for (int i = 0; i < windows.length; i++) {
    final double start = windows[i][0];
    final double end = windows[i][1];
    if (t >= start && t <= end) {
      return _StormFlashState(
        activeVariant: i,
        intensity: _stormFlashEnvelope((t - start) / (end - start)),
        originNormX: 0.64 + 0.11 * i,
        originNormY: 0.04,
      );
    }
  }
  return _StormFlashState.none;
}

/// Widget nền thời tiết động 60 FPS kết hợp Hybrid GLSL Atmospheric Shader + Soft Canvas.
/// Dùng 1 AnimationController tuần hoàn 24s với hệ số nguyên k để nối vòng 1.0 -> 0.0 mượt 0% giật.
/// Tự động dừng ở [_staticT] và dùng Fallback Canvas mềm trong môi trường test hoặc reduce-motion.
class AnimatedWeatherBackground extends StatefulWidget {
  final WeatherCardType type;
  final bool isNight;
  final bool animate;
  final bool enableShader;

  const AnimatedWeatherBackground({
    super.key,
    required this.type,
    this.isNight = false,
    this.animate = true,
    this.enableShader = true,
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
  ui.FragmentShader? _fragmentShader;

  bool get _isWidgetTest =>
      WidgetsBinding.instance.runtimeType.toString().contains('TestWidgetsFlutterBinding');

  @override
  void initState() {
    super.initState();
    _initAtmosphereShader();
  }

  Future<void> _initAtmosphereShader() async {
    if (!widget.enableShader || _isWidgetTest) return;
    final program = await WeatherShaderManager.load();
    if (!mounted || program == null) return;
    try {
      final shader = program.fragmentShader();
      if (!mounted) {
        shader.dispose();
        return;
      }
      setState(() {
        _fragmentShader?.dispose();
        _fragmentShader = shader;
      });
    } catch (_) {
      // Fallback sang Soft Canvas nếu khởi tạo FragmentShader gặp lỗi driver/GPU.
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncAnimationState();
  }

  @override
  void didUpdateWidget(covariant AnimatedWeatherBackground oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.type != widget.type || oldWidget.isNight != widget.isNight) {
      _switchRevision++;
    }
    if (oldWidget.animate != widget.animate) {
      _syncAnimationState();
    }
    if (!oldWidget.enableShader && widget.enableShader && _fragmentShader == null) {
      _initAtmosphereShader();
    } else if (oldWidget.enableShader && !widget.enableShader && _fragmentShader != null) {
      _fragmentShader?.dispose();
      _fragmentShader = null;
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
    _fragmentShader?.dispose();
    _fragmentShader = null;
    _controller.dispose();
    super.dispose();
  }

  CustomPainter _buildForegroundPainter(WeatherCardType type, bool hasShader, bool isNight) {
    switch (type) {
      case WeatherCardType.rain:
        return WeatherRainCardPainter(
          animation: _controller,
          hasAtmosphereShader: hasShader,
          isNight: isNight,
        );
      case WeatherCardType.storm:
        return WeatherStormCardPainter(
          animation: _controller,
          hasAtmosphereShader: hasShader,
          isNight: isNight,
        );
      case WeatherCardType.sunny:
        if (isNight) {
          return WeatherClearNightCardPainter(
            animation: _controller,
            hasAtmosphereShader: hasShader,
          );
        }
        return WeatherSunnyCardPainter(
          animation: _controller,
          hasAtmosphereShader: hasShader,
        );
      case WeatherCardType.cloudy:
        return WeatherCloudyCardPainter(
          animation: _controller,
          hasAtmosphereShader: hasShader,
          isNight: isNight,
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    final shader = widget.enableShader ? _fragmentShader : null;
    final bool hasShader = shader != null;

    return RepaintBoundary(
      child: AnimatedSwitcher(
        duration: const Duration(milliseconds: 300),
        child: KeyedSubtree(
          key: ValueKey('${widget.type.name}_${widget.isNight ? 'night' : 'day'}_$_switchRevision'),
          child: CustomPaint(
            isComplex: true,
            willChange: widget.animate,
            painter: hasShader
                ? _WeatherShaderAtmospherePainter(
                    shader: shader,
                    animation: _controller,
                    type: widget.type,
                    isNight: widget.isNight,
                  )
                : null,
            foregroundPainter: _buildForegroundPainter(widget.type, hasShader, widget.isNight),
            size: Size.infinite,
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// 0. GLSL ATMOSPHERIC SHADER PAINTER (FBM Clouds, Volumetric God-Rays, Storm Illumination)
// ---------------------------------------------------------------------------

class _WeatherShaderAtmospherePainter extends CustomPainter {
  static const int _kUniformIsNight = 7;

  final ui.FragmentShader shader;
  final Animation<double> animation;
  final WeatherCardType type;
  final bool isNight;
  final Paint _paint = Paint();

  _WeatherShaderAtmospherePainter({
    required this.shader,
    required this.animation,
    required this.type,
    this.isNight = false,
  }) : super(repaint: animation);

  double get _weatherTypeUniform {
    switch (type) {
      case WeatherCardType.sunny:
        return 0.0;
      case WeatherCardType.rain:
        return 1.0;
      case WeatherCardType.cloudy:
        return 2.0;
      case WeatherCardType.storm:
        return 3.0;
    }
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty || size.width <= 0 || size.height <= 0) return;

    final double t = animation.value.clamp(0.0, 1.0);
    final _StormFlashState flashState =
        type == WeatherCardType.storm ? _computeStormFlash(t) : _StormFlashState.none;

    shader
      ..setFloat(0, size.width)
      ..setFloat(1, size.height)
      ..setFloat(2, t)
      ..setFloat(3, _weatherTypeUniform)
      ..setFloat(4, flashState.intensity)
      ..setFloat(5, flashState.originNormX)
      ..setFloat(6, flashState.originNormY)
      ..setFloat(_kUniformIsNight, isNight ? 1.0 : 0.0);

    _paint.shader = shader;
    canvas.drawRect(Offset.zero & size, _paint);
  }

  @override
  bool shouldRepaint(covariant _WeatherShaderAtmospherePainter oldDelegate) =>
      oldDelegate.shader != shader ||
      oldDelegate.animation != animation ||
      oldDelegate.type != type ||
      oldDelegate.isNight != isNight;
}

// ---------------------------------------------------------------------------
// 1. MƯA (Soft Tapered Rain Streaks + Mist + Soft Radial Ripples)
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

/// 3 tầng bút vẽ vuốt thon mềm (đuôi mờ tan -> thân -> đầu sáng nhẹ) cho mỗi độ mờ bucket,
/// thay thế hoàn toàn `drawRawPoints(PointMode.lines)` cứng hai đầu.
class _TaperedRainLayerPaints {
  final _RainLayerConfig config;
  final List<Paint> tailPaints;
  final List<Paint> midPaints;
  final List<Paint> tipPaints;

  _TaperedRainLayerPaints(this.config, Color baseColor)
      : tailPaints = List.generate(
          3,
          (b) => Paint()
            ..strokeCap = StrokeCap.round
            ..strokeWidth = (config.strokeWidth * 0.45).clamp(0.45, 2.0)
            ..color = baseColor.withValues(alpha: config.alphas[b] * 0.24),
        ),
        midPaints = List.generate(
          3,
          (b) => Paint()
            ..strokeCap = StrokeCap.round
            ..strokeWidth = (config.strokeWidth * 0.78).clamp(0.6, 2.4)
            ..color = baseColor.withValues(alpha: config.alphas[b] * 0.56),
        ),
        tipPaints = List.generate(
          3,
          (b) => Paint()
            ..strokeCap = StrokeCap.round
            ..strokeWidth = config.strokeWidth
            ..color = baseColor.withValues(alpha: config.alphas[b]),
        );
}

void _paintSoftTaperedRain(
  Canvas canvas,
  Size size,
  double t,
  double gust,
  List<_TaperedRainLayerPaints> layers,
) {
  final double w = size.width;
  final double h = size.height;

  for (int li = 0; li < layers.length; li++) {
    final layer = layers[li];
    final cfg = layer.config;
    final double slant = cfg.baseSlope + gust * cfg.gustFactor;
    final int kRange = cfg.kMax - cfg.kMin + 1;

    for (int i = 0; i < cfg.count; i++) {
      final int b = (_hash01(i, cfg.salt) * 3.0).floor().clamp(0, 2);
      final int k = cfg.kMin + (_hash01(i, cfg.salt + 17) * kRange).floor();
      final double len = cfg.minLen + _hash01(i, cfg.salt + 31) * (cfg.maxLen - cfg.minLen);
      final double y0 = _hash01(i, cfg.salt + 47);
      final double x0 = _hash01(i, cfg.salt + 61);

      final double yy = -len + _frac(y0 + k * t) * (h + 2.0 * len);
      double xx = (x0 * w + slant * yy) % w;
      if (xx < 0) xx += w;

      final double dx = slant * len;
      // 3 đoạn chồng vuốt thon từ đuôi mờ (0.0..0.52) -> thân (0.40..0.82) -> đầu giọt (0.74..1.0)
      final Offset tailStart = Offset(xx - dx, yy - len);
      final Offset tailEnd = Offset(xx - dx * 0.48, yy - len * 0.48);
      final Offset midStart = Offset(xx - dx * 0.60, yy - len * 0.60);
      final Offset midEnd = Offset(xx - dx * 0.18, yy - len * 0.18);
      final Offset tipStart = Offset(xx - dx * 0.26, yy - len * 0.26);
      final Offset tipEnd = Offset(xx, yy);

      canvas.drawLine(tailStart, tailEnd, layer.tailPaints[b]);
      canvas.drawLine(midStart, midEnd, layer.midPaints[b]);
      canvas.drawLine(tipStart, tipEnd, layer.tipPaints[b]);
    }
  }
}

/// Painter hiệu ứng mưa mềm mại: hạt mưa vuốt thon 3 tầng chiều sâu parallax theo gió giật,
/// sóng nước loang radial mờ dịu và sương ẩm (kiêm Fallback mềm khi không có GLSL).
class WeatherRainCardPainter extends CustomPainter {
  final Animation<double> animation;
  final bool hasAtmosphereShader;
  final bool isNight;

  static const List<_RainLayerConfig> _configs = [
    _RainLayerConfig(
      count: 26,
      kMin: 26,
      kMax: 36,
      minLen: 8,
      maxLen: 14,
      strokeWidth: 0.75,
      baseSlope: 0.12,
      gustFactor: 0.50,
      alphas: [0.14, 0.20, 0.28],
      salt: 101,
    ),
    _RainLayerConfig(
      count: 22,
      kMin: 40,
      kMax: 54,
      minLen: 14,
      maxLen: 22,
      strokeWidth: 1.15,
      baseSlope: 0.17,
      gustFactor: 0.80,
      alphas: [0.24, 0.34, 0.45],
      salt: 202,
    ),
    _RainLayerConfig(
      count: 14,
      kMin: 58,
      kMax: 74,
      minLen: 20,
      maxLen: 32,
      strokeWidth: 1.55,
      baseSlope: 0.22,
      gustFactor: 1.05,
      alphas: [0.36, 0.50, 0.64],
      salt: 303,
    ),
  ];

  final List<_TaperedRainLayerPaints> _layers =
      _configs.map((c) => _TaperedRainLayerPaints(c, const Color(0xFFEAF5FF))).toList();

  final Paint _groundHazePaint = Paint();
  final Paint _mistGlowPaint = Paint();
  final Paint _softRipplePaint = Paint();
  final Paint _softSplashPaint = Paint();

  Size? _cachedSize;
  bool? _cachedIsNight;
  Shader? _unitRippleShader;
  Shader? _unitSplashShader;

  WeatherRainCardPainter({
    required this.animation,
    this.hasAtmosphereShader = false,
    this.isNight = false,
  }) : super(repaint: animation);

  void _ensureCache(Size size) {
    _unitRippleShader ??= const RadialGradient(
      colors: [
        Color(0x00E4F3FF),
        Color(0x08E4F3FF),
        Color(0x4AEAF6FF),
        Color(0x00E4F3FF),
      ],
      stops: [0.0, 0.58, 0.82, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

    _unitSplashShader ??= const RadialGradient(
      colors: [
        Color(0x88F0F8FF),
        Color(0x30D8ECFF),
        Color(0x00D8ECFF),
      ],
      stops: [0.0, 0.5, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

    if (_cachedSize == size && _cachedIsNight == isNight) return;
    _cachedSize = size;
    _cachedIsNight = isNight;

    _groundHazePaint.shader = LinearGradient(
      begin: Alignment.topCenter,
      end: Alignment.bottomCenter,
      colors: isNight
          ? const [
              Color(0x0052708F),
              Color(0x0E52708F),
              Color(0x1E6284A6),
            ]
          : const [
              Color(0x00C6E0F5),
              Color(0x16C6E0F5),
              Color(0x36DCEEFB),
            ],
      stops: const [0.42, 0.78, 1.0],
    ).createShader(Offset.zero & size);

    final double mistAlpha = isNight ? 0.08 : 0.16;
    _mistGlowPaint.shader = RadialGradient(
      colors: [
        Colors.white.withValues(alpha: mistAlpha),
        Colors.white.withValues(alpha: mistAlpha * 0.3),
        Colors.white.withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.55, 1.0],
    ).createShader(
      Rect.fromCenter(
        center: Offset(size.width * 0.70, size.height * 0.18),
        width: size.width * 0.90,
        height: size.height * 0.95,
      ),
    );
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureCache(size);

    final double t = animation.value.clamp(0.0, 1.0);
    final double gust = 0.05 * _wave(t, 1) + 0.022 * _wave(t, 3, 0.31);

    // 1. Khí quyển ẩm fallback (chỉ vẽ khi chưa có GLSL atmosphere)
    if (!hasAtmosphereShader) {
      canvas.drawRect(Offset.zero & size, _groundHazePaint);
      final double mistDx = _wave(t, 1, 0.12) * 16.0;
      final double mistDy = _wave(t, 2, 0.4) * 4.0;
      canvas.save();
      canvas.translate(mistDx, mistDy);
      canvas.drawRect(Offset.zero & size, _mistGlowPaint);
      canvas.restore();
    }

    // 2. 3 tầng mưa vuốt thon mềm + gió giật
    _paintSoftTaperedRain(canvas, size, t, gust, _layers);

    // 3. Sóng nước loang radial mềm & hạt sương bắn ở chân thẻ
    const int rippleCount = 6;
    for (int i = 0; i < rippleCount; i++) {
      final int k = 5 + (i % 3);
      final double p = _frac(_hash01(i, 701) + k * t);
      final double fade = (1.0 - p) * (1.0 - p);
      if (fade <= 0.03) continue;

      final double cx = size.width * (0.14 + 0.76 * _hash01(i, 709));
      final double cy = size.height * (0.86 + 0.08 * _hash01(i, 719));
      final double rx = 5.0 + p * (16.0 + (i % 2) * 5.0);
      final double ry = rx * 0.28;

      _softRipplePaint
        ..shader = _unitRippleShader
        ..color = Colors.white.withValues(alpha: fade * 0.85);
      canvas.save();
      canvas.translate(cx, cy);
      canvas.scale(rx, ry);
      canvas.drawCircle(Offset.zero, 1.0, _softRipplePaint);
      canvas.restore();

      if (p < 0.5) {
        final double u = p / 0.5;
        final double splashAlpha = (1.0 - u) * 0.75;
        _softSplashPaint
          ..shader = _unitSplashShader
          ..color = Colors.white.withValues(alpha: splashAlpha);
        for (int s = 0; s < 3; s++) {
          final double vx = (s - 1) * (5.5 + _hash01(i * 3 + s, 733) * 3.5);
          final double vy = 9.0 + _hash01(i * 3 + s, 743) * 4.5;
          final double sx = cx + vx * u;
          final double sy = cy - (vy * u - 10.0 * u * u);
          canvas.save();
          canvas.translate(sx, sy);
          canvas.scale(2.4, 2.4);
          canvas.drawCircle(Offset.zero, 1.0, _softSplashPaint);
          canvas.restore();
        }
      }
    }
  }

  @override
  bool shouldRepaint(covariant WeatherRainCardPainter oldDelegate) =>
      oldDelegate.animation != animation ||
      oldDelegate.hasAtmosphereShader != hasAtmosphereShader ||
      oldDelegate.isNight != isNight;
}

// ---------------------------------------------------------------------------
// 2. DÔNG BÃO (Soft Tapered Storm Rain + Soft Blurred Lightning Aura, ZERO Hard Rectangles)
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

/// Painter hiệu ứng dông bão: mưa dông vuốt thon nghiêng gió, tia sét lõi mảnh kèm
/// hào quang Gaussian mềm (bỏ hoàn toàn mảng chữ nhật nhấp nháy cứng).
class WeatherStormCardPainter extends CustomPainter {
  final Animation<double> animation;
  final bool hasAtmosphereShader;
  final bool isNight;

  static const List<_RainLayerConfig> _configs = [
    _RainLayerConfig(
      count: 28,
      kMin: 36,
      kMax: 48,
      minLen: 10,
      maxLen: 16,
      strokeWidth: 0.85,
      baseSlope: 0.20,
      gustFactor: 0.70,
      alphas: [0.16, 0.24, 0.32],
      salt: 401,
    ),
    _RainLayerConfig(
      count: 24,
      kMin: 52,
      kMax: 68,
      minLen: 16,
      maxLen: 24,
      strokeWidth: 1.25,
      baseSlope: 0.26,
      gustFactor: 1.0,
      alphas: [0.28, 0.38, 0.50],
      salt: 502,
    ),
    _RainLayerConfig(
      count: 16,
      kMin: 72,
      kMax: 90,
      minLen: 22,
      maxLen: 34,
      strokeWidth: 1.7,
      baseSlope: 0.32,
      gustFactor: 1.25,
      alphas: [0.40, 0.54, 0.70],
      salt: 603,
    ),
  ];

  final List<_TaperedRainLayerPaints> _layers =
      _configs.map((c) => _TaperedRainLayerPaints(c, const Color(0xFFF3EEFF))).toList();

  final Paint _stormCloudPaint = Paint();
  final Paint _cloudIllumPaint = Paint();
  final Paint _boltOuterBloomPaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 7.5
    ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 7.0);
  final Paint _boltInnerGlowPaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 2.8
    ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2.5);
  final Paint _boltCorePaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 1.15;
  final Paint _boltBranchCorePaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..strokeWidth = 0.75;

  Size? _cachedSize;
  Shader? _unitCloudShader;
  List<_LightningVariant> _bolts = const [];

  WeatherStormCardPainter({
    required this.animation,
    this.hasAtmosphereShader = false,
    this.isNight = false,
  }) : super(repaint: animation);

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
    final List<Offset> pts = _subdivideBolt(900 + variantIdx * 37, p0, p1, 13.0, 3);
    final Path mainPath = Path()..moveTo(pts.first.dx, pts.first.dy);
    for (int i = 1; i < pts.length; i++) {
      mainPath.lineTo(pts[i].dx, pts[i].dy);
    }

    final Offset branchStart = pts[pts.length ~/ 2];
    final Offset branchEnd = branchStart + Offset(-22.0 - variantIdx * 4.0, size.height * 0.24);
    final List<Offset> bPts = _subdivideBolt(1200 + variantIdx * 53, branchStart, branchEnd, 6.5, 2);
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
        Color(0x361E1E3A),
        Color(0x181E1E3A),
        Color(0x001E1E3A),
      ],
      stops: [0.0, 0.55, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));
    _stormCloudPaint.shader = _unitCloudShader;

    _bolts = List.generate(3, (i) => _buildBoltVariant(size, i));
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureSizeCache(size);

    final double t = animation.value.clamp(0.0, 1.0);
    final double gust = 0.075 * _wave(t, 1) + 0.035 * _wave(t, 4, 0.2);
    final _StormFlashState flashState = _computeStormFlash(t);
    final double flash = flashState.intensity;
    final int activeVariant = flashState.activeVariant;

    // 1. Mây bão & ánh sáng nội mây fallback (chỉ vẽ khi chưa có GLSL atmosphere)
    if (!hasAtmosphereShader) {
      final double wrapW = size.width + 180.0;
      for (int i = 0; i < 4; i++) {
        final double cx = _frac(i / 4.0 + t) * wrapW - 90.0;
        final double cy = size.height * (0.14 + (i % 2) * 0.12);
        canvas.save();
        canvas.translate(cx, cy);
        canvas.scale(84.0, 36.0);
        canvas.drawCircle(Offset.zero, 1.0, _stormCloudPaint);
        canvas.restore();
      }

      if (flash > 0.01 && activeVariant >= 0) {
        final Offset origin = _bolts[activeVariant].origin;
        final double illumScale = isNight ? 0.65 : 1.0;
        _cloudIllumPaint.shader = RadialGradient(
          colors: [
            const Color(0xFFF3ECFF).withValues(alpha: flash * 0.36 * illumScale),
            const Color(0xFFC4B5FD).withValues(alpha: flash * 0.14 * illumScale),
            const Color(0x00C4B5FD),
          ],
          stops: const [0.0, 0.45, 1.0],
        ).createShader(Rect.fromCircle(center: origin, radius: size.width * 0.55));
        canvas.drawRect(Offset.zero & size, _cloudIllumPaint);
      }
    }

    // 2. Mưa dông vuốt thon nghiêng mạnh theo gió giật
    _paintSoftTaperedRain(canvas, size, t, gust, _layers);

    // 3. Tia sét phát sáng mềm mịn (chỉ render trong cửa sổ chớp rất ngắn)
    if (flash > 0.02 && activeVariant >= 0) {
      final bolt = _bolts[activeVariant];
      _boltOuterBloomPaint.color = const Color(0xFFC4B5FD).withValues(alpha: flash * 0.38);
      _boltInnerGlowPaint.color = const Color(0xFFEDE9FE).withValues(alpha: flash * 0.65);
      _boltCorePaint.color = const Color(0xFFFFFFFF).withValues(alpha: flash * 0.96);
      _boltBranchCorePaint.color = const Color(0xFFF5F3FF).withValues(alpha: flash * 0.82);

      canvas.drawPath(bolt.mainPath, _boltOuterBloomPaint);
      canvas.drawPath(bolt.branchPath, _boltOuterBloomPaint);
      canvas.drawPath(bolt.mainPath, _boltInnerGlowPaint);
      canvas.drawPath(bolt.branchPath, _boltInnerGlowPaint);
      canvas.drawPath(bolt.mainPath, _boltCorePaint);
      canvas.drawPath(bolt.branchPath, _boltBranchCorePaint);
    }
  }

  @override
  bool shouldRepaint(covariant WeatherStormCardPainter oldDelegate) =>
      oldDelegate.animation != animation ||
      oldDelegate.hasAtmosphereShader != hasAtmosphereShader ||
      oldDelegate.isNight != isNight;
}

// ---------------------------------------------------------------------------
// 3. TRỜI NẮNG (Soft Radial Bokeh, Warm Lens Glow & Feathered Fallback Rays)
// ---------------------------------------------------------------------------

/// Painter hiệu ứng trời nắng mềm mại: bokeh & lens flare dùng RadialGradient tan mềm,
/// bụi nắng nhẹ dịu (và fallback god-rays mờ mịn khi không có GLSL).
class WeatherSunnyCardPainter extends CustomPainter {
  final Animation<double> animation;
  final bool hasAtmosphereShader;

  final Paint _warmWashPaint = Paint();
  final Paint _coronaPaint = Paint();
  final Paint _corePaint = Paint();
  final Paint _softRayPaint = Paint()
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 12.0);
  final Paint _softOrbPaint = Paint();
  final Paint _softDustPaint = Paint();

  Size? _cachedSize;
  Shader? _unitFlareShader;
  Shader? _unitBokehShader;
  Shader? _unitDustShader;

  WeatherSunnyCardPainter({
    required this.animation,
    this.hasAtmosphereShader = false,
  }) : super(repaint: animation);

  void _ensureCache(Size size) {
    _unitFlareShader ??= const RadialGradient(
      colors: [
        Color(0x36FFF3C4),
        Color(0x18FFE08A),
        Color(0x00FFE08A),
      ],
      stops: [0.0, 0.55, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

    _unitBokehShader ??= const RadialGradient(
      colors: [
        Color(0x20FFF9E0),
        Color(0x36FFF3C2),
        Color(0x18FFE599),
        Color(0x00FFE599),
      ],
      stops: [0.0, 0.62, 0.85, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

    _unitDustShader ??= const RadialGradient(
      colors: [
        Color(0x70FFFBE6),
        Color(0x28FFE8A3),
        Color(0x00FFE8A3),
      ],
      stops: [0.0, 0.5, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

    if (_cachedSize == size) return;
    _cachedSize = size;

    final Offset sunCenter = Offset(size.width * 0.87, size.height * 0.18);

    _warmWashPaint.shader = const LinearGradient(
      begin: Alignment.topRight,
      end: Alignment.bottomLeft,
      colors: [
        Color(0x42FFE094),
        Color(0x18FFD166),
        Color(0x00FFD166),
      ],
      stops: [0.0, 0.48, 1.0],
    ).createShader(Offset.zero & size);

    _coronaPaint.shader = RadialGradient(
      colors: [
        const Color(0xFFFFE599).withValues(alpha: 0.52),
        const Color(0xFFFFC857).withValues(alpha: 0.20),
        const Color(0xFFFFC857).withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.45, 1.0],
    ).createShader(Rect.fromCircle(center: sunCenter, radius: size.height * 1.35));

    _corePaint.shader = RadialGradient(
      colors: [
        const Color(0xFFFFFDF0).withValues(alpha: 0.85),
        const Color(0xFFFFE599).withValues(alpha: 0.30),
        const Color(0xFFFFD166).withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.48, 1.0],
    ).createShader(Rect.fromCircle(center: sunCenter, radius: 42.0));
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureCache(size);

    final double t = animation.value.clamp(0.0, 1.0);
    final Offset sunCenter = Offset(size.width * 0.87, size.height * 0.18);

    // 1. Fallback ánh nắng & tia nắng mờ mềm (chỉ vẽ khi chưa có GLSL atmosphere)
    if (!hasAtmosphereShader) {
      final double breathe = 1.0 + 0.06 * _wave(t, 2);
      canvas.drawRect(Offset.zero & size, _warmWashPaint);

      canvas.save();
      canvas.translate(sunCenter.dx, sunCenter.dy);
      canvas.scale(breathe);
      canvas.translate(-sunCenter.dx, -sunCenter.dy);
      canvas.drawCircle(sunCenter, size.height * 1.35, _coronaPaint);
      canvas.restore();

      const List<double> rayAngles = [2.25, 2.52, 2.78, 3.04, 3.28];
      final double rayLen = size.width * 0.65;
      for (int i = 0; i < rayAngles.length; i++) {
        final double phase = _hash01(i, 911);
        final double angle = rayAngles[i] + 0.04 * _wave(t, 1, phase);
        final double alpha = 0.08 + 0.06 * _wave(t, (i % 2) + 1, phase);
        _softRayPaint
          ..strokeWidth = 14.0 + (i % 2) * 8.0
          ..color = const Color(0xFFFFF0B8).withValues(alpha: alpha);
        final Offset end = sunCenter + Offset(math.cos(angle) * rayLen, math.sin(angle) * rayLen);
        canvas.drawLine(sunCenter, end, _softRayPaint);
      }

      canvas.drawCircle(sunCenter, 42.0, _corePaint);
    }

    // 2. 3 đốm lens flare mềm dọc trục chiếu từ mặt trời (RadialGradient, không hình tròn phẳng)
    final Offset axis = Offset(size.width * 0.25, size.height * 0.86) - sunCenter;
    const List<double> flareT = [0.22, 0.45, 0.68];
    const List<double> flareR = [18.0, 26.0, 13.0];
    for (int i = 0; i < flareT.length; i++) {
      final Offset center = sunCenter +
          axis * flareT[i] +
          Offset(_wave(t, 2, i * 0.25) * 3.0, _wave(t, 1, i * 0.3) * 2.0);
      final double alpha = 0.45 + 0.22 * _wave(t, 3, i * 0.2);
      _softOrbPaint
        ..shader = _unitFlareShader
        ..color = Colors.white.withValues(alpha: alpha);
      canvas.save();
      canvas.translate(center.dx, center.dy);
      canvas.scale(flareR[i], flareR[i]);
      canvas.drawCircle(Offset.zero, 1.0, _softOrbPaint);
      canvas.restore();
    }

    // 3. Bokeh radial mềm bay lơ lửng dịu mắt
    const int bokehCount = 6;
    for (int i = 0; i < bokehCount; i++) {
      final int cycles = (i % 2) + 1;
      final double p = _frac(_hash01(i, 941) + cycles * t);
      final double bx = size.width * (0.34 + 0.58 * _hash01(i, 947)) +
          _wave(t, 2, i * 0.17) * 8.0;
      final double by = size.height * (1.06 - 1.12 * p);
      final double fade = math.sin(p * math.pi);
      if (fade <= 0.05) continue;

      final double r = 5.5 + (i % 3) * 3.0;
      _softOrbPaint
        ..shader = _unitBokehShader
        ..color = Colors.white.withValues(alpha: fade * 0.65);
      canvas.save();
      canvas.translate(bx, by);
      canvas.scale(r, r);
      canvas.drawCircle(Offset.zero, 1.0, _softOrbPaint);
      canvas.restore();
    }

    // 4. 12 hạt bụi nắng mờ dịu (radial, không chấm điểm cứng)
    for (int i = 0; i < 12; i++) {
      final double phi = _hash01(i, 967);
      final double dx = size.width * (0.28 + 0.68 * _hash01(i, 971)) + _wave(t, 2, phi) * 9.0;
      final double dy = size.height * (0.12 + 0.78 * _hash01(i, 977)) + _wave(t, 3, phi * 1.3) * 5.0;
      final double pulse = 0.55 + 0.45 * _wave(t, 2, phi * 2.1);
      final double r = 2.2 + (i % 2) * 1.1;
      _softDustPaint
        ..shader = _unitDustShader
        ..color = Colors.white.withValues(alpha: pulse * 0.75);
      canvas.save();
      canvas.translate(dx, dy);
      canvas.scale(r, r);
      canvas.drawCircle(Offset.zero, 1.0, _softDustPaint);
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(covariant WeatherSunnyCardPainter oldDelegate) =>
      oldDelegate.animation != animation ||
      oldDelegate.hasAtmosphereShader != hasAtmosphereShader;
}

// ---------------------------------------------------------------------------
// 3B. TRỜI QUANG BAN ĐÊM (Crescent Moon, Soft Moonlight Halo & Twinkling Stars)
// ---------------------------------------------------------------------------

/// Painter hiệu ứng trời quang ban đêm dịu mắt: trăng lưỡi liềm kèm quầng sáng nhẹ,
/// 28 ngôi sao lấp lánh tuần hoàn (tập trung nửa phải để bảo vệ tương phản chữ trắng bên trái).
class WeatherClearNightCardPainter extends CustomPainter {
  final Animation<double> animation;
  final bool hasAtmosphereShader;

  final Paint _ambientMoonWashPaint = Paint();
  final Paint _moonHaloPaint = Paint();
  final Paint _moonCrescentPaint = Paint()..color = const Color(0xFFF2F4E6);
  final Paint _starPaint = Paint();

  Size? _cachedSize;
  Path? _cachedMoonPath;
  Shader? _unitStarShader;

  WeatherClearNightCardPainter({
    required this.animation,
    this.hasAtmosphereShader = false,
  }) : super(repaint: animation);

  void _ensureCache(Size size) {
    _unitStarShader ??= const RadialGradient(
      colors: [
        Color(0xFFFFFFFF),
        Color(0x99DCE8FF),
        Color(0x00DCE8FF),
      ],
      stops: [0.0, 0.42, 1.0],
    ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

    if (_cachedSize == size) return;
    _cachedSize = size;

    final Offset moonCenter = Offset(size.width * 0.84, size.height * 0.24);
    final double moonRadius = (size.height * 0.17).clamp(11.0, 22.0);

    _ambientMoonWashPaint.shader = const LinearGradient(
      begin: Alignment.topRight,
      end: Alignment.bottomLeft,
      colors: [
        Color(0x226882B8),
        Color(0x0C3A4E7A),
        Color(0x001B2A52),
      ],
      stops: [0.0, 0.45, 1.0],
    ).createShader(Offset.zero & size);

    _moonHaloPaint.shader = RadialGradient(
      colors: [
        const Color(0xFFA8C2F0).withValues(alpha: 0.30),
        const Color(0xFF6B85BA).withValues(alpha: 0.10),
        const Color(0xFF6B85BA).withValues(alpha: 0.0),
      ],
      stops: const [0.0, 0.50, 1.0],
    ).createShader(Rect.fromCircle(center: moonCenter, radius: moonRadius * 3.4));

    final Path outer = Path()
      ..addOval(Rect.fromCircle(center: moonCenter, radius: moonRadius));
    final Path cut = Path()
      ..addOval(
        Rect.fromCircle(
          center: moonCenter - Offset(moonRadius * 0.48, moonRadius * 0.28),
          radius: moonRadius * 0.92,
        ),
      );
    _cachedMoonPath = Path.combine(PathOperation.difference, outer, cut);
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureCache(size);

    final double t = animation.value.clamp(0.0, 1.0);
    final Offset moonCenter = Offset(size.width * 0.84, size.height * 0.24);
    final double moonRadius = (size.height * 0.17).clamp(11.0, 22.0);

    // 1. Fallback trăng lưỡi liềm & quầng sáng dịu (chỉ vẽ khi chưa có GLSL atmosphere)
    if (!hasAtmosphereShader) {
      canvas.drawRect(Offset.zero & size, _ambientMoonWashPaint);
      canvas.drawCircle(moonCenter, moonRadius * 3.4, _moonHaloPaint);
      if (_cachedMoonPath != null) {
        canvas.drawPath(_cachedMoonPath!, _moonCrescentPaint);
      }
    }

    // 2. 28 ngôi sao lấp lánh chu kỳ nguyên, mờ dần bên trái để bảo vệ chữ trắng
    const int starCount = 28;
    for (int i = 0; i < starCount; i++) {
      final double nx = 0.28 + 0.68 * _hash01(i, 1501);
      final double ny = 0.08 + 0.82 * _hash01(i, 1511);
      final double sx = size.width * nx;
      final double sy = size.height * ny;
      if ((Offset(sx, sy) - moonCenter).distance < moonRadius * 1.4) continue;

      final double leftGuard = ((nx - 0.28) / 0.40).clamp(0.25, 1.0);
      final int k = 2 + (i % 4);
      final double phi = _hash01(i, 1523);
      final double twinkle = 0.45 + 0.55 * (0.5 + 0.5 * _wave(t, k, phi));
      final double r = 1.6 + (i % 3) * 0.75;

      _starPaint
        ..shader = _unitStarShader
        ..color = Colors.white.withValues(alpha: twinkle * leftGuard * 0.82);
      canvas.save();
      canvas.translate(sx, sy);
      canvas.scale(r, r);
      canvas.drawCircle(Offset.zero, 1.0, _starPaint);
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(covariant WeatherClearNightCardPainter oldDelegate) =>
      oldDelegate.animation != animation ||
      oldDelegate.hasAtmosphereShader != hasAtmosphereShader;
}

// ---------------------------------------------------------------------------
// 4. NHIỀU MÂY (Airy Mist Veil + Soft Organic Asymmetric Fallback Clouds)
// ---------------------------------------------------------------------------

/// Painter hiệu ứng nhiều mây: bổ trợ dải sương mây mềm lướt nhẹ trên nền GLSL FBM,
/// và cung cấp Fallback Canvas hữu cơ bất đối xứng (không lặp khuôn elip cứng).
class WeatherCloudyCardPainter extends CustomPainter {
  final Animation<double> animation;
  final bool hasAtmosphereShader;
  final bool isNight;

  final Paint _veilPaint = Paint();
  final Paint _highlightCloudPaint = Paint();
  final Paint _shadowCloudPaint = Paint();
  final Paint _skyGlowPaint = Paint();

  Size? _cachedSize;
  bool? _cachedIsNight;

  WeatherCloudyCardPainter({
    required this.animation,
    this.hasAtmosphereShader = false,
    this.isNight = false,
  }) : super(repaint: animation);

  void _ensureCache(Size size) {
    if (_cachedIsNight != isNight) {
      _veilPaint.shader = RadialGradient(
        colors: isNight
            ? const [
                Color(0x129BB4DC),
                Color(0x08728AB4),
                Color(0x03556B94),
                Color(0x00556B94),
              ]
            : const [
                Color(0x1CF8FBFF),
                Color(0x0EEAF2FA),
                Color(0x04E2ECF6),
                Color(0x00E2ECF6),
              ],
        stops: const [0.0, 0.40, 0.72, 1.0],
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

      _highlightCloudPaint.shader = RadialGradient(
        colors: isNight
            ? const [
                Color(0x229DB4DA),
                Color(0x147088B0),
                Color(0x06556B94),
                Color(0x00556B94),
              ]
            : const [
                Color(0x38FFFFFF),
                Color(0x20F1F6FB),
                Color(0x08E2ECF6),
                Color(0x00E2ECF6),
              ],
        stops: const [0.0, 0.38, 0.72, 1.0],
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));

      _shadowCloudPaint.shader = RadialGradient(
        colors: isNight
            ? const [
                Color(0x2C0D1320),
                Color(0x160D1320),
                Color(0x000D1320),
              ]
            : const [
                Color(0x268AA2B8),
                Color(0x148AA2B8),
                Color(0x008AA2B8),
              ],
        stops: const [0.0, 0.52, 1.0],
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: 1.0));
    }

    if (_cachedSize == size && _cachedIsNight == isNight) return;
    _cachedSize = size;
    _cachedIsNight = isNight;

    _skyGlowPaint.shader = RadialGradient(
      colors: isNight
          ? const [
              Color(0x20A6BFE8),
              Color(0x0C748BB8),
              Color(0x00748BB8),
            ]
          : const [
              Color(0x30FFFFFF),
              Color(0x12F1F6FB),
              Color(0x00F1F6FB),
            ],
      stops: const [0.0, 0.5, 1.0],
    ).createShader(
      Rect.fromCircle(
        center: Offset(size.width * 0.80, size.height * 0.16),
        radius: size.width * 0.58,
      ),
    );
  }

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    _ensureCache(size);

    final double t = animation.value.clamp(0.0, 1.0);
    final double wrapW = size.width + 260.0;

    if (hasAtmosphereShader) {
      // Khi có GLSL FBM clouds: chỉ phủ 2 dải sương mảnh trôi chậm tạo chiều sâu tiền cảnh
      for (int i = 0; i < 2; i++) {
        final double cx = _frac(i * 0.5 + 0.18 + t) * wrapW - 130.0;
        final double cy = size.height * (0.35 + i * 0.32) + _wave(t, 1, i * 0.4) * 5.0;
        canvas.save();
        canvas.translate(cx, cy);
        canvas.scale(115.0 + i * 25.0, 44.0 + i * 10.0);
        canvas.drawCircle(Offset.zero, 1.0, _veilPaint);
        canvas.restore();
      }
      return;
    }

    // Fallback Canvas mềm: ánh sáng xuyên mây + dải mây hữu cơ bất đối xứng (không khuôn lặp)
    canvas.drawRect(Offset.zero & size, _skyGlowPaint);

    for (int i = 0; i < 9; i++) {
      final int speed = (i % 3) + 1;
      final double cx = _frac(_hash01(i, 1401) + speed * t) * wrapW - 130.0;
      final double cy = size.height * (0.16 + 0.68 * _hash01(i, 1409)) +
          _wave(t, 2, i * 0.21) * 4.5;
      final double rx = (52.0 + 48.0 * _hash01(i, 1423)) * (1.0 + 0.04 * _wave(t, 2, i * 0.17));
      final double ry = 22.0 + 20.0 * _hash01(i, 1429);

      // Đáy mây trầm nhẹ tạo độ dày
      canvas.save();
      canvas.translate(cx + 6.0, cy + 7.0);
      canvas.scale(rx * 1.05, ry * 0.88);
      canvas.drawCircle(Offset.zero, 1.0, _shadowCloudPaint);
      canvas.restore();

      // Đỉnh mây sáng tan mềm
      canvas.save();
      canvas.translate(cx, cy);
      canvas.scale(rx, ry);
      canvas.drawCircle(Offset.zero, 1.0, _highlightCloudPaint);
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(covariant WeatherCloudyCardPainter oldDelegate) =>
      oldDelegate.animation != animation ||
      oldDelegate.hasAtmosphereShader != hasAtmosphereShader ||
      oldDelegate.isNight != isNight;
}
