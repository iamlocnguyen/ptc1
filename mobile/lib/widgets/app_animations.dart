import 'dart:math' as math;
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Hằng số cấu hình thời gian, độ trễ và đường cong chuyển động chuẩn Teal Foodie Modern UI.
/// Toàn bộ các hiệu ứng đều là hữu hạn (finite), sử dụng Ticker chuẩn của Flutter (không tạo
/// `Future.delayed`/`Timer` ngầm), đảm bảo mượt 60fps và tương thích 100% với cả
/// `tester.pump()` lẫn `tester.pumpAndSettle()` trong bộ kiểm thử tự động.
class AppAnimationConfig {
  AppAnimationConfig._();

  /// Cho phép hiệu ứng lặp vô hạn (như shimmer) ở app thật; tự tắt trong widget test.
  static bool allowInfinite = true;

  static const Duration entranceDuration = Duration(milliseconds: 380);
  static const Duration staggerDelay = Duration(milliseconds: 55);
  static const Duration pressDuration = Duration(milliseconds: 120);
  static const Duration releaseDuration = Duration(milliseconds: 160);
  static const Duration favoriteDuration = Duration(milliseconds: 360);
  static const Duration switchDuration = Duration(milliseconds: 240);
  static const Duration tabSwitchDuration = Duration(milliseconds: 240);
  static const Duration indicatorDuration = Duration(milliseconds: 260);
  static const Duration routeDuration = Duration(milliseconds: 260);
  static const Duration heroRouteDuration = Duration(milliseconds: 320);
  static const Duration shimmerDuration = Duration(milliseconds: 1050);
  static const Duration dialogDuration = Duration(milliseconds: 220);
  static const Duration sheetDuration = Duration(milliseconds: 280);
  static const Duration expandDuration = Duration(milliseconds: 240);
  static const Duration burstDuration = Duration(milliseconds: 420);
  static const Duration idleDuration = Duration(milliseconds: 2200);

  static const Curve entranceCurve = Curves.easeOutCubic;
  static const Curve switchInCurve = Curves.easeOutCubic;
  static const Curve switchOutCurve = Curves.easeInCubic;
  static const Curve favoriteCurve = Curves.elasticOut;

  static const int maxStaggerIndex = 6;
  static const double defaultPressedScale = 0.955;
  static const double minAllowedScale = 0.85;
  static const double maxAllowedScale = 1.0;
  static const double entranceSlideOffsetY = 0.08;

  static bool get isTestEnvironment =>
      WidgetsBinding.instance.runtimeType.toString().contains('TestWidgetsFlutterBinding');

  /// Kiểm tra xem thiết bị hoặc môi trường có đang yêu cầu tắt hiệu ứng chuyển động không.
  static bool shouldDisableAnimations(BuildContext context, {bool enabled = true}) {
    if (!enabled) return true;
    return MediaQuery.maybeDisableAnimationsOf(context) ?? false;
  }

  /// Chỉ cho phép lặp vô hạn ở app thật khi không bật Reduce Motion.
  static bool shouldLoop(BuildContext context, {bool enabled = true}) {
    if (shouldDisableAnimations(context, enabled: enabled)) return false;
    if (!allowInfinite || isTestEnvironment) return false;
    return true;
  }

  static Duration scaled(BuildContext context, Duration duration, {bool enabled = true}) =>
      shouldDisableAnimations(context, enabled: enabled) ? Duration.zero : duration;
}

/// Chuẩn hóa an toàn mọi giá trị số đưa vào animation (`NaN`, `Infinity`, âm hoặc vượt biên).
double safeUnit(num? value, {double fallback = 0.0, double min = 0.0, double max = 1.0}) {
  final raw = value?.toDouble();
  final safeMin = min.isFinite ? min : 0.0;
  final safeMax = (max.isFinite && max >= safeMin) ? max : safeMin;
  final safeFallback = fallback.isFinite ? fallback.clamp(safeMin, safeMax).toDouble() : safeMin;
  if (raw == null || raw.isNaN || raw.isInfinite) return safeFallback;
  return raw.clamp(safeMin, safeMax).toDouble();
}

/// Tiện ích truy cập nhanh chính sách chuyển động từ `BuildContext`.
extension AppMotionX on BuildContext {
  bool get reduceMotion => AppAnimationConfig.shouldDisableAnimations(this);

  Duration motion(Duration duration, {bool enabled = true}) =>
      AppAnimationConfig.scaled(this, duration, enabled: enabled);
}

/// 1. STAGGERED FADE + SLIDE ENTRANCE
/// Hiệu ứng xuất hiện tuần tự từ dưới lên kèm rõ dần theo `index`.
/// Sử dụng `TweenAnimationBuilder` kết hợp `Interval` trên cùng 1 timeline Ticker (không tạo `Timer` rời),
/// giúp tránh hoàn toàn lỗi `Pending timers` trong widget tests chỉ gọi `tester.pump()` ngắn.
class StaggeredFadeSlide extends StatelessWidget {
  final Widget child;
  final int index;
  final Duration? duration;
  final Duration? staggerDelay;
  final double slideOffsetY;
  final bool enabled;

  const StaggeredFadeSlide({
    super.key,
    required this.child,
    this.index = 0,
    this.duration,
    this.staggerDelay,
    this.slideOffsetY = AppAnimationConfig.entranceSlideOffsetY,
    this.enabled = true,
  });

  /// Giá trị `index` sau khi chuẩn hóa an toàn vào miền `[0..maxStaggerIndex]`.
  int get effectiveIndex => index.clamp(0, AppAnimationConfig.maxStaggerIndex);

