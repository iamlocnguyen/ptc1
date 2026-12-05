import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../../theme/app_colors.dart';
import '../../theme/app_typography.dart';
import '../../utils/contextual_badge.dart';

/// Pill nhãn ngữ cảnh chuẩn Classic Monochrome Editorial (`fontSize >= 12`, `IgnorePointer`).
/// Tự chọn biến thể ngắn hơn trong [ContextualBadge.variants] bằng [TextPainter] để không cắt mất số liệu.
class ContextualBadgePill extends StatelessWidget {
  final ContextualBadge badge;
  final BadgeSurface surface;
  final double? maxWidth;

  static const double inlineHorizPad = 10.0;
  static const double inlineVertPad = 4.0;
  static const double inlineIconSize = 15.0;
  static const double inlineIconGap = 5.0;
  static const double inlineFontSize = 13.0;
  static const double overlayHorizPad = 8.0;
  static const double overlayVertPad = 3.5;
  static const double overlayIconSize = 13.0;
  static const double overlayIconGap = 4.0;
  static const double overlayFontSize = 12.0;
  static const double borderWidth = 0.8;
  static const double textHeight = 1.15;

  const ContextualBadgePill({
    super.key,
    required this.badge,
    this.surface = BadgeSurface.imageOverlay,
    this.maxWidth,
  });

  static TextStyle _baseTextStyle(
    BuildContext context,
    Color fgColor, {
    required bool isOverlay,
  }) {
    final boldText = MediaQuery.maybeOf(context)?.boldText ?? false;
    return appFont(
      fontSize: isOverlay ? overlayFontSize : inlineFontSize,
      fontWeight: boldText ? FontWeight.w700 : FontWeight.w600,
      color: fgColor,
      height: textHeight,
    ).copyWith(inherit: false);
  }

  static double _chromeWidth({
    required double horizPad,
    required double iconSize,
    required double iconGap,
    required bool hasIcon,
  }) {
    return (horizPad + borderWidth) * 2 + (hasIcon ? iconSize + iconGap : 0.0) + 1.0;
  }

  /// Đo trước nhãn và kích thước pill ở chế độ [BadgeSurface.inline] để [EditorialMagazineCard]
  /// tính toán chiều cao [Wrap] tất định ngay cả trên thẻ hẹp ở `textScale = 1.3`.
  static ({String? label, Size size}) measureInline(
    BuildContext context,
    ContextualBadge badge,
    double maxWidth,
  ) {
    const vertChrome = (inlineVertPad + borderWidth) * 2;
    if (badge.isIconOnly || badge.variants.isEmpty) {
      final hasIcon = badge.icon != null;
      final w = (inlineHorizPad + borderWidth) * 2 + (hasIcon ? inlineIconSize : 0.0) + 1.0;
      final h = vertChrome + (hasIcon ? inlineIconSize : 0.0);
      return (
        label: null,
        size: Size(maxWidth.isFinite ? math.min(w, maxWidth) : w, h),
      );
    }

    final hasIcon = badge.icon != null;
    final style = _baseTextStyle(context, kTextDark, isOverlay: false);
    final chrome = _chromeWidth(
      horizPad: inlineHorizPad,
      iconSize: inlineIconSize,
      iconGap: inlineIconGap,
      hasIcon: hasIcon,
    );
    final chosen = _pickFittingVariant(
      context: context,
      variants: badge.variants,
      style: style,
      limit: maxWidth,
      chrome: chrome,
    );

    final room = maxWidth.isFinite ? math.max(0.0, maxWidth - chrome) : double.infinity;
    final painter = TextPainter(
      text: TextSpan(text: chosen, style: style),
      textDirection: Directionality.of(context),
      textScaler: MediaQuery.textScalerOf(context),
      locale: Localizations.maybeLocaleOf(context),
      maxLines: 1,
    )..layout(maxWidth: room);
    final textW = painter.width.ceilToDouble();
    final textH = painter.height.ceilToDouble();
    painter.dispose();

    final rawW = textW + chrome + 1.0;
    final w = maxWidth.isFinite ? math.min(rawW, maxWidth) : rawW;
    final h = math.max(textH, hasIcon ? inlineIconSize : 0.0) + vertChrome;
    return (label: chosen, size: Size(w, h));
  }

