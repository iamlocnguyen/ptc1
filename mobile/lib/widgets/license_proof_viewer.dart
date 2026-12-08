import 'package:flutter/material.dart';

import '../l10n/app_language.dart';
import '../models/models.dart';
import '../theme/app_colors.dart';
import '../theme/app_typography.dart';

/// Trình xem ảnh minh chứng giấy phép toàn màn hình có phóng to và vuốt ngang (`REQ-136`).
///
/// - Hỗ trợ phóng to bằng 2 ngón (`InteractiveViewer`) hoặc chạm đúp (`2.5x`).
/// - Tự khoá vuốt chuyển trang `PageView` khi người dùng đang phóng to (`scale > 1.02`).
/// - Khi tải ảnh lỗi mạng hiển thị nút "Thử lại" không làm văng ứng dụng.
/// - Tuân thủ bảng màu Editorial (`DEC-015`, không dùng hex cứng ngoài token).
class LicenseProofViewer extends StatefulWidget {
  /// Danh sách chứng chỉ có ảnh minh chứng hợp lệ.
  final List<LicenseBadgeInfo> proofs;

  /// Chỉ số ảnh mở ban đầu (`0 <= initialIndex < proofs.length`).
  final int initialIndex;

  /// Tiền tố phạm vi Hero để tránh trùng tag giữa các quán khác nhau.
  final String heroScope;

  const LicenseProofViewer({
    super.key,
    required this.proofs,
    this.initialIndex = 0,
    required this.heroScope,
  });

  /// Mở trình xem ảnh minh chứng dưới dạng route toàn màn hình.
  ///
  /// Không làm gì nếu [proofs] rỗng để tránh mở màn hình trống.
  static Future<void> open(
    BuildContext context, {
    required List<LicenseBadgeInfo> proofs,
    required int initialIndex,
    required String heroScope,
  }) {
    if (proofs.isEmpty) return Future<void>.value();
    final safeIndex = initialIndex.clamp(0, proofs.length - 1);
    return Navigator.of(context).push<void>(
      PageRouteBuilder<void>(
        opaque: true,
        barrierColor: kPrimary,
        pageBuilder: (_, __, ___) => LicenseProofViewer(
          proofs: proofs,
          initialIndex: safeIndex,
          heroScope: heroScope,
        ),
        transitionsBuilder: (_, animation, __, child) =>
            FadeTransition(opacity: animation, child: child),
      ),
    );
  }

  @override
  State<LicenseProofViewer> createState() => _LicenseProofViewerState();
}

class _LicenseProofViewerState extends State<LicenseProofViewer> {
  late final PageController _pageController;
  late int _currentIndex;
  bool _isZoomed = false;

  @override
  void initState() {
    super.initState();
    _currentIndex = widget.initialIndex.clamp(0, widget.proofs.length - 1);
    _pageController = PageController(initialPage: _currentIndex);
  }

  @override
  void dispose() {
    _pageController.dispose();
    super.dispose();
  }

  void _onZoomChanged(bool zoomed) {
    if (_isZoomed == zoomed || !mounted) return;
    setState(() => _isZoomed = zoomed);
  }