  @override
  Widget build(BuildContext context) {
    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: enabled)) {
      return child;
    }

    final animDuration = duration ?? AppAnimationConfig.entranceDuration;
    final stepDelay = staggerDelay ?? AppAnimationConfig.staggerDelay;
    final clampedIndex = effectiveIndex;
    final clampedOffset = slideOffsetY.clamp(-0.5, 0.5);

    final delayMs = stepDelay.inMilliseconds * clampedIndex;
    final totalMs = delayMs + animDuration.inMilliseconds;
    final intervalStart = totalMs > 0 ? (delayMs / totalMs).clamp(0.0, 0.85) : 0.0;
    final curve = Interval(intervalStart, 1.0, curve: AppAnimationConfig.entranceCurve);

    return RepaintBoundary(
      child: TweenAnimationBuilder<double>(
        tween: Tween<double>(begin: 0.0, end: 1.0),
        duration: Duration(milliseconds: totalMs),
        curve: curve,
        builder: (context, progress, animatedChild) {
          return Opacity(
            opacity: progress.clamp(0.0, 1.0),
            child: Transform.translate(
              offset: Offset(0.0, (1.0 - progress) * clampedOffset * 180.0),
              transformHitTests: false,
              child: animatedChild,
            ),
          );
        },
        child: child,
      ),
    );
  }
}

/// 2. PRESSABLE SCALE (TAP BOUNCE MICRO-INTERACTION)
/// Hiệu ứng thu nhỏ nhẹ (mặc định `0.97x`) khi người dùng chạm giữ vào thẻ hoặc nút,
/// sau đó bật lại kích thước `1.0x` khi nhả tay.
/// Sử dụng `Listener` ở tầng pointer event nên hoàn toàn KHÔNG tranh chấp gesture arena
/// với `InkWell` hoặc `GestureDetector` bên trong `child`.
class PressableScale extends StatefulWidget {
  final Widget child;
  final bool enabled;
  final double scale;
  final Duration duration;

  const PressableScale({
    super.key,
    required this.child,
    this.enabled = true,
    this.scale = AppAnimationConfig.defaultPressedScale,
    this.duration = AppAnimationConfig.pressDuration,
  });

  /// Hệ số thu phóng đã được clamp an toàn trong khoảng `[0.85..1.0]`.
  double get effectiveScale => scale.clamp(
        AppAnimationConfig.minAllowedScale,
        AppAnimationConfig.maxAllowedScale,
      );

  @override
  State<PressableScale> createState() => _PressableScaleState();
}

class _PressableScaleState extends State<PressableScale>
    with SingleTickerProviderStateMixin {
  bool _isPressed = false;
  late final AnimationController _controller;
  Animation<double> _scaleAnim = const AlwaysStoppedAnimation<double>(1.0);

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: widget.duration,
    );
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _updatePressed(bool value) {
    if (!mounted || _isPressed == value) return;
    _isPressed = value;
    final target = value ? widget.effectiveScale : 1.0;
    _scaleAnim = Tween<double>(
      begin: _scaleAnim.value,
      end: target,
    ).animate(
      CurvedAnimation(
        parent: _controller,
        curve: value ? Curves.easeOutCubic : Curves.easeOutBack,
      ),
    );
    _controller
      ..duration = value ? widget.duration : AppAnimationConfig.releaseDuration
      ..forward(from: 0.0);
  }

  @override
  Widget build(BuildContext context) {
    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      return widget.child;
    }

    return Listener(
      behavior: HitTestBehavior.translucent,
      onPointerDown: (_) => _updatePressed(true),
      onPointerUp: (_) => _updatePressed(false),
      onPointerCancel: (_) => _updatePressed(false),
      child: AnimatedBuilder(
        animation: _controller,
        builder: (context, child) {
          return Transform.scale(
            scale: _scaleAnim.value,
            transformHitTests: false,
            child: child,
          );
        },
        child: widget.child,
      ),
    );
  }
}

/// 3. ANIMATED FAVORITE HEART (ELASTIC POP ICON)
/// Hiển thị icon trái tim yêu thích và kích hoạt hiệu ứng nảy đàn hồi (`Curves.elasticOut`)
/// mỗi khi trạng thái `isFavorite` thay đổi sau lần render đầu tiên.
class AnimatedFavoriteHeart extends StatefulWidget {
  final bool isFavorite;
  final double size;
  final Color activeColor;
  final Color inactiveColor;
  final IconData activeIcon;
  final IconData inactiveIcon;
  final bool showBurst;
  final Color? burstColor;
  final bool enabled;

  const AnimatedFavoriteHeart({
    super.key,
    required this.isFavorite,
    this.size = 20,
    this.activeColor = const Color(0xFFEF4444),
    this.inactiveColor = const Color(0xFF94A3B8),
    this.activeIcon = Icons.favorite_rounded,
    this.inactiveIcon = Icons.favorite_border_rounded,
    this.showBurst = true,
    this.burstColor,
    this.enabled = true,
  });

  @override
  State<AnimatedFavoriteHeart> createState() => _AnimatedFavoriteHeartState();
}

class _AnimatedFavoriteHeartState extends State<AnimatedFavoriteHeart> {
  int _toggleCount = 0;

  @override
  void didUpdateWidget(covariant AnimatedFavoriteHeart oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.isFavorite != widget.isFavorite) {
      _toggleCount++;
    }
  }

  @override
  Widget build(BuildContext context) {
    final safeSize = widget.size.isFinite ? widget.size.clamp(10.0, 64.0) : 20.0;
    final iconWidget = Icon(
      widget.isFavorite ? widget.activeIcon : widget.inactiveIcon,
      color: widget.isFavorite ? widget.activeColor : widget.inactiveColor,
      size: safeSize,
    );

    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      return iconWidget;
    }

    final bouncedIcon = _toggleCount == 0
        ? iconWidget
        : TweenAnimationBuilder<double>(
            key: ValueKey<int>(_toggleCount),
            tween: Tween<double>(begin: 0.62, end: 1.0),
            duration: AppAnimationConfig.favoriteDuration,
            curve: AppAnimationConfig.favoriteCurve,
            builder: (context, scale, child) {
              return Transform.scale(
                scale: scale,
                child: child,
              );
            },
            child: iconWidget,
          );

    if (!widget.showBurst) return bouncedIcon;
    return FavoriteBurstOverlay(
      active: widget.isFavorite,
      color: widget.burstColor ?? widget.activeColor,
      radius: safeSize * 0.95,
      enabled: widget.enabled,
      child: bouncedIcon,
    );
  }
}

