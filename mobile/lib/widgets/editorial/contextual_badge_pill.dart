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

  const ContextualBadgePill({
    super.key,
    required this.badge,
    this.surface = BadgeSurface.imageOverlay,
    this.maxWidth,
  });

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
        case BadgeKind.bestSeller:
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
        case BadgeKind.bestSeller:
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

    final horizPad = isOverlay ? 8.0 : 7.0;
    final vertPad = isOverlay ? 3.5 : 2.5;
    final textStyle = appFont(
      fontSize: 12,
      fontWeight: FontWeight.w600,
      color: fgColor,
      height: 1.15,
    );

    Widget buildShell(String? chosenText) {
      return Container(
        padding: EdgeInsets.symmetric(horizontal: horizPad, vertical: vertPad),
        decoration: BoxDecoration(
          color: bgColor,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: borderColor, width: 0.8),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (badge.icon != null) ...[
              Icon(badge.icon, size: 13, color: iconColor),
              if (!badge.isIconOnly && chosenText != null) const SizedBox(width: 4),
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
          limit = constraints.maxWidth.isFinite
              ? math.min(maxWidth!, constraints.maxWidth)
              : maxWidth!;
        } else {
          limit = constraints.maxWidth;
        }

        final chosen = _pickFittingVariant(
          context: context,
          variants: badge.variants,
          style: textStyle,
          limit: limit,
          chrome: (horizPad * 2) + 1.6 + (badge.icon != null ? 17.0 : 0.0) + 1.0,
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
    final effective = DefaultTextStyle.of(context).style.merge(style);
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
