import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../../l10n/app_language.dart';
import '../../models/models.dart';
import '../../theme/app_colors.dart';
import '../../theme/app_typography.dart';
import '../../utils/contextual_badge.dart';
import '../app_animations.dart';
import 'contextual_badge_pill.dart';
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
          metaFontSize: 14,
          topPad: 9,
          gap: 5,
          bottomPad: 10,
          sidePad: 12,
        );
      case MagazineCardVariant.favouriteGrid:
        return const _MagazineFooterSpec(
          borderRadius: 16,
          titleFontSize: 14,
          metaFontSize: 14,
          topPad: 8,
          gap: 5,
          bottomPad: 10,
          sidePad: 10,
        );
      case MagazineCardVariant.homeDish:
        return const _MagazineFooterSpec(
          borderRadius: 14,
          titleFontSize: 13,
          metaFontSize: 13,
          topPad: 7,
          gap: 4,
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
  final ContextualBadge? contextualBadge;
  final List<LicenseBadgeInfo> licenseBadges;
  final bool isBestSeller;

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
    this.contextualBadge,
    this.licenseBadges = const [],
    this.isBestSeller = false,
  });

  bool get hasPrice => priceText != null && priceText!.trim().isNotEmpty;
}

@immutable
class _MagazineFooterLayout {
  final double contentWidth;
  final Size? badgeSize;
  final String? badgeLabel;
  final Size? priceSize;
  final bool hideStarInInfo;
  final double licenseRowHeight;
  final double secondaryHeight;

  const _MagazineFooterLayout({
    required this.contentWidth,
    required this.badgeSize,
    required this.badgeLabel,
    required this.priceSize,
    required this.hideStarInInfo,
    required this.licenseRowHeight,
    required this.secondaryHeight,
  });
}

/// Thẻ Editorial ảnh sạch phía trên + chân thẻ trắng phía dưới (`REQ-117`, `REQ-119`, `REQ-122`, `REQ-123`).
///
/// Ảnh phía trên hoàn toàn sạch, không đặt badge/nhãn chữ đè ảnh (chỉ giữ `topRightAction` cho nút tương tác
/// như tim yêu thích hoặc biểu tượng nhỏ nếu có). Nhãn ngữ cảnh [MagazineCardData.contextualBadge] được
/// hiển thị bên dưới ảnh trong chân thẻ trắng cùng giá/thông tin với [BadgeSurface.inline].
class EditorialMagazineCard extends StatelessWidget {
  final MagazineCardVariant variant;
  final MagazineCardData data;
  final double? width;
  final double? height;
  final Widget? topRightAction;
  final double topRightReservedWidth;
  final VoidCallback? onTap;
  final String? heroTag;

  const EditorialMagazineCard({
    super.key,
    required this.variant,
    required this.data,
    this.width,
    this.height,
    this.topRightAction,
    this.topRightReservedWidth = 50,
    this.onTap,
    this.heroTag,
  });

  static const double _lineHeight = 1.3;
  static const double _cardBorder = 1.0;
  static const double _wrapSpacing = 6.0;
  static const double _wrapRunSpacing = 4.0;
  static const double _priceHPad = 10.0;
  static const double _priceVPad = 4.0;
  static const double _priceBorder = 1.0;
  static const double _licenseRowGap = 5.0;
  static const double _licensePillMinHeight = 24.0;

  /// Chiều cao cố định 1 hàng cho dải nhãn chứng nhận (kẹp textScale tối đa 1.3 để giữ heightFor tất định).
  static double _licenseRowHeight(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(12.0) / 12.0;
    final clamped = scale.clamp(1.0, 1.3);
    return math.max(_licensePillMinHeight, (12.0 * clamped * 1.25).ceilToDouble() + 8.0);
  }

  /// Phần cao thêm của hàng meta để chứa nhãn giá dạng "price tag" (`REQ-122`, `REQ-123`):
  /// padding dọc `4 + 4` + viền `1 + 1`.
  static const double metaRowExtraHeight = 2 * (_priceVPad + _priceBorder);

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

