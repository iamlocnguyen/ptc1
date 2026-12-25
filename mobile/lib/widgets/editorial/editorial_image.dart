import 'package:flutter/material.dart';
import '../../theme/app_colors.dart';
import '../app_animations.dart';
import '../offline_cached_image.dart';

/// Ảnh ẩm thực chuẩn Editorial (thuần hiển thị, không chứa logic gọi API).
///
/// Tuân thủ tuyệt đối chính sách Zero-Duplicate Image (DEC-014):
/// khi `imageUrl` là `null`/rỗng hoặc tải lỗi mạng, hiển thị placeholder trung tính
/// (không bao giờ dùng ảnh của quán ăn khác thay thế).
class EditorialImage extends StatelessWidget {
  final String? imageUrl;
  final String? assetPath;
  final ImageProvider? imageProvider;
  final double? width;
  final double? height;
  final BoxFit fit;
  final BorderRadius? borderRadius;
  final IconData fallbackIcon;
  final String? semanticLabel;

  const EditorialImage({
    super.key,
    this.imageUrl,
    this.assetPath,
    this.imageProvider,
    this.width,
    this.height,
    this.fit = BoxFit.cover,
    this.borderRadius,
    this.fallbackIcon = Icons.restaurant_outlined,
    this.semanticLabel,
  });

  static bool isValidNetworkUrl(String? url) {
    if (url == null) return false;
    final trimmed = url.trim();
    if (trimmed.isEmpty) return false;
    final uri = Uri.tryParse(trimmed);
    if (uri == null) return false;
    return (uri.scheme == 'http' || uri.scheme == 'https') && uri.host.isNotEmpty;
  }

  int? _toCachePx(double? logicalSize, double dpr) {
    if (logicalSize == null || !logicalSize.isFinite || logicalSize <= 0) {
      return null;
    }
    return (logicalSize * dpr).round().clamp(1, 2048);
  }

  @override
  Widget build(BuildContext context) {
    final dpr = MediaQuery.devicePixelRatioOf(context);
    final cacheW = _toCachePx(width, dpr);
    final cacheH = _toCachePx(height, dpr);
    Widget content;

    if (imageProvider != null) {
      content = Image(
        image: imageProvider!,
        width: width,
        height: height,
        fit: fit,
        semanticLabel: semanticLabel,
        frameBuilder: _buildFadeFrame,
        errorBuilder: (_, __, ___) => _buildNeutralFallback(),
      );
    } else if (assetPath != null && assetPath!.trim().isNotEmpty) {
      content = Image.asset(
        assetPath!,
        width: width,
        height: height,
        cacheWidth: cacheW,
        cacheHeight: cacheH,
        fit: fit,
        semanticLabel: semanticLabel,
        errorBuilder: (_, __, ___) => _buildNeutralFallback(),
      );
    } else if (isValidNetworkUrl(imageUrl)) {
      content = OfflineCachedImage(
        url: imageUrl!.trim(),
        width: width,
        height: height,
        cacheWidth: cacheW,
        cacheHeight: cacheH,
        fit: fit,
        semanticLabel: semanticLabel,
        frameBuilder: _buildFadeFrame,
        loadingBuilder: (context, child, loadingProgress) {
          if (loadingProgress == null) return child;
          return _buildLoadingSurface();
        },
        errorBuilder: (_, __, ___) => _buildNeutralFallback(),
      );
    } else {
      content = _buildNeutralFallback();
    }

    if (borderRadius != null) {
      return ClipRRect(
        borderRadius: borderRadius!,
        child: content,
      );
    }
    return content;
  }

  Widget _buildFadeFrame(
    BuildContext context,
    Widget child,
    int? frame,
    bool wasSynchronouslyLoaded,
  ) {
    if (wasSynchronouslyLoaded || AppAnimationConfig.shouldDisableAnimations(context)) {
      return child;
    }
    return AnimatedOpacity(
      opacity: frame == null ? 0.0 : 1.0,
      duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 240)),
      curve: Curves.easeOut,
      child: child,
    );
  }

  Widget _buildLoadingSurface() {
    return ShimmerLoadingWrapper(
      isLoading: true,
      child: Container(
        width: width,
        height: height,
        color: kSurfaceMuted,
        alignment: Alignment.center,
        child: Icon(
          fallbackIcon,
          size: 24,
          color: kTextSecondary.withValues(alpha: 0.3),
        ),
      ),
    );
  }

  Widget _buildNeutralFallback() {
    return Container(
      key: const ValueKey('editorial_image_fallback'),
      width: width,
      height: height,
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFFF3F1EC), Color(0xFFE9E5DC)],
        ),
      ),
      alignment: Alignment.center,
      child: Icon(
        fallbackIcon,
        size: 28,
        color: kPrimary.withValues(alpha: 0.42),
      ),
    );
  }
}