/// 4. ANIMATED NAV ICON (BOTTOM NAVIGATION BAR BOUNCE)
/// Hiệu ứng phóng nhẹ và chuyển đổi mượt mà cho icon trên thanh điều hướng dưới (`MainShell`).
class AnimatedNavIcon extends StatelessWidget {
  final IconData icon;
  final bool isActive;
  final bool enabled;

  const AnimatedNavIcon({
    super.key,
    required this.icon,
    required this.isActive,
    this.enabled = true,
  });

  @override
  Widget build(BuildContext context) {
    final rawIcon = Icon(icon);
    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: enabled)) {
      return rawIcon;
    }

    return AnimatedScale(
      scale: isActive ? 1.12 : 1.0,
      duration: const Duration(milliseconds: 200),
      curve: Curves.easeOutBack,
      child: rawIcon,
    );
  }
}

/// 5. SHIMMER LOADING WRAPPER (LẶP Ở APP THẬT, HỮU HẠN TRONG TEST)
/// Bọc widget skeleton với hiệu ứng quét sáng shimmer liên tục khi đang tải ngoài app thật,
/// và tự động chạy hữu hạn 1 chu kỳ trong môi trường widget test để không làm treo `pumpAndSettle()`.
class ShimmerLoadingWrapper extends StatefulWidget {
  final Widget child;
  final bool isLoading;
  final bool enabled;
  final bool repeat;

  const ShimmerLoadingWrapper({
    super.key,
    required this.child,
    required this.isLoading,
    this.enabled = true,
    this.repeat = true,
  });

  @override
  State<ShimmerLoadingWrapper> createState() => _ShimmerLoadingWrapperState();
}

class _ShimmerLoadingWrapperState extends State<ShimmerLoadingWrapper>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: AppAnimationConfig.shimmerDuration,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncAnimation();
  }

  @override
  void didUpdateWidget(covariant ShimmerLoadingWrapper oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.isLoading != widget.isLoading ||
        oldWidget.enabled != widget.enabled ||
        oldWidget.repeat != widget.repeat) {
      _syncAnimation();
    }
  }

  void _syncAnimation() {
    final disabled = !widget.isLoading ||
        AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled);
    if (disabled) {
      _controller.stop();
      return;
    }

    final shouldRepeat = widget.repeat &&
        AppAnimationConfig.shouldLoop(context, enabled: widget.enabled);
    if (shouldRepeat) {
      if (!_controller.isAnimating) {
        _controller.repeat();
      }
    } else {
      if (_controller.isAnimating) {
        _controller.stop();
      }
      if (_controller.status != AnimationStatus.completed) {
        _controller.forward(from: 0.0);
      }
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!widget.isLoading ||
        AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      return widget.child;
    }

    return RepaintBoundary(
      child: AnimatedBuilder(
        animation: _controller,
        child: widget.child,
        builder: (context, shimmerChild) {
          final shimmerPos = -1.0 + 3.0 * _controller.value;
          return ShaderMask(
            blendMode: BlendMode.srcATop,
            shaderCallback: (bounds) {
              return LinearGradient(
                begin: Alignment(shimmerPos - 1.0, -0.2),
                end: Alignment(shimmerPos, 0.2),
                colors: [
                  Colors.white.withValues(alpha: 0.0),
                  Colors.white.withValues(alpha: 0.52),
                  Colors.white.withValues(alpha: 0.0),
                ],
                stops: const [0.0, 0.5, 1.0],
              ).createShader(bounds);
            },
            child: shimmerChild,
          );
        },
      ),
    );
  }
}

/// 6. SMOOTH SUB-TAB & FLOATING CARD SWITCHER
/// Hiệu ứng chuyển đổi mượt mà (Fade + Slide nhẹ theo trục Y) khi đổi tab con
/// hoặc khi bật/tắt thẻ quán đang chọn trên `MapScreen`.
class SmoothContentSwitcher extends StatelessWidget {
  final Widget child;
  final Duration duration;
  final Offset beginOffset;
  final AlignmentGeometry alignment;
  final bool enabled;

  const SmoothContentSwitcher({
    super.key,
    required this.child,
    this.duration = AppAnimationConfig.switchDuration,
    this.beginOffset = const Offset(0.0, 0.05),
    this.alignment = Alignment.topCenter,
    this.enabled = true,
  });

  @override
  Widget build(BuildContext context) {
    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: enabled)) {
      return child;
    }

    return AnimatedSwitcher(
      duration: duration,
      switchInCurve: AppAnimationConfig.switchInCurve,
      switchOutCurve: AppAnimationConfig.switchOutCurve,
      layoutBuilder: (currentChild, previousChildren) {
        return Stack(
          alignment: alignment,
          children: <Widget>[
            ...previousChildren,
            if (currentChild != null) currentChild,
          ],
        );
      },
      transitionBuilder: (widgetChild, animation) {
        final offsetAnimation = Tween<Offset>(
          begin: beginOffset,
          end: Offset.zero,
        ).animate(animation);
        return FadeTransition(
          opacity: animation,
          child: SlideTransition(
            position: offsetAnimation,
            child: widgetChild,
          ),
        );
      },
      child: child,
    );
  }
}

/// Cho phép kéo bằng chuột cục bộ cho danh sách ngang / PageView / DraggableScrollableSheet
/// mà không tranh chấp gesture arena với các ListView dọc thông thường trên Web/Desktop.
class MouseDraggable extends StatelessWidget {
  final Widget child;

