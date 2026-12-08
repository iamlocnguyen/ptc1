import 'package:flutter/material.dart';

import '../l10n/app_language.dart';
import '../models/models.dart';
import '../theme/app_colors.dart';
import '../theme/app_typography.dart';
import 'license_proof_viewer.dart';

/// Mục hiển thị ảnh minh chứng các giấy phép/chứng chỉ ngay dưới thông tin quán ăn (`REQ-136`).
///
/// - Trả về [SizedBox.shrink] khi [proofs] rỗng (tuân thủ `DEC-014`: không dựng placeholder giả).
/// - Dùng [SingleChildScrollView] + [Row] (không khóa chiều cao cứng) để chịu được
///   `textScale >= 1.3`..`2.0` mà không bị lỗi `RenderFlex` overflow.
/// - Thumbnail giữ tỷ lệ giấy phép 3:4 với `Alignment.topCenter` để không cắt mất tiêu đề giấy phép;
///   chạm vào ảnh mở [LicenseProofViewer] toàn màn hình để phóng to đọc chi tiết.
class RestaurantLicenseProofsSection extends StatelessWidget {
  /// ID quán ăn dùng tạo phạm vi Hero tag duy nhất.
  final int restaurantId;

  /// Danh sách chứng chỉ đang kích hoạt có ảnh minh chứng hợp lệ (`Restaurant.licenseProofs`).
  final List<LicenseBadgeInfo> proofs;

  /// Callback tuỳ chọn khi người dùng chạm 1 ảnh chứng chỉ; mặc định mở [LicenseProofViewer].
  final void Function(int index, LicenseBadgeInfo badge)? onTapProof;

  const RestaurantLicenseProofsSection({
    super.key,
    required this.restaurantId,
    required this.proofs,
    this.onTapProof,
  });

  @override
  Widget build(BuildContext context) {
    if (proofs.isEmpty) return const SizedBox.shrink();

    // Co giãn chiều rộng thẻ nhẹ theo cỡ chữ hệ thống nhưng chặn trần 1.35x để vẫn lộ thẻ kế tiếp
    final scale = MediaQuery.textScalerOf(context).scale(1.0).clamp(1.0, 1.35);
    final double cardWidth = 128.0 * scale;
    final String heroScope = 'restaurant_$restaurantId';

    return Padding(
      key: const ValueKey('restaurant_license_proofs_section'),
      padding: const EdgeInsets.fromLTRB(0, 16, 0, 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: Semantics(
              header: true,
              child: Row(
                children: [
                  const Icon(
                    Icons.verified_outlined,
                    size: 17,
                    color: kTextDark,
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      tr('license_proofs_section_title'),
                      style: appFont(
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 10),
          SingleChildScrollView(
            key: PageStorageKey<String>('restaurant_license_proofs_scroll_$restaurantId'),
            scrollDirection: Axis.horizontal,
            physics: const BouncingScrollPhysics(),
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (int i = 0; i < proofs.length; i++) ...[
                  if (i > 0) const SizedBox(width: 12),
                  _LicenseProofCard(
                    badge: proofs[i],
                    width: cardWidth,
                    heroTag: '${heroScope}_proof_${proofs[i].code}',
                    onTap: () {
                      if (onTapProof != null) {
                        onTapProof!(i, proofs[i]);
                      } else {
                        LicenseProofViewer.open(
                          context,
                          proofs: proofs,
                          initialIndex: i,
                          heroScope: heroScope,
                        );
                      }
                    },
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Thẻ thumbnail ảnh minh chứng giấy phép (khung 3:4 + tên chứng chỉ phía dưới).
class _LicenseProofCard extends StatelessWidget {
  final LicenseBadgeInfo badge;
  final double width;
  final String heroTag;
  final VoidCallback onTap;

  const _LicenseProofCard({
    required this.badge,
    required this.width,
    required this.heroTag,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final proofUrl = badge.proofImageUrl!;
    final dpr = MediaQuery.devicePixelRatioOf(context);
    final cacheW = (width * dpr).round().clamp(1, 1024);

    return Semantics(
      button: true,
      image: true,
      label: trArgs('license_proof_semantics_card', {'label': badge.label}),
      child: SizedBox(
        width: width,
        child: Material(
          color: kSurfaceWhite,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: const BorderSide(color: kBorderColor, width: 1),
          ),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            key: ValueKey('license_proof_card_${badge.code}'),
            onTap: onTap,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                AspectRatio(
                  aspectRatio: 3 / 4,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      ExcludeSemantics(
                        child: Hero(
                          tag: heroTag,
                          child: Image.network(
                            proofUrl,
                            fit: BoxFit.cover,
                            alignment: Alignment.topCenter,
                            cacheWidth: cacheW,
                            loadingBuilder: (context, child, progress) {
                              if (progress == null) return child;
                              return Container(
                                color: kSurfaceMuted,
                                alignment: Alignment.center,
                                child: const SizedBox(
                                  width: 20,
                                  height: 20,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: kTextMuted,
                                  ),
                                ),
                              );
                            },
                            errorBuilder: (_, __, ___) => Container(
                              color: kSurfaceMuted,
                              padding: const EdgeInsets.all(10),
                              alignment: Alignment.center,
                              child: FittedBox(
                                fit: BoxFit.scaleDown,
                                child: SizedBox(
                                  width: width - 20,
                                  child: Column(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      const Icon(
                                        Icons.description_outlined,
                                        size: 24,
                                        color: kTextMuted,
                                      ),
                                      const SizedBox(height: 6),
                                      Text(
                                        tr('license_proof_load_failed'),
                                        textAlign: TextAlign.center,
                                        maxLines: 2,
                                        overflow: TextOverflow.ellipsis,
                                        style: appFont(
                                          fontSize: 11,
                                          color: kTextMuted,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                      Positioned(
                        right: 6,
                        bottom: 6,
                        child: IgnorePointer(
                          child: Container(
                            padding: const EdgeInsets.all(4),
                            decoration: BoxDecoration(
                              color: kPrimary.withValues(alpha: 0.72),
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: const Icon(
                              Icons.zoom_in_rounded,
                              size: 14,
                              color: kSurfaceWhite,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(9, 8, 9, 9),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.center,
                    children: [
                      if (badge.imageUrl != null && badge.imageUrl!.isNotEmpty) ...[
                        ClipRRect(
                          borderRadius: BorderRadius.circular(4),
                          child: Image.network(
                            badge.imageUrl!,
                            width: 15,
                            height: 15,
                            fit: BoxFit.cover,
                            errorBuilder: (_, __, ___) => const SizedBox.shrink(),
                          ),
                        ),
                        const SizedBox(width: 5),
                      ],
                      Expanded(
                        child: Text(
                          badge.label,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: kTextDark,
                            height: 1.25,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
