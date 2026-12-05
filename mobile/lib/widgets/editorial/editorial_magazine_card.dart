import 'package:flutter/material.dart';
import '../../theme/app_colors.dart';
import '../../theme/app_typography.dart';
import '../app_animations.dart';
import 'editorial_image.dart';

/// Biến thể kích thước & mật độ cho thẻ Editorial ảnh sạch trên + chân trắng dưới (`REQ-117`).
enum MagazineCardVariant {
  /// Thẻ ngang 222dp trên ExploreScreen (Top quán & 3 cụm món ăn).
  explore,

  /// Thẻ full-width trên ExploreScreen khi cụm chỉ có 1 item.
  exploreWide,

  /// Thẻ lưới 2 cột trên FavouritesScreen (có nút tim 44×44 góc trên phải ảnh).
  favouriteGrid,

  /// Thẻ món ăn 152dp trong dải cuộn ngang của HomeScreen.
  homeDish,
}

@immutable
class _MagazineFooterSpec {
  final double borderRadius;
  final double titleFontSize;
  final double metaFontSize;
  final double topPad;
  final double gap;
  final double bottomPad;
  final double sidePad;

  const _MagazineFooterSpec({
    required this.borderRadius,
    required this.titleFontSize,
    required this.metaFontSize,
    required this.topPad,
    required this.gap,
    required this.bottomPad,
    required this.sidePad,
  });

  factory _MagazineFooterSpec.of(MagazineCardVariant variant) {
    switch (variant) {
      case MagazineCardVariant.explore:
      case MagazineCardVariant.exploreWide:
        return const _MagazineFooterSpec(
          borderRadius: 16,
          titleFontSize: 15,
          metaFontSize: 13,
          topPad: 9,
          gap: 4,
          bottomPad: 10,
          sidePad: 12,
        );
      case MagazineCardVariant.favouriteGrid:
        return const _MagazineFooterSpec(
          borderRadius: 16,
          titleFontSize: 14,
          metaFontSize: 13,
          topPad: 8,
          gap: 4,
          bottomPad: 10,
          sidePad: 10,
        );
      case MagazineCardVariant.homeDish:
        return const _MagazineFooterSpec(
          borderRadius: 14,
          titleFontSize: 13,
          metaFontSize: 12,
          topPad: 7,
          gap: 3,
          bottomPad: 8,
          sidePad: 9,
        );
    }
  }
}

/// Dữ liệu trình bày thuần cho [EditorialMagazineCard] (không phụ thuộc model/API).
@immutable
class MagazineCardData {
  final String title;
  final String? imageUrl;
  final String? semanticLabel;
  final IconData fallbackIcon;
  final String? rating;
  final String? reviews;
  final String? priceText;
  final Color? priceColor;
  final List<String> metaParts;
  final Widget? badge;

  const MagazineCardData({
    required this.title,
    this.imageUrl,
    this.semanticLabel,
    this.fallbackIcon = Icons.restaurant_outlined,
    this.rating,
    this.reviews,
    this.priceText,
    this.priceColor,
    this.metaParts = const [],
    this.badge,
  });
}

/// Thẻ Editorial ảnh sạch phía trên + chân thẻ trắng phía dưới (`REQ-117`, `DEC-015`, `DEC-037`).
///
/// Ảnh phía trên không chứa gradient scrim hay chữ đè đáy; chỉ giữ nhãn góc trên trái (`badge`)
/// và nút tương tác/biểu tượng góc trên phải (`topRightAction`) nếu có.
class EditorialMagazineCard extends StatelessWidget {
  final MagazineCardVariant variant;
  final MagazineCardData data;
  final double? width;
  final Widget? topRightAction;
  final double topRightReservedWidth;
  final VoidCallback? onTap;
  final String? heroTag;

  const EditorialMagazineCard({
    super.key,
    required this.variant,
    required this.data,
    this.width,
    this.topRightAction,
    this.topRightReservedWidth = 50,
    this.onTap,
    this.heroTag,
  });

  static const double _lineHeight = 1.3;

  static double defaultWidth(MagazineCardVariant variant) {
    switch (variant) {
      case MagazineCardVariant.explore:
        return 222;
      case MagazineCardVariant.homeDish:
        return 152;
      case MagazineCardVariant.exploreWide:
      case MagazineCardVariant.favouriteGrid:
        return 158;
    }
  }