  static TextStyle _priceMeasureStyle(BuildContext context, double fontSize) {
    final boldText = MediaQuery.maybeOf(context)?.boldText ?? false;
    return appFont(
      fontSize: fontSize,
      fontWeight: boldText ? FontWeight.w700 : FontWeight.w700,
      height: _lineHeight,
      letterSpacing: 0,
      fontFeatures: const [FontFeature.tabularFigures()],
    ).copyWith(inherit: false);
  }

  static StrutStyle _metaStrut(double fontSize) {
    return StrutStyle(
      fontFamily: kAppFontFamily,
      fontSize: fontSize,
      height: _lineHeight,
      forceStrutHeight: true,
    );
  }

  static Size _measurePriceTag(
    BuildContext context,
    String price,
    double fontSize,
    double maxWidth, {
    required bool allowWrap,
  }) {
    const dx = 2 * (_priceHPad + _priceBorder);
    const dy = metaRowExtraHeight;
    final room = math.max(0.0, maxWidth - dx - 1.0);
    final painter = TextPainter(
      text: TextSpan(text: price, style: _priceMeasureStyle(context, fontSize)),
      textDirection: Directionality.of(context),
      textScaler: MediaQuery.textScalerOf(context),
      locale: Localizations.maybeLocaleOf(context),
      strutStyle: _metaStrut(fontSize),
      maxLines: allowWrap ? null : 1,
    )..layout(maxWidth: allowWrap ? room : double.infinity);
    final textW = painter.width.ceilToDouble();
    final textH = math.max(painter.height.ceilToDouble(), _scaledLineHeight(context, fontSize));
    painter.dispose();
    return Size(math.min(textW + dx + 1.0, maxWidth), textH + dy);
  }

  static bool _hasInfoData(MagazineCardData d, {required bool hideStarInInfo}) {
    final hasReviews = d.reviews != null && d.reviews!.trim().isNotEmpty;
    final hasRating = d.rating != null && d.rating!.trim().isNotEmpty;
    final hasMeta = d.metaParts.any((e) => e.trim().isNotEmpty);
    return hideStarInInfo ? (hasReviews || hasMeta) : (hasRating || hasMeta);
  }

  static _MagazineFooterLayout _resolveFooter(
    BuildContext context,
    MagazineCardVariant variant,
    double cardWidth,
    MagazineCardData d,
  ) {
    final spec = _MagazineFooterSpec.of(variant);
    final contentW = math.max(0.0, cardWidth - 2 * spec.sidePad - 2 * _cardBorder).floorToDouble();
    final metaLine = _scaledLineHeight(context, spec.metaFontSize);
    final baseRow = metaLine + metaRowExtraHeight;

    final measuredBadge =
        d.contextualBadge == null ? null : ContextualBadgePill.measureInline(context, d.contextualBadge!, contentW);
    final badgeSize = measuredBadge?.size;
    final badgeLabel = measuredBadge?.label;
    final hideStarInInfo = (badgeLabel != null && badgeLabel.contains('★')) ||
        d.contextualBadge?.icon == Icons.star_rounded;

    final priceSize = d.hasPrice
        ? _measurePriceTag(
            context,
            d.priceText!.trim(),
            spec.metaFontSize,
            contentW,
            allowWrap: badgeSize != null,
          )
        : null;

    final hasInfo = _hasInfoData(d, hideStarInInfo: hideStarInInfo);
    final double secondaryH;
    if (badgeSize == null) {
      secondaryH = math.max(baseRow, priceSize?.height ?? 0.0);
    } else {
      final double wrapH;
      if (priceSize == null) {
        wrapH = badgeSize.height;
      } else if (badgeSize.width + _wrapSpacing + priceSize.width > contentW) {
        wrapH = badgeSize.height + _wrapRunSpacing + priceSize.height;
      } else {
        wrapH = math.max(badgeSize.height, priceSize.height);
      }
      secondaryH = wrapH + (hasInfo ? spec.gap + metaLine : 0.0);
    }

    final licRowH = d.licenseBadges.isNotEmpty ? _licenseRowHeight(context) : 0.0;
    final totalSecondaryH = secondaryH + (licRowH > 0 ? _licenseRowGap + licRowH : 0.0);

    return _MagazineFooterLayout(
      contentWidth: contentW,
      badgeSize: badgeSize,
      badgeLabel: badgeLabel,
      priceSize: priceSize,
      hideStarInInfo: hideStarInInfo,
      licenseRowHeight: licRowH,
      secondaryHeight: totalSecondaryH,
    );
  }