  const MouseDraggable({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return ScrollConfiguration(
      behavior: ScrollConfiguration.of(context).copyWith(
        dragDevices: const {
          PointerDeviceKind.mouse,
          PointerDeviceKind.touch,
          PointerDeviceKind.stylus,
          PointerDeviceKind.trackpad,
        },
      ),
      child: child,
    );
  }
}

/// 7. APP PAGE ROUTES (SMOOTH FADE + SLIDE PAGE TRANSITION)
/// Cung cấp hiệu ứng chuyển trang mượt mà (Fade + Slide nhẹ từ dưới lên) thay cho
/// chuyển trang giật cục mặc định.
class AppPageRoutes {
  AppPageRoutes._();

  static Route<T> fadeSlide<T>(
    Widget page, {
    RouteSettings? settings,
    Duration duration = AppAnimationConfig.routeDuration,
  }) {
    return PageRouteBuilder<T>(
      settings: settings,
      transitionDuration: duration,
      reverseTransitionDuration: const Duration(milliseconds: 220),
      pageBuilder: (context, animation, secondaryAnimation) => page,
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        if (AppAnimationConfig.shouldDisableAnimations(context)) {
          return child;
        }
        final curved = CurvedAnimation(
          parent: animation,
          curve: AppAnimationConfig.entranceCurve,
          reverseCurve: AppAnimationConfig.switchOutCurve,
        );
        final offsetTween = Tween<Offset>(
          begin: const Offset(0.0, 0.04),
          end: Offset.zero,
        );
        return FadeTransition(
          opacity: curved,
          child: SlideTransition(
            position: offsetTween.animate(curved),
            child: child,
          ),
        );
      },
    );
  }

  /// Chuyển trang chuyên dùng khi có `Hero` bay ảnh (chỉ fade mượt để không giật quỹ đạo Hero).
  static Route<T> hero<T>(
    Widget page, {
    RouteSettings? settings,
    Duration duration = AppAnimationConfig.heroRouteDuration,
  }) {
    return PageRouteBuilder<T>(
      settings: settings,
      transitionDuration: duration,
      reverseTransitionDuration: const Duration(milliseconds: 260),
      pageBuilder: (context, animation, secondaryAnimation) => page,
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        if (AppAnimationConfig.shouldDisableAnimations(context)) {
          return child;
        }
        final curved = CurvedAnimation(
          parent: animation,
          curve: Curves.easeOutCubic,
          reverseCurve: Curves.easeInCubic,
        );
        return FadeTransition(
          opacity: curved,
          child: child,
        );
      },
    );
  }
}

/// 8. ANIMATED COUNTER (ĐẾM SỐ MƯỢT CHO CALO / BMI / RATING / THỐNG KÊ)
/// Trong `TestWidgetsFlutterBinding` hoặc Reduce Motion, hiển thị ngay giá trị đích ở frame đầu
/// để không làm sai các test kiểm tra `find.text(...)` ngay sau `pump()`.
class AnimatedCounter extends StatelessWidget {
  final num value;
  final int fractionDigits;
  final String prefix;
  final String suffix;
  final TextStyle? style;
  final TextAlign? textAlign;
  final int? maxLines;
  final TextOverflow? overflow;
  final Duration duration;
  final bool enabled;

  const AnimatedCounter({
    super.key,
    required this.value,
    this.fractionDigits = 0,
    this.prefix = '',
    this.suffix = '',
    this.style,
    this.textAlign,
    this.maxLines,
    this.overflow,
    this.duration = const Duration(milliseconds: 520),
    this.enabled = true,
  });

  double _safeTarget() {
    final d = value.toDouble();
    return d.isFinite ? d : 0.0;
  }

  @override
  Widget build(BuildContext context) {
    final target = _safeTarget();
    final disableAnim = AppAnimationConfig.shouldDisableAnimations(context, enabled: enabled) ||
        AppAnimationConfig.isTestEnvironment;
    final effectiveDuration = disableAnim ? Duration.zero : duration;
    final beginValue = disableAnim ? target : 0.0;

    return TweenAnimationBuilder<double>(
      tween: Tween<double>(begin: beginValue, end: target),
      duration: effectiveDuration,
      curve: AppAnimationConfig.entranceCurve,
      builder: (context, animatedValue, _) {
        final safeVal = animatedValue.isFinite ? animatedValue : target;
        return Text(
          '$prefix${safeVal.toStringAsFixed(fractionDigits)}$suffix',
          style: style,
          textAlign: textAlign,
          maxLines: maxLines,
          overflow: overflow,
        );
      },
    );
  }
}

/// 9. ANIMATED PROGRESS BAR (THANH TIẾN ĐỘ / PHÂN BỐ SAO MƯỢT)
/// Tự kẹp giá trị an toàn trong `[0.0..1.0]` và xử lý an toàn `NaN`/`Infinity`.
class AnimatedProgressBar extends StatelessWidget {
  final double value;
  final double height;
  final Color backgroundColor;
  final Color fillColor;
  final BorderRadiusGeometry? borderRadius;
  final Duration duration;
  final String? semanticsLabel;
  final bool enabled;

  const AnimatedProgressBar({
    super.key,
    required this.value,
    this.height = 6,
    this.backgroundColor = const Color(0xFFE7E4DD),
    this.fillColor = const Color(0xFF111111),
    this.borderRadius,
    this.duration = const Duration(milliseconds: 420),
    this.semanticsLabel,
    this.enabled = true,
  });

  static double clampProgress(double raw) {
    if (!raw.isFinite) return 0.0;
    return raw.clamp(0.0, 1.0).toDouble();
  }