  static double imageHeight(MagazineCardVariant variant, double cardWidth) {
    switch (variant) {
      case MagazineCardVariant.explore:
        return 160;
      case MagazineCardVariant.exploreWide:
        return 192;
      case MagazineCardVariant.favouriteGrid:
        return cardWidth.clamp(140.0, 200.0).toDouble();
      case MagazineCardVariant.homeDish:
        return 120;
    }
  }

  static double _scaledLineHeight(BuildContext context, double fontSize) {
    return (MediaQuery.textScalerOf(context).scale(fontSize) * _lineHeight).ceilToDouble();
  }

  static double footerHeight(BuildContext context, MagazineCardVariant variant) {
    final spec = _MagazineFooterSpec.of(variant);
    return spec.topPad +
        _scaledLineHeight(context, spec.titleFontSize) * 2 +
        spec.gap +
        _scaledLineHeight(context, spec.metaFontSize) +
        spec.bottomPad;
  }

  static double heightFor(
    BuildContext context,
    MagazineCardVariant variant,
    double cardWidth,
  ) {
    return imageHeight(variant, widthOrDefault(variant, cardWidth)) + footerHeight(context, variant);
  }

  static double widthOrDefault(MagazineCardVariant variant, double cardWidth) {
    return cardWidth.isFinite && cardWidth > 0 ? cardWidth : defaultWidth(variant);
  }

  @override
  Widget build(BuildContext context) {
    if (width != null && width!.isFinite && width! > 0) {
      return _buildWithWidth(context, width!);
    }
    if (variant == MagazineCardVariant.explore || variant == MagazineCardVariant.homeDish) {
      return _buildWithWidth(context, defaultWidth(variant));
    }
    return LayoutBuilder(
      builder: (context, constraints) {
        final resolvedWidth = constraints.maxWidth.isFinite && constraints.maxWidth > 0
            ? constraints.maxWidth
            : defaultWidth(variant);
        return _buildWithWidth(context, resolvedWidth);
      },
    );
  }