  static double footerHeight(
    BuildContext context,
    MagazineCardVariant variant, {
    double? cardWidth,
    Iterable<MagazineCardData> items = const [],
  }) {
    final spec = _MagazineFooterSpec.of(variant);
    final resolvedWidth = widthOrDefault(variant, cardWidth ?? defaultWidth(variant));
    final baseRow = _scaledLineHeight(context, spec.metaFontSize) + metaRowExtraHeight;
    var secondary = items.isEmpty ? baseRow : 0.0;
    for (final d in items) {
      secondary = math.max(
        secondary,
        _resolveFooter(context, variant, resolvedWidth, d).secondaryHeight,
      );
    }
    return spec.topPad + _scaledLineHeight(context, spec.titleFontSize) * 2 + spec.gap + secondary + spec.bottomPad;
  }

  static double heightFor(
    BuildContext context,
    MagazineCardVariant variant,
    double cardWidth, {
    Iterable<MagazineCardData> items = const [],
  }) {
    final resolvedWidth = widthOrDefault(variant, cardWidth);
    return imageHeight(variant, resolvedWidth) +
        footerHeight(
          context,
          variant,
          cardWidth: resolvedWidth,
          items: items,
        );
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
        final resolvedWidth =
            constraints.maxWidth.isFinite && constraints.maxWidth > 0 ? constraints.maxWidth : defaultWidth(variant);
        return _buildWithWidth(context, resolvedWidth);
      },
    );
  }

  Widget _buildWithWidth(BuildContext context, double cardWidth) {
    final spec = _MagazineFooterSpec.of(variant);
    final imgH = imageHeight(variant, cardWidth);
    final layout = _resolveFooter(context, variant, cardWidth, data);
    final ownFooterH = footerHeight(
      context,
      variant,
      cardWidth: cardWidth,
      items: [data],
    );
    final totalH = height ?? (imgH + ownFooterH);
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

    final badgeSemantics = data.contextualBadge == null
        ? null
        : (data.contextualBadge!.semanticsLabel.isNotEmpty
            ? data.contextualBadge!.semanticsLabel
            : data.contextualBadge!.label);
    final secondaryParts = <String>[
      if (data.isBestSeller) tr('badge_bestseller'),
      if (badgeSemantics != null && badgeSemantics.trim().isNotEmpty) badgeSemantics.trim(),
      if (data.rating != null && data.rating!.trim().isNotEmpty) data.rating!.trim(),
      if (data.priceText != null && data.priceText!.trim().isNotEmpty) data.priceText!.trim(),
      ...data.metaParts.map((e) => e.trim()).where((e) => e.isNotEmpty),
    ];
    final semanticsText = secondaryParts.isEmpty ? data.title : '${data.title}, ${secondaryParts.join(', ')}';
    final isBestSeller = data.isBestSeller;
    final highContrast = MediaQuery.maybeOf(context)?.highContrast ?? false;
    final borderWidth = isBestSeller ? (highContrast ? 2.0 : 1.5) : 1.0;
    final borderColor = isBestSeller ? kBestSellerBorder : kBorderColor;
    final List<BoxShadow> cardShadow = isBestSeller
        ? <BoxShadow>[
            ...shadow,
            const BoxShadow(
              color: kBestSellerGlow,
              blurRadius: 8,
              spreadRadius: 0,
              offset: Offset(0, 2),
            ),
          ]
        : shadow;

    return PressableScale(
      enabled: onTap != null,
      child: Container(
        key: isBestSeller ? const ValueKey('editorial_magazine_bestseller_highlight') : null,
        width: cardWidth,
        height: totalH,
        decoration: BoxDecoration(
          borderRadius: radius,
          boxShadow: cardShadow,
        ),
        child: Stack(
          fit: StackFit.expand,
          children: [
            Material(
              color: kSurfaceWhite,
              clipBehavior: Clip.antiAlias,
              shape: RoundedRectangleBorder(
                borderRadius: radius,
                side: BorderSide(color: borderColor, width: borderWidth),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SizedBox(
                    key: const ValueKey('editorial_magazine_image_area'),
                    height: imgH,
                    child: imageWidget,
                  ),
                  Expanded(
                    child: Container(
                      key: const ValueKey('editorial_magazine_footer'),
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
                          layout: layout,
                        ),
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
  final _MagazineFooterLayout layout;

  const _EditorialCardFooter({
    required this.spec,
    required this.lineHeight,
    required this.data,
    required this.layout,
  });

  @override
  Widget build(BuildContext context) {
    final hasRating = data.rating != null && data.rating!.trim().isNotEmpty;
    final hasReviews = data.reviews != null && data.reviews!.trim().isNotEmpty;
    final price = data.priceText?.trim();
    final hasPrice = price != null && price.isNotEmpty;
    final cleanMeta = data.metaParts.map((e) => e.trim()).where((e) => e.isNotEmpty).toList();
    final hasInfoText = EditorialMagazineCard._hasInfoData(
      data,
      hideStarInInfo: layout.hideStarInInfo,
    );
    final hasMetaRow = hasPrice || hasInfoText;
    final metaStrut = EditorialMagazineCard._metaStrut(spec.metaFontSize);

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
            fontWeight: FontWeight.w600,
            color: kTextDark,
            height: lineHeight,
            letterSpacing: 0,
          ),
        ),
        if (layout.badgeSize != null)
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              SizedBox(
                width: layout.contentWidth,
                child: Wrap(
                  key: const ValueKey('editorial_magazine_badge_price_wrap'),
                  spacing: EditorialMagazineCard._wrapSpacing,
                  runSpacing: EditorialMagazineCard._wrapRunSpacing,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    ConstrainedBox(
                      constraints: BoxConstraints(maxWidth: layout.contentWidth),
                      child: ContextualBadgePill(
                        badge: data.contextualBadge!,
                        surface: BadgeSurface.inline,
                        maxWidth: layout.contentWidth,
                      ),
                    ),
                    if (hasPrice)
                      ConstrainedBox(
                        constraints: BoxConstraints(maxWidth: layout.contentWidth),
                        child: _PriceTag(
                          price: price,
                          fontSize: spec.metaFontSize,
                          lineHeight: lineHeight,
                          strut: metaStrut,
                          color: data.priceColor ?? kPriceTagText,
                          allowWrap: true,
                        ),
                      ),
                  ],
                ),
              ),
              if (hasInfoText) ...[
                SizedBox(height: spec.gap),
                _buildInfoText(
                  hasRating && !layout.hideStarInInfo,
                  hasReviews,
                  cleanMeta,
                  metaStrut,
                  stripReviewParens: layout.hideStarInInfo,
                ),
              ],
            ],
          )
        else if (hasMetaRow)
          Row(
            key: const ValueKey('editorial_magazine_meta_row'),
            children: [
              if (hasPrice)
                Flexible(
                  flex: hasInfoText ? 2 : 1,
                  fit: FlexFit.loose,
                  child: _PriceTag(
                    price: price,
                    fontSize: spec.metaFontSize,
                    lineHeight: lineHeight,
                    strut: metaStrut,
                    color: data.priceColor ?? kPriceTagText,
                    allowWrap: false,
                  ),
                ),
              if (hasPrice && hasInfoText) const SizedBox(width: 6),
              if (hasInfoText)
                Expanded(
                  flex: 3,
                  child: _buildInfoText(
                    hasRating,
                    hasReviews,
                    cleanMeta,
                    metaStrut,
                    stripReviewParens: false,
                  ),
                ),
            ],
          )
        else
          const SizedBox.shrink(),
        if (data.licenseBadges.isNotEmpty) ...[
          const SizedBox(height: EditorialMagazineCard._licenseRowGap),
          _LicensePillRow(
            badges: data.licenseBadges,
            rowHeight: layout.licenseRowHeight,
          ),
        ],
      ],
    );
  }

  Widget _buildInfoText(
    bool showRating,
    bool hasReviews,
    List<String> cleanMeta,
    StrutStyle metaStrut, {
    required bool stripReviewParens,
  }) {
    final rawReviews = hasReviews ? data.reviews!.trim() : null;
    final displayReviews =
        rawReviews == null ? null : (stripReviewParens ? rawReviews.replaceAll(RegExp(r'^\(|\)$'), '') : rawReviews);
    final hasAnyBeforeMeta = showRating || (displayReviews != null && displayReviews.isNotEmpty);

    return Text.rich(
      TextSpan(
        children: [
          if (showRating) ...[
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
          ],
          if (displayReviews != null && displayReviews.isNotEmpty)
            TextSpan(
              text: showRating ? ' $displayReviews' : displayReviews,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
                height: lineHeight,
              ),
            ),
          for (var i = 0; i < cleanMeta.length; i++) ...[
            if (hasAnyBeforeMeta || i > 0)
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
      strutStyle: metaStrut,
    );
  }
}

/// Nhãn giá dạng "price tag" tách biệt khỏi tên món (`REQ-122`, `DEC-015`).
class _PriceTag extends StatelessWidget {
  final String price;
  final double fontSize;
  final double lineHeight;
  final StrutStyle strut;
  final Color color;
  final bool allowWrap;

  const _PriceTag({
    required this.price,
    required this.fontSize,
    required this.lineHeight,
    required this.strut,
    required this.color,
    required this.allowWrap,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      key: const ValueKey('editorial_magazine_price_tag'),
      padding: const EdgeInsets.symmetric(
        horizontal: EditorialMagazineCard._priceHPad,
        vertical: EditorialMagazineCard._priceVPad,
      ),
      decoration: BoxDecoration(
        color: kAmberSoftBg,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: kPriceTagBorder),
      ),
      child: Text(
        price,
        maxLines: allowWrap ? null : 1,
        overflow: allowWrap ? TextOverflow.visible : TextOverflow.ellipsis,
        softWrap: allowWrap,
        strutStyle: strut,
        style: appFont(
          fontSize: fontSize,
          fontWeight: FontWeight.w700,
          color: color,
          height: lineHeight,
          letterSpacing: 0,
          fontFeatures: const [FontFeature.tabularFigures()],
        ),
      ),
    );
  }
}

/// Dải 1 hàng cố định hiển thị các nhãn chứng nhận quán ăn (ATTP, PCCC, nhãn Admin tạo) kèm ảnh biểu tượng & `+N`.
class _LicensePillRow extends StatelessWidget {
  final List<LicenseBadgeInfo> badges;
  final double rowHeight;

  const _LicensePillRow({
    required this.badges,
    required this.rowHeight,
  });

  static const double _gap = 5.0;
  static const double _hPad = 7.0;
  static const double _iconSize = 14.0;
  static const double _iconGap = 4.0;
  static const double _fontSize = 12.0;

  @override
  Widget build(BuildContext context) {
    final labelsSummary = badges.map((b) => b.label).join(', ');
    return Semantics(
      label: labelsSummary,
      child: ExcludeSemantics(
        child: MediaQuery.withClampedTextScaling(
          maxScaleFactor: 1.3,
          child: SizedBox(
            key: const ValueKey('editorial_magazine_license_row'),
            height: rowHeight,
            child: LayoutBuilder(
              builder: (ctx, constraints) {
                final maxW = constraints.maxWidth.isFinite ? constraints.maxWidth : 200.0;
                final textStyle = appFont(
                  fontSize: _fontSize,
                  fontWeight: FontWeight.w600,
                  color: kPriceTagText,
                  height: 1.2,
                  letterSpacing: 0,
                );
                final scaler = MediaQuery.textScalerOf(ctx);
                final direction = Directionality.of(ctx);

                double measureTextW(String text) {
                  final tp = TextPainter(
                    text: TextSpan(text: text, style: textStyle),
                    maxLines: 1,
                    textDirection: direction,
                    textScaler: scaler,
                  )..layout();
                  final w = tp.width.ceilToDouble();
                  tp.dispose();
                  return w;
                }

                double measurePillW(LicenseBadgeInfo b) {
                  return measureTextW(b.label) + (_hPad * 2) + _iconSize + _iconGap + 4.0;
                }

                double measureMoreW(int count) {
                  return measureTextW('+$count') + (_hPad * 2) + 4.0;
                }

                final shown = <LicenseBadgeInfo>[];
                var used = 0.0;
                for (var i = 0; i < badges.length; i++) {
                  final remaining = badges.length - i - 1;
                  final reserveMore = remaining > 0 ? (_gap + measureMoreW(remaining)) : 0.0;
                  final need = (shown.isEmpty ? 0.0 : _gap) + measurePillW(badges[i]);
                  if (shown.isNotEmpty && used + need + reserveMore > maxW) {
                    break;
                  }
                  shown.add(badges[i]);
                  used += need;
                }

                final hiddenCount = badges.length - shown.length;
                final moreW = hiddenCount > 0 ? (_gap + measureMoreW(hiddenCount)) : 0.0;
                final firstMaxW = shown.length == 1
                    ? math.max(36.0, maxW - moreW)
                    : maxW;

                return ClipRect(
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      for (var i = 0; i < shown.length; i++) ...[
                        if (i > 0) const SizedBox(width: _gap),
                        ConstrainedBox(
                          constraints: BoxConstraints(
                            maxWidth: i == 0 ? firstMaxW : math.max(36.0, maxW),
                          ),
                          child: _LicensePillChip(
                            badge: shown[i],
                            textStyle: textStyle,
                          ),
                        ),
                      ],
                      if (hiddenCount > 0) ...[
                        const SizedBox(width: _gap),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: _hPad, vertical: 2),
                          decoration: BoxDecoration(
                            color: kSurfaceMuted,
                            borderRadius: BorderRadius.circular(999),
                            border: Border.all(color: kBorderColor),
                          ),
                          child: Text(
                            '+$hiddenCount',
                            maxLines: 1,
                            style: textStyle.copyWith(color: kTextSecondary),
                          ),
                        ),
                      ],
                    ],
                  ),
                );
              },
            ),
          ),
        ),
      ),
    );
  }
}

