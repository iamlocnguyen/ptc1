import 'package:flutter/material.dart';
import '../../theme/app_colors.dart';
import '../app_animations.dart';

/// Thẻ bề mặt chuẩn Modern Editorial Culinary (nền trắng tinh, viền mảnh #EFECE6, bóng mịn).
class EditorialSurface extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final EdgeInsetsGeometry? margin;
  final double borderRadius;
  final Color color;
  final Color? borderColor;
  final Gradient? gradient;
  final bool elevated;
  final bool pressable;
  final VoidCallback? onTap;

  const EditorialSurface({
    super.key,
    required this.child,
    this.padding,
    this.margin,
    this.borderRadius = kRadiusMedium,
    this.color = kSurfaceWhite,
    this.borderColor,
    this.gradient,
    this.elevated = false,
    this.pressable = true,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(borderRadius);
    final decoration = BoxDecoration(
      color: gradient == null ? color : null,
      gradient: gradient,
      borderRadius: radius,
      border: Border.all(color: borderColor ?? kBorderColor, width: 1),
      boxShadow: elevated ? kElevatedShadow : kCardShadow,
    );

    if (onTap == null) {
      return Container(
        margin: margin,
        padding: padding,
        decoration: decoration,
        child: child,
      );
    }

    final surface = Container(
      margin: margin,
      decoration: decoration,
      child: Material(
        color: Colors.transparent,
        borderRadius: radius,
        child: InkWell(
          onTap: onTap,
          borderRadius: radius,
          child: Padding(
            padding: padding ?? EdgeInsets.zero,
            child: child,
          ),
        ),
      ),
    );

    if (!pressable) return surface;
    return PressableScale(
      scale: 0.985,
      child: surface,
    );
  }
}

/// Tiêu đề khu vực chuẩn Editorial với nút hành động bên phải linh hoạt chống overflow 360px.
class EditorialSectionHeader extends StatelessWidget {
  final String title;
  final String? subtitle;
  final String? actionLabel;
  final VoidCallback? onActionTap;

  const EditorialSectionHeader({
    super.key,
    required this.title,
    this.subtitle,
    this.actionLabel,
    this.onActionTap,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Expanded(
              child: Text(
                title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                  letterSpacing: -0.3,
                  height: 1.25,
                ),
              ),
            ),
            if (actionLabel != null && onActionTap != null) ...[
              const SizedBox(width: 8),
              PressableScale(
                scale: 0.95,
                child: InkWell(
                  onTap: onActionTap,
                  borderRadius: BorderRadius.circular(20),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          actionLabel!,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: kPrimary,
                          ),
                        ),
                        const SizedBox(width: 2),
                        const Icon(
                          Icons.chevron_right_rounded,
                          size: 17,
                          color: kPrimary,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ],
        ),
        if (subtitle != null && subtitle!.trim().isNotEmpty) ...[
          const SizedBox(height: 3),
          Text(
            subtitle!,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              fontSize: 13,
              color: kTextSecondary,
              height: 1.35,
            ),
          ),
        ],
      ],
    );
  }
}

/// Nhãn trạng thái nhỏ gọn (Bán chạy, Calo, Ngữ cảnh) chuẩn Editorial.
class EditorialPillBadge extends StatelessWidget {
  final String label;
  final Color backgroundColor;
  final Color textColor;
  final IconData? icon;

  const EditorialPillBadge({
    super.key,
    required this.label,
    this.backgroundColor = kTealSoftBg,
    this.textColor = kPrimary,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedContainer(
      duration: context.motion(const Duration(milliseconds: 200)),
      curve: AppAnimationConfig.entranceCurve,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 12, color: textColor),
            const SizedBox(width: 4),
          ],
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 11.5,
                fontWeight: FontWeight.w600,
                color: textColor,
                height: 1.1,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
