import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../theme/app_colors.dart';

/// Widget hiển thị ảnh đại diện cửa hàng (`restaurants.image_url`) chuẩn Editorial:
/// Ảnh cửa hàng thật -> Placeholder cửa hàng trung tính (không lấy ảnh món ăn thay ảnh quán).
class RestaurantImage extends StatelessWidget {
  final Restaurant restaurant;
  final double? width;
  final double? height;
  final BoxFit fit;
  final BorderRadius? borderRadius;
  final bool showSourceBadge;
  final String? heroTag;
  final ImageProvider? storeImageProvider;

  const RestaurantImage({
    super.key,
    required this.restaurant,
    this.width,
    this.height,
    this.fit = BoxFit.cover,
    this.borderRadius,
    this.showSourceBadge = false,
    this.heroTag,
    this.storeImageProvider,
  });

  int? _toCachePx(double? logicalSize, double dpr) {
    if (logicalSize == null || !logicalSize.isFinite || logicalSize <= 0) {
      return null;
    }
    return (logicalSize * dpr).round().clamp(1, 2048);
  }

  Widget _buildStorefrontPlaceholder() {
    return Container(
      key: const ValueKey('restaurant_image_fallback'),
      width: width,
      height: height,
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFF1F2937), Color(0xFF111827)],
        ),
      ),
      alignment: Alignment.center,
      child: Icon(
        Icons.storefront_outlined,
        size: 40,
        color: Colors.white.withValues(alpha: 0.45),
      ),
    );
  }

  Widget _buildImageContent(BuildContext context) {
    final dpr = MediaQuery.devicePixelRatioOf(context);
    final cacheW = _toCachePx(width, dpr);
    final cacheH = _toCachePx(height, dpr);
    final storeUrl = restaurant.storeImageUrl;

    if (storeImageProvider != null) {
      return Image(
        key: const ValueKey('restaurant_store_image'),
        image: storeImageProvider!,
        width: width,
        height: height,
        fit: fit,
        errorBuilder: (_, __, ___) => _buildStorefrontPlaceholder(),
      );
    }
    if (storeUrl != null) {
      return Image.network(
        storeUrl,
        key: const ValueKey('restaurant_store_image'),
        width: width,
        height: height,
        cacheWidth: cacheW,
        cacheHeight: cacheH,
        fit: fit,
        loadingBuilder: (context, child, loadingProgress) {
          if (loadingProgress == null) return child;
          return Container(
            width: width,
            height: height,
            color: kSurfaceMuted,
            alignment: Alignment.center,
            child: Icon(
              Icons.storefront_outlined,
              size: 32,
              color: kTextSecondary.withValues(alpha: 0.35),
            ),
          );
        },
        errorBuilder: (_, __, ___) => _buildStorefrontPlaceholder(),
      );
    }
    return _buildStorefrontPlaceholder();
  }

  Widget? _buildSourceBadge() {
    if (!showSourceBadge) return null;
    final source = restaurant.imageSource;
    if (source == RestaurantImageSource.none) return null;

    final isDishOnly = source == RestaurantImageSource.dish;
    return Positioned(
      bottom: 12,
      right: 16,
      child: Container(
        key: isDishOnly
            ? const ValueKey('restaurant_image_source_chip')
            : const ValueKey('restaurant_store_photo_chip'),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(
          color: Colors.black.withValues(alpha: 0.6),
          borderRadius: BorderRadius.circular(14),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              isDishOnly ? Icons.restaurant_menu_rounded : Icons.storefront_outlined,
              size: 13,
              color: Colors.white,
            ),
            const SizedBox(width: 4),
            Text(
              isDishOnly ? tr('dish_illustration_photo') : tr('photos'),
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: Colors.white,
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final badge = _buildSourceBadge();
    Widget imageLayer = _buildImageContent(context);
    if (heroTag != null) {
      imageLayer = Hero(
        tag: heroTag!,
        transitionOnUserGestures: true,
        flightShuttleBuilder: (_, __, ___, ____, toHeroContext) => Material(
          type: MaterialType.transparency,
          child: (toHeroContext.widget as Hero).child,
        ),
        child: imageLayer,
      );
    }

    final content = SizedBox(
      width: width,
      height: height,
      child: Stack(
        fit: StackFit.expand,
        children: [
          imageLayer,
          if (badge != null) badge,
        ],
      ),
    );

    if (borderRadius != null) {
      return ClipRRect(
        borderRadius: borderRadius!,
        child: content,
      );
    }
    return content;
  }
}