class _LicensePillChip extends StatelessWidget {
  final LicenseBadgeInfo badge;
  final TextStyle textStyle;

  const _LicensePillChip({
    required this.badge,
    required this.textStyle,
  });

  static bool _isAttp(LicenseBadgeInfo badge) {
    return badge.code.trim().toUpperCase() == 'ATTP' ||
        badge.label.trim().toUpperCase() == 'ATTP';
  }

  @override
  Widget build(BuildContext context) {
    final isAttp = _isAttp(badge);
    final bgColor = isAttp ? kBadgeGreenSoftBg : kAmberSoftBg;
    final borderColor = isAttp ? kBadgeGreenBorder : kPriceTagBorder;
    final fgColor = isAttp ? kBadgeGreen : kPriceTagText;
    final imgUrl = badge.imageUrl;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: borderColor),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (imgUrl != null && imgUrl.isNotEmpty)
            ClipOval(
              child: Image.network(
                imgUrl,
                width: 14,
                height: 14,
                fit: BoxFit.cover,
                errorBuilder: (_, __, ___) => Icon(
                  Icons.verified_outlined,
                  size: 13,
                  color: fgColor,
                ),
              ),
            )
          else
            Icon(
              Icons.verified_outlined,
              size: 13,
              color: fgColor,
            ),
          const SizedBox(width: 4),
          Flexible(
            child: Text(
              badge.label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: isAttp ? textStyle.copyWith(color: fgColor) : textStyle,
            ),
          ),
        ],
      ),
    );
  }
}