  @override
  Widget build(BuildContext context) {
    final isOverlay = surface == BadgeSurface.imageOverlay;
    final Color bgColor;
    final Color borderColor;
    final Color fgColor;
    final Color iconColor;

    if (isOverlay) {
      bgColor = kPrimary.withValues(alpha: 0.88);
      borderColor = Colors.white.withValues(alpha: 0.16);
      fgColor = Colors.white;
      switch (badge.kind) {
        case BadgeKind.highScore:
        case BadgeKind.topFavorite:
          iconColor = kAmberGold;
          break;
        case BadgeKind.license:
        case BadgeKind.calories:
        case BadgeKind.saving:
          iconColor = Colors.white;
          break;
      }
    } else {
      switch (badge.kind) {
        case BadgeKind.highScore:
          bgColor = kAmberSoftBg;
          borderColor = kBorderStrong;
          fgColor = kTextDark;
          iconColor = kAmberGold;
          break;
        case BadgeKind.license:
          bgColor = kPrimarySoft;
          borderColor = kBorderStrong;
          fgColor = kBadgeGreen;
          iconColor = kBadgeGreen;
          break;
        case BadgeKind.calories:
          bgColor = kSurfaceMuted;
          borderColor = kBorderStrong;
          fgColor = kTerracotta;
          iconColor = kTerracotta;
          break;
        case BadgeKind.saving:
          bgColor = kPrimarySoft;
          borderColor = kBorderStrong;
          fgColor = kBadgeGreen;
          iconColor = kBadgeGreen;
          break;
        case BadgeKind.topFavorite:
          bgColor = kPrimarySoft;
          borderColor = kBorderStrong;
          fgColor = kPrimary;
          iconColor = kBadgeRed;
          break;
      }
    }

    final horizPad = isOverlay ? overlayHorizPad : inlineHorizPad;
    final vertPad = isOverlay ? overlayVertPad : inlineVertPad;
    final iconSz = isOverlay ? overlayIconSize : inlineIconSize;
    final iconSp = isOverlay ? overlayIconGap : inlineIconGap;
    final textStyle = _baseTextStyle(context, fgColor, isOverlay: isOverlay);

    Widget buildShell(String? chosenText) {
      return Container(
        padding: EdgeInsets.symmetric(horizontal: horizPad, vertical: vertPad),
        decoration: BoxDecoration(
          color: bgColor,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: borderColor, width: borderWidth),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (badge.icon != null) ...[
              Icon(badge.icon, size: iconSz, color: iconColor),
              if (!badge.isIconOnly && chosenText != null) SizedBox(width: iconSp),
            ],
            if (!badge.isIconOnly && chosenText != null)
              Flexible(
                child: Text(
                  chosenText,
                  maxLines: 1,
                  softWrap: false,
                  overflow: TextOverflow.ellipsis,
                  style: textStyle,
                ),
              ),
          ],
        ),
      );
    }

    if (badge.isIconOnly || badge.variants.isEmpty) {
      return IgnorePointer(
        child: Semantics(
          label: badge.semanticsLabel.isNotEmpty ? badge.semanticsLabel : badge.label,
          excludeSemantics: true,
          child: buildShell(null),
        ),
      );
    }

    return LayoutBuilder(
      builder: (context, constraints) {
        final double limit;
        if (maxWidth != null && maxWidth!.isFinite && maxWidth! > 0) {
          limit = constraints.maxWidth.isFinite ? math.min(maxWidth!, constraints.maxWidth) : maxWidth!;
        } else {
          limit = constraints.maxWidth;
        }

        final chosen = _pickFittingVariant(
          context: context,
          variants: badge.variants,
          style: textStyle,
          limit: limit,
          chrome: _chromeWidth(
            horizPad: horizPad,
            iconSize: iconSz,
            iconGap: iconSp,
            hasIcon: badge.icon != null,
          ),
        );

        Widget shell = buildShell(chosen);
        if (limit.isFinite && limit > 0) {
          shell = ConstrainedBox(
            constraints: BoxConstraints(maxWidth: limit),
            child: shell,
          );
        }

        return IgnorePointer(
          child: Semantics(
            label: badge.semanticsLabel.isNotEmpty ? badge.semanticsLabel : chosen,
            excludeSemantics: true,
            child: shell,
          ),
        );
      },
    );
  }

  static String _pickFittingVariant({
    required BuildContext context,
    required List<String> variants,
    required TextStyle style,
    required double limit,
    required double chrome,
  }) {
    if (!limit.isFinite || variants.length == 1) {
      return variants.first;
    }
    final room = (limit - chrome).clamp(0.0, double.infinity);
    final effective = style.inherit ? DefaultTextStyle.of(context).style.merge(style) : style;
    final scaler = MediaQuery.textScalerOf(context);
    final direction = Directionality.of(context);
    final locale = Localizations.maybeLocaleOf(context);

    for (final v in variants) {
      final painter = TextPainter(
        text: TextSpan(text: v, style: effective),
        textDirection: direction,
        textScaler: scaler,
        locale: locale,
        maxLines: 1,
      )..layout(maxWidth: room);
      final fits = !painter.didExceedMaxLines && painter.minIntrinsicWidth <= room;
      painter.dispose();
      if (fits) return v;
    }
    return variants.last;
  }
}