  Widget _buildWithWidth(BuildContext context, double cardWidth) {
    final spec = _MagazineFooterSpec.of(variant);
    final imgH = imageHeight(variant, cardWidth);
    final footerH = footerHeight(context, variant);
    final totalH = imgH + footerH;
    final radius = BorderRadius.circular(spec.borderRadius);
    final shadow = (variant == MagazineCardVariant.explore || variant == MagazineCardVariant.exploreWide)
        ? kElevatedShadow
        : kCardShadow;

    Widget imageWidget = EditorialImage(
      imageUrl: data.imageUrl,
      width: cardWidth,
      height: imgH,
      fit: BoxFit.cover,
      fallbackIcon: data.fallbackIcon,
      semanticLabel: data.semanticLabel ?? data.title,
    );
    if (heroTag != null && heroTag!.isNotEmpty) {
      imageWidget = Hero(
        tag: heroTag!,
        transitionOnUserGestures: true,
        child: imageWidget,
      );
    }

    final hasRightAction = topRightAction != null;
    final badgeRightPad = 8.0 + (hasRightAction ? topRightReservedWidth : 0.0);

    final secondaryParts = <String>[
      if (data.rating != null && data.rating!.trim().isNotEmpty) data.rating!.trim(),
      if (data.priceText != null && data.priceText!.trim().isNotEmpty) data.priceText!.trim(),
      ...data.metaParts.map((e) => e.trim()).where((e) => e.isNotEmpty),
    ];
    final semanticsText = secondaryParts.isEmpty
        ? data.title
        : '${data.title}, ${secondaryParts.join(', ')}';

    return PressableScale(
      enabled: onTap != null,
      child: Container(
        width: cardWidth,
        height: totalH,
        decoration: BoxDecoration(
          borderRadius: radius,
          boxShadow: shadow,
        ),
        child: Stack(
          fit: StackFit.expand,
          children: [
            Material(
              color: kSurfaceWhite,
              clipBehavior: Clip.antiAlias,
              shape: RoundedRectangleBorder(
                borderRadius: radius,
                side: const BorderSide(color: kBorderColor),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(
                    key: const ValueKey('editorial_magazine_image_area'),
                    child: Stack(
                      fit: StackFit.expand,
                      children: [
                        imageWidget,
                        if (data.badge != null)
                          Positioned(
                            top: 8,
                            left: 8,
                            right: badgeRightPad,
                            child: Align(
                              alignment: Alignment.topLeft,
                              child: data.badge!,
                            ),
                          ),
                      ],
                    ),
                  ),
                  Container(
                    key: const ValueKey('editorial_magazine_footer'),
                    height: footerH,
                    padding: EdgeInsets.fromLTRB(
                      spec.sidePad,
                      spec.topPad,
                      spec.sidePad,
                      spec.bottomPad,
                    ),
                    foregroundDecoration: const BoxDecoration(
                      border: Border(top: BorderSide(color: kBorderSubtle)),
                    ),
                    child: ExcludeSemantics(
                      child: _EditorialCardFooter(
                        spec: spec,
                        lineHeight: _lineHeight,
                        data: data,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            Positioned.fill(
              child: Semantics(
                button: onTap != null,
                label: semanticsText,
                excludeSemantics: true,
                child: Material(
                  type: MaterialType.transparency,
                  child: InkWell(
                    onTap: onTap,
                    borderRadius: radius,
                  ),
                ),
              ),
            ),
            if (topRightAction != null)
              Positioned(
                top: 4,
                right: 4,
                child: topRightAction!,
              ),
          ],
        ),
      ),
    );
  }
}

class _EditorialCardFooter extends StatelessWidget {
  final _MagazineFooterSpec spec;
  final double lineHeight;
  final MagazineCardData data;

  const _EditorialCardFooter({
    required this.spec,
    required this.lineHeight,
    required this.data,
  });

  @override
  Widget build(BuildContext context) {
    final hasRating = data.rating != null && data.rating!.trim().isNotEmpty;
    final hasReviews = data.reviews != null && data.reviews!.trim().isNotEmpty;
    final price = data.priceText?.trim();
    final hasPrice = price != null && price.isNotEmpty;
    final cleanMeta = data.metaParts.map((e) => e.trim()).where((e) => e.isNotEmpty).toList();
    final hasMetaRow = hasRating || hasPrice || cleanMeta.isNotEmpty;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          data.title,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          strutStyle: StrutStyle(
            fontFamily: kAppFontFamily,
            fontSize: spec.titleFontSize,
            height: lineHeight,
            forceStrutHeight: true,
          ),
          style: appFont(
            fontSize: spec.titleFontSize,
            fontWeight: FontWeight.w700,
            color: kTextDark,
            height: lineHeight,
            letterSpacing: 0,
          ),
        ),
        if (hasMetaRow)
          Text.rich(
            TextSpan(
              children: [
                if (hasRating) ...[
                  const WidgetSpan(
                    alignment: PlaceholderAlignment.middle,
                    child: Padding(
                      padding: EdgeInsets.only(right: 3),
                      child: Icon(
                        Icons.star_rounded,
                        size: 14,
                        color: kAmberGold,
                      ),
                    ),
                  ),
                  TextSpan(
                    text: data.rating!.trim(),
                    style: appFont(
                      fontSize: spec.metaFontSize,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                      height: lineHeight,
                    ),
                  ),
                  if (hasReviews)
                    TextSpan(
                      text: ' ${data.reviews!.trim()}',
                      style: appFont(
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                        color: kTextSecondary,
                        height: lineHeight,
                      ),
                    ),
                ],
                if (hasPrice) ...[
                  if (hasRating)
                    TextSpan(
                      text: ' • ',
                      style: appFont(
                        fontSize: spec.metaFontSize,
                        color: kTextSecondary,
                        height: lineHeight,
                      ),
                    ),
                  TextSpan(
                    text: price,
                    style: appFont(
                      fontSize: spec.metaFontSize,
                      fontWeight: FontWeight.w700,
                      color: data.priceColor ?? kPrimary,
                      height: lineHeight,
                    ),
                  ),
                ],
                for (var i = 0; i < cleanMeta.length; i++) ...[
                  if (hasRating || hasPrice || i > 0)
                    TextSpan(
                      text: ' • ',
                      style: appFont(
                        fontSize: spec.metaFontSize,
                        color: kTextSecondary,
                        height: lineHeight,
                      ),
                    ),
                  TextSpan(
                    text: cleanMeta[i],
                    style: appFont(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: kTextSecondary,
                      height: lineHeight,
                    ),
                  ),
                ],
              ],
            ),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            strutStyle: StrutStyle(
              fontFamily: kAppFontFamily,
              fontSize: spec.metaFontSize,
              height: lineHeight,
              forceStrutHeight: true,
            ),
          )
        else
          const SizedBox.shrink(),
      ],
    );
  }
}