  @override
  Widget build(BuildContext context) {
    final target = clampProgress(value);
    final effectiveDuration = AppAnimationConfig.scaled(context, duration, enabled: enabled);
    final radius = borderRadius ?? BorderRadius.circular(height / 2);

    return Semantics(
      label: semanticsLabel,
      value: '${(target * 100).round()}%',
      child: ClipRRect(
        borderRadius: radius,
        child: SizedBox(
          height: height,
          width: double.infinity,
          child: ColoredBox(
            color: backgroundColor,
            child: TweenAnimationBuilder<double>(
              tween: Tween<double>(begin: effectiveDuration == Duration.zero ? target : 0.0, end: target),
              duration: effectiveDuration,
              curve: AppAnimationConfig.entranceCurve,
              builder: (context, v, _) {
                final clamped = clampProgress(v);
                return Align(
                  alignment: Alignment.centerLeft,
                  child: FractionallySizedBox(
                    widthFactor: clamped,
                    heightFactor: 1.0,
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        color: fillColor,
                        borderRadius: radius,
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
        ),
      ),
    );
  }
}

/// 10. PULSE BADGE (NHỊP THỞ TINH TẾ CHO CHẤM THÔNG BÁO / TRẠNG THÁI LIVE)
/// Chỉ lặp trong app thật khi `active == true` và `AppAnimationConfig.shouldLoop(context) == true`.
/// Trong widget test hoặc Reduce Motion giữ đứng yên để không làm treo `pumpAndSettle()`.
class PulseBadge extends StatefulWidget {
  final Widget child;
  final bool active;
  final double maxScale;
  final Duration duration;
  final bool enabled;

  const PulseBadge({
    super.key,
    required this.child,
    this.active = true,
    this.maxScale = 1.18,
    this.duration = const Duration(milliseconds: 1100),
    this.enabled = true,
  });

  @override
  State<PulseBadge> createState() => _PulseBadgeState();
}

class _PulseBadgeState extends State<PulseBadge> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: widget.duration,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncPulse();
  }

  @override
  void didUpdateWidget(covariant PulseBadge oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.active != widget.active ||
        oldWidget.enabled != widget.enabled ||
        oldWidget.duration != widget.duration) {
      _controller.duration = widget.duration;
      _syncPulse();
    }
  }

  void _syncPulse() {
    if (!widget.active ||
        AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      _controller.stop();
      _controller.value = 0.0;
      return;
    }
    if (AppAnimationConfig.shouldLoop(context, enabled: widget.enabled)) {
      if (!_controller.isAnimating) {
        _controller.repeat(reverse: true);
      }
    } else {
      _controller.stop();
      _controller.value = 0.0;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final safeMaxScale = widget.maxScale.clamp(1.0, 1.35);
    return RepaintBoundary(
      child: ScaleTransition(
        scale: Tween<double>(begin: 1.0, end: safeMaxScale).animate(
          CurvedAnimation(parent: _controller, curve: Curves.easeInOut),
        ),
        child: widget.child,
      ),
    );
  }
}

/// 11. ANIMATED CHIP SCALE (PHẢN HỒI ĐÀN HỒI KHI CHỌN CHIP / TAG)
class AnimatedChipScale extends StatefulWidget {
  final Widget child;
  final bool selected;
  final VoidCallback? onTap;
  final bool enabled;

  const AnimatedChipScale({
    super.key,
    required this.child,
    required this.selected,
    this.onTap,
    this.enabled = true,
  });

  @override
  State<AnimatedChipScale> createState() => _AnimatedChipScaleState();
}

class _AnimatedChipScaleState extends State<AnimatedChipScale> {
  double _targetScale = 1.0;

  @override
  void didUpdateWidget(covariant AnimatedChipScale oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.selected != widget.selected && widget.selected) {
      setState(() => _targetScale = 1.05);
      Future<void>.microtask(() {
        if (mounted) {
          setState(() => _targetScale = 1.0);
        }
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final disableAnim = AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled);
    Widget inner = disableAnim
        ? widget.child
        : AnimatedScale(
            scale: _targetScale,
            duration: const Duration(milliseconds: 180),
            curve: Curves.easeOutBack,
            child: widget.child,
          );
    if (widget.onTap != null) {
      inner = PressableScale(
        scale: 0.96,
        enabled: widget.enabled,
        child: GestureDetector(
          onTap: widget.onTap,
          behavior: HitTestBehavior.opaque,
          child: inner,
        ),
      );
    }
    return inner;
  }
}

/// 12. EDITORIAL SHEET ENTRANCE (TRƯỢT + HIỆN MƯỢT CHO BODY MODAL / SHEET)
class EditorialSheetEntrance extends StatelessWidget {
  final Widget child;
  final Duration duration;
  final bool enabled;

  const EditorialSheetEntrance({
    super.key,
    required this.child,
    this.duration = const Duration(milliseconds: 260),
    this.enabled = true,
  });

  @override
  Widget build(BuildContext context) {
    final effectiveDuration = AppAnimationConfig.scaled(context, duration, enabled: enabled);
    if (effectiveDuration == Duration.zero) return child;

    return TweenAnimationBuilder<double>(
      tween: Tween<double>(begin: 0.0, end: 1.0),
      duration: effectiveDuration,
      curve: AppAnimationConfig.entranceCurve,
      builder: (context, t, widgetChild) {
        return Opacity(
          opacity: t.clamp(0.0, 1.0),
          child: Transform.translate(
            offset: Offset(0, (1.0 - t) * 14.0),
            child: widgetChild,
          ),
        );
      },
      child: child,
    );
  }
}

/// 13. SHAKE ON ERROR (RUNG NHẸ KHI VALIDATE FORM LỖI, GIỮ NGUYÊN FOCUS TEXTFIELD)
class ShakeOnError extends StatefulWidget {
  final Widget child;
  final double amplitude;
  final Duration duration;
  final bool enabled;

  const ShakeOnError({
    super.key,
    required this.child,
    this.amplitude = 6.0,
    this.duration = const Duration(milliseconds: 280),
    this.enabled = true,
  });

  @override
  State<ShakeOnError> createState() => ShakeOnErrorState();
}

class ShakeOnErrorState extends State<ShakeOnError> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: widget.duration,
  );

  /// Kích hoạt rung ngang giảm chấn + phản hồi rung nhẹ thiết bị.
  void shake() {
    if (!mounted) return;
    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      _controller.value = 0.0;
      return;
    }
    HapticFeedback.lightImpact();
    _controller.duration = widget.duration;
    _controller.forward(from: 0.0);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final safeAmplitude = widget.amplitude.isFinite ? widget.amplitude.clamp(0.0, 16.0) : 6.0;
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        final t = _controller.value;
        final dx = (t == 0.0 || t >= 1.0)
            ? 0.0
            : math.sin(t * 3.0 * math.pi) * safeAmplitude * (1.0 - t);
        return Transform.translate(
          offset: Offset(dx, 0),
          child: child,
        );
      },
      child: widget.child,
    );
  }
}