  @override
  Widget build(BuildContext context) {
    final current = widget.proofs[_currentIndex];
    final hasMultiple = widget.proofs.length > 1;

    return Scaffold(
      backgroundColor: kPrimary,
      body: SafeArea(
        child: Column(
          children: [
            // Thanh tiêu đề trên cùng: tên chứng chỉ + chỉ số trang + nút đóng >= 48dp
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
              child: Row(
                children: [
                  Expanded(
                    child: Semantics(
                      liveRegion: true,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            current.label,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                              color: kSurfaceWhite,
                            ),
                          ),
                          if (hasMultiple)
                            Text(
                              trArgs('license_proof_page_counter', {
                                'current': '${_currentIndex + 1}',
                                'total': '${widget.proofs.length}',
                              }),
                              style: appFont(
                                fontSize: 12,
                                fontWeight: FontWeight.w500,
                                color: kBorderStrong,
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                  IconButton(
                    key: const ValueKey('license_proof_viewer_close'),
                    tooltip: tr('license_proof_close'),
                    constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                    icon: const Icon(Icons.close_rounded, color: kSurfaceWhite, size: 26),
                    onPressed: () => Navigator.of(context).maybePop(),
                  ),
                ],
              ),
            ),

            // Vùng ảnh chính có thể phóng to & vuốt ngang giữa các chứng chỉ
            Expanded(
              child: PageView.builder(
                controller: _pageController,
                physics: _isZoomed
                    ? const NeverScrollableScrollPhysics()
                    : const BouncingScrollPhysics(),
                itemCount: widget.proofs.length,
                onPageChanged: (index) {
                  setState(() {
                    _currentIndex = index;
                    _isZoomed = false;
                  });
                },
                itemBuilder: (context, index) {
                  final proof = widget.proofs[index];
                  return _ZoomableProofPage(
                    proof: proof,
                    heroTag: '${widget.heroScope}_proof_${proof.code}',
                    onZoomChanged: _onZoomChanged,
                  );
                },
              ),
            ),

            // Chấm chỉ báo trang khi quán có nhiều hơn 1 ảnh chứng chỉ
            if (hasMultiple)
              Padding(
                padding: const EdgeInsets.only(top: 10, bottom: 14),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: List.generate(widget.proofs.length, (i) {
                    final active = i == _currentIndex;
                    return AnimatedContainer(
                      duration: const Duration(milliseconds: 180),
                      margin: const EdgeInsets.symmetric(horizontal: 4),
                      width: active ? 18 : 6,
                      height: 6,
                      decoration: BoxDecoration(
                        color: active ? kBestSellerBorder : kBorderStrong,
                        borderRadius: BorderRadius.circular(999),
                      ),
                    );
                  }),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// Một trang ảnh trong [LicenseProofViewer] quản lý riêng [TransformationController]
/// và trạng thái thử lại khi lỗi mạng.
class _ZoomableProofPage extends StatefulWidget {
  final LicenseBadgeInfo proof;
  final String heroTag;
  final ValueChanged<bool> onZoomChanged;

  const _ZoomableProofPage({
    required this.proof,
    required this.heroTag,
    required this.onZoomChanged,
  });

  @override
  State<_ZoomableProofPage> createState() => _ZoomableProofPageState();
}

class _ZoomableProofPageState extends State<_ZoomableProofPage> {
  static const double _doubleTapScale = 2.5;
  final TransformationController _transformController = TransformationController();
  int _retryAttempt = 0;

  @override
  void initState() {
    super.initState();
    _transformController.addListener(_handleTransformChanged);
  }

  @override
  void dispose() {
    _transformController.removeListener(_handleTransformChanged);
    _transformController.dispose();
    super.dispose();
  }

  void _handleTransformChanged() {
    final scale = _transformController.value.getMaxScaleOnAxis();
    widget.onZoomChanged(scale > 1.02);
  }

  void _handleDoubleTap(TapDownDetails details) {
    final currentScale = _transformController.value.getMaxScaleOnAxis();
    if (currentScale > 1.05) {
      _transformController.value = Matrix4.identity();
      widget.onZoomChanged(false);
      return;
    }
    // Phóng to 2.5x tập trung quanh vị trí người dùng vừa chạm đúp
    final pos = details.localPosition;
    final dx = -pos.dx * (_doubleTapScale - 1);
    final dy = -pos.dy * (_doubleTapScale - 1);
    _transformController.value = Matrix4.identity()
      ..translateByDouble(dx, dy, 0, 1)
      ..scaleByDouble(_doubleTapScale, _doubleTapScale, 1, 1);
    widget.onZoomChanged(true);
  }

  @override
  Widget build(BuildContext context) {
    final url = widget.proof.proofImageUrl;
    if (url == null || url.isEmpty) {
      return _buildErrorState();
    }

    TapDownDetails? lastDoubleTapDetails;

    return GestureDetector(
      onDoubleTapDown: (details) => lastDoubleTapDetails = details,
      onDoubleTap: () {
        if (lastDoubleTapDetails != null) {
          _handleDoubleTap(lastDoubleTapDetails!);
        }
      },
      child: InteractiveViewer(
        transformationController: _transformController,
        minScale: 1.0,
        maxScale: 4.0,
        child: Center(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            child: Hero(
              tag: widget.heroTag,
              child: Image.network(
                url,
                key: ValueKey('${url}_$_retryAttempt'),
                fit: BoxFit.contain,
                loadingBuilder: (context, child, progress) {
                  if (progress == null) return child;
                  return const Center(
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: kSurfaceWhite,
                    ),
                  );
                },
                errorBuilder: (_, __, ___) => _buildErrorState(),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildErrorState() {
    return Center(
      child: FittedBox(
        fit: BoxFit.scaleDown,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.broken_image_outlined, color: kBorderStrong, size: 42),
              const SizedBox(height: 10),
              Text(
                tr('license_proof_load_failed'),
                style: appFont(fontSize: 14, color: kSurfaceWhite),
              ),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                key: const ValueKey('license_proof_viewer_retry'),
                onPressed: () => setState(() => _retryAttempt++),
                style: OutlinedButton.styleFrom(
                  foregroundColor: kSurfaceWhite,
                  side: const BorderSide(color: kBorderStrong),
                ),
                icon: const Icon(Icons.refresh_rounded, size: 16),
                label: Text(tr('license_proof_retry')),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
