import 'package:flutter/material.dart';

import '../../theme/app_colors.dart';
import '../app_animations.dart';

/// Bề mặt hiển thị cho [EditorialFavoriteButton].
enum FavoriteButtonSurface {
  /// Nằm trên nền thẻ trắng/ngà của giao diện Editorial.
  card,

  /// Nằm đè lên góc ảnh món ăn/quán ăn.
  imageOverlay,
}

/// Nút yêu thích chuẩn Modern Editorial Culinary (`DEC-015`).
///
/// Tách biệt kích thước vòng tròn trực quan ([visualSize], mặc định `40` dp)
/// và vùng chạm tối thiểu ([minHitTarget], mặc định `>= 44` dp) để vừa cân đối
/// trên thẻ hẹp (`360×640`) vừa đảm bảo dễ bấm và không cắt hiệu ứng burst.
class EditorialFavoriteButton extends StatelessWidget {
  final bool isFavorite;
  final VoidCallback? onTap;
  final String semanticsLabel;
  final String? tooltip;
  final bool enabled;
  final double iconSize;
  final double visualSize;
  final double minHitTarget;
  final FavoriteButtonSurface surface;
  final bool showBurst;

  const EditorialFavoriteButton({
    super.key,
    required this.isFavorite,
    required this.onTap,
    required this.semanticsLabel,
    this.tooltip,
    this.enabled = true,
    this.iconSize = 22,
    this.visualSize = 40,
    this.minHitTarget = 44,
    this.surface = FavoriteButtonSurface.card,
    this.showBurst = true,
  });

  @override
  Widget build(BuildContext context) {
    final safeHitTarget = minHitTarget.isFinite
        ? minHitTarget.clamp(44.0, 96.0).toDouble()
        : 44.0;
    final safeVisualSize = visualSize.isFinite
        ? visualSize.clamp(36.0, safeHitTarget).toDouble()
        : 40.0.clamp(36.0, safeHitTarget).toDouble();
    final safeIconSize = iconSize.isFinite
        ? iconSize.clamp(16.0, safeVisualSize - 8.0).toDouble()
        : 22.0.clamp(16.0, safeVisualSize - 8.0).toDouble();

    final isEnabled = enabled && onTap != null;
    final isImageOverlay = surface == FavoriteButtonSurface.imageOverlay;

    final backgroundColor = isFavorite
        ? (isImageOverlay
            ? const Color(0xFFFCE8E8).withValues(alpha: 0.96)
            : const Color(0xFFFCE8E8))
        : (isImageOverlay
            ? Colors.white.withValues(alpha: 0.94)
            : kSurfaceMuted);

    final borderColor =
        isFavorite ? const Color(0xFFE8B8B8) : kBorderStrong;

    final effectiveSemanticsLabel = semanticsLabel.trim().isNotEmpty
        ? semanticsLabel.trim()
        : (isFavorite ? 'Bỏ yêu thích' : 'Thêm vào yêu thích');

    Widget circle = AnimatedContainer(
      duration: AppAnimationConfig.scaled(
        context,
        const Duration(milliseconds: 180),
      ),
      curve: Curves.easeOutCubic,
      width: safeVisualSize,
      height: safeVisualSize,
      decoration: BoxDecoration(
        color: backgroundColor,
        shape: BoxShape.circle,
        border: Border.all(color: borderColor, width: 1.0),
        boxShadow: isImageOverlay
            ? [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.10),
                  blurRadius: 6,
                  offset: const Offset(0, 2),
                ),
              ]
            : null,
      ),
      alignment: Alignment.center,
      child: AnimatedFavoriteHeart(
        isFavorite: isFavorite,
        size: safeIconSize,
        activeColor: kBadgeRed,
        inactiveColor: kPrimary,
        showBurst: showBurst && isEnabled,
      ),
    );

    if (!isEnabled) {
      circle = Opacity(opacity: 0.55, child: circle);
    }

    Widget button = SizedBox(
      width: safeHitTarget,
      height: safeHitTarget,
      child: Material(
        color: Colors.transparent,
        clipBehavior: Clip.none,
        child: InkResponse(
          onTap: isEnabled ? onTap : null,
          customBorder: const CircleBorder(),
          containedInkWell: true,
          radius: safeHitTarget / 2,
          child: Center(child: circle),
        ),
      ),
    );

    final trimmedTooltip = tooltip?.trim();
    if (trimmedTooltip != null && trimmedTooltip.isNotEmpty) {
      button = Tooltip(
        message: trimmedTooltip,
        child: button,
      );
    }

    return Semantics(
      button: true,
      enabled: isEnabled,
      toggled: isFavorite,
      label: effectiveSemanticsLabel,
      child: ExcludeSemantics(child: button),
    );
  }
}