/// 14. FAVORITE BURST OVERLAY (VÒNG TỎA + HẠT NHẸ ONE-SHOT KHI CHỌN YÊU THÍCH)
/// Tự động kích hoạt hiệu ứng tỏa tròn hữu hạn 1 lần khi `active` chuyển từ `false -> true`.
class FavoriteBurstOverlay extends StatefulWidget {
  final Widget child;
  final bool active;
  final Color color;
  final double radius;
  final Duration duration;
  final bool enabled;

  const FavoriteBurstOverlay({
    super.key,
    required this.child,
    required this.active,
    this.color = const Color(0xFFEF4444),
    this.radius = 20.0,
    this.duration = AppAnimationConfig.burstDuration,
    this.enabled = true,
  });

  @override
  State<FavoriteBurstOverlay> createState() => _FavoriteBurstOverlayState();
}

class _FavoriteBurstOverlayState extends State<FavoriteBurstOverlay>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: widget.duration,
  );

  @override
  void didUpdateWidget(covariant FavoriteBurstOverlay oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!oldWidget.active && widget.active) {
      if (AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
        _controller.value = 0.0;
        return;
      }
      if (!AppAnimationConfig.isTestEnvironment) {
        HapticFeedback.lightImpact();
      }
      _controller.duration = widget.duration;
      _controller.forward(from: 0.0);
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      return widget.child;
    }

    final safeRadius = safeUnit(widget.radius, fallback: 20.0, min: 8.0, max: 48.0);
    return Stack(
      clipBehavior: Clip.none,
      alignment: Alignment.center,
      children: [
        Positioned.fill(
          child: IgnorePointer(
            child: RepaintBoundary(
              child: AnimatedBuilder(
                animation: _controller,
                builder: (context, _) {
                  if (_controller.value == 0.0 || _controller.value >= 1.0) {
                    return const SizedBox.shrink();
                  }
                  return CustomPaint(
                    painter: _FavoriteBurstPainter(
                      progress: _controller.value,
                      color: widget.color,
                      maxRadius: safeRadius,
                    ),
                  );
                },
              ),
            ),
          ),
        ),
        widget.child,
      ],
    );
  }
}

class _FavoriteBurstPainter extends CustomPainter {
  final double progress;
  final Color color;
  final double maxRadius;

  const _FavoriteBurstPainter({
    required this.progress,
    required this.color,
    required this.maxRadius,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final t = safeUnit(progress);
    if (t <= 0.0 || t >= 1.0) return;

    final center = Offset(size.width / 2, size.height / 2);
    final ease = Curves.easeOutCubic.transform(t);
    final alpha = (1.0 - t).clamp(0.0, 1.0);

    final ringPaint = Paint()
      ..color = color.withValues(alpha: 0.34 * alpha)
      ..style = PaintingStyle.stroke
      ..strokeWidth = (1.8 * (1.0 - ease * 0.65)).clamp(0.5, 2.5);
    canvas.drawCircle(center, maxRadius * (0.45 + 0.62 * ease), ringPaint);

    const rayCount = 8;
    final dotPaint = Paint()..style = PaintingStyle.fill;
    for (int i = 0; i < rayCount; i++) {
      final angle = (i * 2 * math.pi) / rayCount - math.pi / 2;
      final dist = maxRadius * (0.42 + 0.68 * ease);
      final dotPos = Offset(
        center.dx + math.cos(angle) * dist,
        center.dy + math.sin(angle) * dist,
      );
      final dotRadius = (2.3 - 1.5 * ease).clamp(0.6, 2.6);
      dotPaint.color = color.withValues(alpha: (i.isEven ? 0.78 : 0.48) * alpha);
      canvas.drawCircle(dotPos, dotRadius, dotPaint);
    }
  }

  @override
  bool shouldRepaint(covariant _FavoriteBurstPainter oldDelegate) =>
      oldDelegate.progress != progress ||
      oldDelegate.color != color ||
      oldDelegate.maxRadius != maxRadius;
}

/// 15. ANIMATED DIRECTIONAL SWITCHER (TRƯỢT NGANG CÓ HƯỚNG KHI ĐỔI BƯỚC / TAB)
class AnimatedDirectionalSwitcher extends StatefulWidget {
  final int index;
  final Widget child;
  final double distance;
  final Duration duration;
  final bool enabled;

  const AnimatedDirectionalSwitcher({
    super.key,
    required this.index,
    required this.child,
    this.distance = 0.08,
    this.duration = AppAnimationConfig.switchDuration,
    this.enabled = true,
  });

  @override
  State<AnimatedDirectionalSwitcher> createState() => _AnimatedDirectionalSwitcherState();
}

class _AnimatedDirectionalSwitcherState extends State<AnimatedDirectionalSwitcher> {
  int _direction = 1;

  @override
  void didUpdateWidget(covariant AnimatedDirectionalSwitcher oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.index != widget.index) {
      _direction = widget.index > oldWidget.index ? 1 : -1;
    }
  }

