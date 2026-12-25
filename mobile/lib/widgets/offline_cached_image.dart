import 'dart:io';

import 'package:flutter/material.dart';

import '../services/network_status.dart';
import '../services/offline_image_cache_service.dart';

/// Drop-in replacement cho [Image.network] có hỗ trợ cache đĩa ngoại tuyến.
///
/// - Khi đã có file trên đĩa -> hiển thị bằng [Image.file] (dùng được cả khi mất mạng).
/// - Khi chưa có file và đang online -> hiển thị bằng [Image.network] đồng thời tải ngầm
///   lưu vào đĩa để lần sau (kể cả lúc ngoại tuyến) vẫn hiện được ảnh.
/// - Khi chưa có file và đang ngoại tuyến -> hiển thị ngay [errorBuilder].
class OfflineCachedImage extends StatefulWidget {
  final String url;
  final double? width;
  final double? height;
  final int? cacheWidth;
  final int? cacheHeight;
  final BoxFit fit;
  final String? semanticLabel;
  final ImageFrameBuilder? frameBuilder;
  final ImageLoadingBuilder? loadingBuilder;
  final Widget Function(BuildContext, Object, StackTrace?)? errorBuilder;

  const OfflineCachedImage({
    super.key,
    required this.url,
    this.width,
    this.height,
    this.cacheWidth,
    this.cacheHeight,
    this.fit = BoxFit.cover,
    this.semanticLabel,
    this.frameBuilder,
    this.loadingBuilder,
    this.errorBuilder,
  });

  @override
  State<OfflineCachedImage> createState() => _OfflineCachedImageState();
}

class _OfflineCachedImageState extends State<OfflineCachedImage> {
  File? _cachedFile;
  bool _checkedDisk = false;

  @override
  void initState() {
    super.initState();
    _resolveCache();
  }

  @override
  void didUpdateWidget(covariant OfflineCachedImage oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.url != widget.url) {
      _resolveCache();
    }
  }

  void _resolveCache() {
    final url = widget.url.trim();
    final syncFile = OfflineImageCacheService.instance.getCachedFileSync(url);
    if (syncFile != null) {
      _cachedFile = syncFile;
      _checkedDisk = true;
      return;
    }

    _cachedFile = null;
    _checkedDisk = false;

    final cache = OfflineImageCacheService.instance;
    cache.getCachedFile(url).then((diskFile) {
      if (!mounted || widget.url.trim() != url) return;
      if (diskFile != null) {
        setState(() {
          _cachedFile = diskFile;
          _checkedDisk = true;
        });
      } else {
        setState(() => _checkedDisk = true);
        if (!NetworkStatus.instance.isOffline.value) {
          cache.prefetch([url]);
        }
      }
    });
  }

  Widget _buildFallback(BuildContext context, Object error, StackTrace? stack) {
    if (widget.errorBuilder != null) {
      return widget.errorBuilder!(context, error, stack);
    }
    return SizedBox(width: widget.width, height: widget.height);
  }

  @override
  Widget build(BuildContext context) {
    final file = _cachedFile;
    if (file != null) {
      return Image.file(
        file,
        width: widget.width,
        height: widget.height,
        cacheWidth: widget.cacheWidth,
        cacheHeight: widget.cacheHeight,
        fit: widget.fit,
        semanticLabel: widget.semanticLabel,
        frameBuilder: widget.frameBuilder,
        errorBuilder: _buildFallback,
      );
    }

    if (NetworkStatus.instance.isOffline.value) {
      if (!_checkedDisk) {
        return SizedBox(width: widget.width, height: widget.height);
      }
      return _buildFallback(context, StateError('Image not cached offline'), null);
    }

    return Image.network(
      widget.url.trim(),
      width: widget.width,
      height: widget.height,
      cacheWidth: widget.cacheWidth,
      cacheHeight: widget.cacheHeight,
      fit: widget.fit,
      semanticLabel: widget.semanticLabel,
      frameBuilder: widget.frameBuilder,
      loadingBuilder: widget.loadingBuilder,
      errorBuilder: _buildFallback,
    );
  }
}