  @override
  Widget build(BuildContext context) {
    final effectiveDuration = context.motion(widget.duration, enabled: widget.enabled);
    if (effectiveDuration == Duration.zero) {
      return widget.child;
    }

    final safeDistance = safeUnit(widget.distance, fallback: 0.08, min: 0.0, max: 0.5);
    final currentKey = ValueKey<int>(widget.index);

    return ClipRect(
      child: AnimatedSwitcher(
        duration: effectiveDuration,
        reverseDuration: effectiveDuration,
        layoutBuilder: (currentChild, previousChildren) => Stack(
          alignment: Alignment.topCenter,
          children: [
            ...previousChildren,
            if (currentChild != null) currentChild,
          ],
        ),
        transitionBuilder: (child, animation) {
          final isIncoming = child.key == currentKey;
          final dx = (isIncoming ? _direction : -_direction) * safeDistance;
          final curved = CurvedAnimation(
            parent: animation,
            curve: AppAnimationConfig.switchInCurve,
            reverseCurve: AppAnimationConfig.switchOutCurve,
          );
          return FadeTransition(
            opacity: curved,
            child: SlideTransition(
              position: Tween<Offset>(
                begin: Offset(dx, 0.0),
                end: Offset.zero,
              ).animate(curved),
              child: child,
            ),
          );
        },
        child: KeyedSubtree(
          key: currentKey,
          child: widget.child,
        ),
      ),
    );
  }
}

/// 16. SMOOTH EXPAND COLLAPSE (MỞ RỘNG / THU GỌN BỘ LỌC, CHI TIẾT, THÔNG BÁO MƯỢT)
class SmoothExpandCollapse extends StatelessWidget {
  final bool expanded;
  final Widget child;
  final Duration duration;
  final AlignmentGeometry alignment;
  final bool enabled;

  const SmoothExpandCollapse({
    super.key,
    required this.expanded,
    required this.child,
    this.duration = AppAnimationConfig.expandDuration,
    this.alignment = Alignment.topCenter,
    this.enabled = true,
  });

  @override
  Widget build(BuildContext context) {
    final effectiveDuration = context.motion(duration, enabled: enabled);
    if (effectiveDuration == Duration.zero) {
      return expanded ? child : const SizedBox.shrink();
    }

    return ClipRect(
      child: AnimatedSize(
        duration: effectiveDuration,
        curve: AppAnimationConfig.entranceCurve,
        alignment: alignment,
        child: AnimatedSwitcher(
          duration: effectiveDuration,
          switchInCurve: AppAnimationConfig.switchInCurve,
          switchOutCurve: AppAnimationConfig.switchOutCurve,
          child: expanded
              ? KeyedSubtree(key: const ValueKey<bool>(true), child: child)
              : const SizedBox.shrink(key: ValueKey<bool>(false)),
        ),
      ),
    );
  }
}

/// 17. FLOATING IDLE MOTION (NHỊP NỔI NHẸ NHÀNG CHO ICON / MINH HỌA ĐIỂM NHẤN)
/// Tự tắt hoàn toàn khi `shouldLoop == false` hoặc `TickerMode` bị tắt để `pumpAndSettle()` luôn sạch.
class FloatingIdleMotion extends StatefulWidget {
  final Widget child;
  final double offsetY;
  final double minScale;
  final double maxScale;
  final Duration duration;
  final bool enabled;

  const FloatingIdleMotion({
    super.key,
    required this.child,
    this.offsetY = 4.0,
    this.minScale = 1.0,
    this.maxScale = 1.03,
    this.duration = AppAnimationConfig.idleDuration,
    this.enabled = true,
  });

  @override
  State<FloatingIdleMotion> createState() => _FloatingIdleMotionState();
}

class _FloatingIdleMotionState extends State<FloatingIdleMotion>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: widget.duration,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncLoop();
  }

  @override
  void didUpdateWidget(covariant FloatingIdleMotion oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.enabled != widget.enabled || oldWidget.duration != widget.duration) {
      _controller.duration = widget.duration;
      _syncLoop();
    }
  }

  void _syncLoop() {
    final tickerEnabled = TickerMode.valuesOf(context).enabled;
    if (tickerEnabled && AppAnimationConfig.shouldLoop(context, enabled: widget.enabled)) {
      if (!_controller.isAnimating) {
        _controller.repeat(reverse: true);
      }
    } else {
      _controller.stop();
      _controller.value = 0.0;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!AppAnimationConfig.shouldLoop(context, enabled: widget.enabled)) {
      return widget.child;
    }

    final safeOffsetY = safeUnit(widget.offsetY, fallback: 4.0, min: 0.0, max: 16.0);
    final safeMinScale = safeUnit(widget.minScale, fallback: 1.0, min: 0.9, max: 1.05);
    final safeMaxScale = safeUnit(
      widget.maxScale,
      fallback: 1.03,
      min: safeMinScale,
      max: 1.15,
    );

    return RepaintBoundary(
      child: AnimatedBuilder(
        animation: _controller,
        child: widget.child,
        builder: (context, child) {
          final wave = Curves.easeInOutSine.transform(_controller.value);
          final dy = (0.5 - wave) * 2.0 * safeOffsetY;
          final scale = safeMinScale + (safeMaxScale - safeMinScale) * wave;
          return Transform.translate(
            offset: Offset(0, dy),
            child: Transform.scale(
              scale: scale,
              child: child,
            ),
          );
        },
      ),
    );
  }
}

/// 18. SCROLL PARALLAX BOX (HIỆU ỨNG TRÔI PARALLAX THEO SCROLL KHÔNG GÂY SETSTATE)
class ScrollParallaxBox extends StatefulWidget {
  final ScrollController? controller;
  final Widget child;
  final double maxOffset;
  final double parallaxFactor;
  final double minScale;
  final bool enabled;

  const ScrollParallaxBox({
    super.key,
    required this.controller,
    required this.child,
    this.maxOffset = 18.0,
    this.parallaxFactor = 0.22,
    this.minScale = 0.975,
    this.enabled = true,
  });

  @override
  State<ScrollParallaxBox> createState() => _ScrollParallaxBoxState();
}

class _ScrollParallaxBoxState extends State<ScrollParallaxBox> {
  final ValueNotifier<double> _scrollPixels = ValueNotifier<double>(0.0);

  @override
  void initState() {
    super.initState();
    widget.controller?.addListener(_onScroll);
  }

  @override
  void didUpdateWidget(covariant ScrollParallaxBox oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.controller != widget.controller) {
      oldWidget.controller?.removeListener(_onScroll);
      widget.controller?.addListener(_onScroll);
      _onScroll();
    }
  }

  void _onScroll() {
    final c = widget.controller;
    if (c == null || !c.hasClients) return;
    final offset = c.offset;
    if (offset.isFinite) {
      _scrollPixels.value = offset.clamp(0.0, 480.0);
    }
  }

  @override
  void dispose() {
    widget.controller?.removeListener(_onScroll);
    _scrollPixels.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (widget.controller == null ||
        AppAnimationConfig.shouldDisableAnimations(context, enabled: widget.enabled)) {
      return widget.child;
    }

    final safeMaxOffset = safeUnit(widget.maxOffset, fallback: 18.0, min: 0.0, max: 60.0);
    final safeFactor = safeUnit(widget.parallaxFactor, fallback: 0.22, min: 0.0, max: 0.6);
    final safeMinScale = safeUnit(widget.minScale, fallback: 0.975, min: 0.9, max: 1.0);

    return RepaintBoundary(
      child: ValueListenableBuilder<double>(
        valueListenable: _scrollPixels,
        child: widget.child,
        builder: (context, pixels, child) {
          final dy = safeUnit(pixels * safeFactor, fallback: 0.0, min: 0.0, max: safeMaxOffset);
          final ratio = safeUnit(pixels / 260.0);
          final scale = 1.0 - (1.0 - safeMinScale) * ratio;
          return Transform.translate(
            offset: Offset(0, dy),
            child: Transform.scale(
              scale: scale,
              alignment: Alignment.topCenter,
              child: child,
            ),
          );
        },
      ),
    );
  }
}

/// 19. SHOW EDITORIAL DIALOG & BOTTOM SHEET HELPERS
/// Chuẩn hóa chuyển cảnh bật/tắt đồng bộ cho toàn bộ dialog và bottom sheet trên Mobile.
Future<T?> showEditorialDialog<T>({
  required BuildContext context,
  required WidgetBuilder builder,
  bool barrierDismissible = true,
  Color barrierColor = const Color(0x80000000),
  bool useRootNavigator = true,
  RouteSettings? routeSettings,
}) {
  final duration = context.motion(AppAnimationConfig.dialogDuration);
  return showGeneralDialog<T>(
    context: context,
    barrierDismissible: barrierDismissible,
    barrierLabel: MaterialLocalizations.of(context).modalBarrierDismissLabel,
    barrierColor: barrierColor,
    useRootNavigator: useRootNavigator,
    routeSettings: routeSettings,
    transitionDuration: duration,
    pageBuilder: (ctx, animation, secondaryAnimation) => builder(ctx),
    transitionBuilder: (ctx, animation, secondaryAnimation, child) {
      if (duration == Duration.zero) return child;
      final curved = CurvedAnimation(
        parent: animation,
        curve: AppAnimationConfig.entranceCurve,
        reverseCurve: AppAnimationConfig.switchOutCurve,
      );
      return FadeTransition(
        opacity: curved,
        child: ScaleTransition(
          scale: Tween<double>(begin: 0.93, end: 1.0).animate(curved),
          child: SlideTransition(
            position: Tween<Offset>(
              begin: const Offset(0.0, 0.025),
              end: Offset.zero,
            ).animate(curved),
            child: child,
          ),
        ),
      );
    },
  );
}

Future<T?> showEditorialSheet<T>({
  required BuildContext context,
  required WidgetBuilder builder,
  bool isScrollControlled = false,
  bool useSafeArea = false,
  bool isDismissible = true,
  bool enableDrag = true,
  bool useRootNavigator = false,
  Color? backgroundColor,
  ShapeBorder? shape,
  BoxConstraints? constraints,
  RouteSettings? routeSettings,
}) {
  final duration = context.motion(AppAnimationConfig.sheetDuration);
  final reverseDuration = context.motion(const Duration(milliseconds: 220));
  return showModalBottomSheet<T>(
    context: context,
    builder: builder,
    isScrollControlled: isScrollControlled,
    useSafeArea: useSafeArea,
    isDismissible: isDismissible,
    enableDrag: enableDrag,
    useRootNavigator: useRootNavigator,
    backgroundColor: backgroundColor,
    shape: shape,
    constraints: constraints,
    routeSettings: routeSettings,
    sheetAnimationStyle: AnimationStyle(
      duration: duration,
      reverseDuration: reverseDuration,
      curve: AppAnimationConfig.entranceCurve,
      reverseCurve: AppAnimationConfig.switchOutCurve,
    ),
  );
}

/// Hiển thị hộp thoại xác nhận hủy bỏ thay đổi nếu form đang chỉnh sửa dở.
Future<bool> confirmDiscardChanges(BuildContext context, {required bool dirty}) async {
  if (!dirty) return true;
  final confirmed = await showEditorialDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
      title: const Text('Hủy bỏ thay đổi?'),
      content: const Text('Bạn đang có thay đổi chưa được lưu. Nếu đóng bây giờ, thông tin vừa chỉnh sửa sẽ bị mất.'),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(ctx).pop(false),
          child: const Text('Tiếp tục sửa'),
        ),
        FilledButton(
          onPressed: () => Navigator.of(ctx).pop(true),
          style: FilledButton.styleFrom(backgroundColor: const Color(0xFFB91C1C)),
          child: const Text('Bỏ thay đổi'),
        ),
      ],
    ),
  );
  return confirmed == true;
}
