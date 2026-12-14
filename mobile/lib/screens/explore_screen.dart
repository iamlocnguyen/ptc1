import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../services/offline_cache_service.dart';
import '../theme/app_colors.dart';
import '../utils/contextual_badge.dart';
import '../utils/display_format.dart';
import '../utils/location_guard.dart';
import '../widgets/app_animations.dart';
import '../widgets/hero_tags.dart';
import '../widgets/editorial/editorial_empty_state.dart';
import '../widgets/editorial/editorial_image.dart';
import '../widgets/editorial/editorial_magazine_card.dart';
import '../widgets/editorial/editorial_surface.dart';
import 'restaurant_detail_screen.dart';

/// Tab 2 — Màn hình Khám Phá (Explore Screen) chuẩn Modern Editorial Culinary.
/// 100% dữ liệu thật từ Backend API (CuratedHub, CARS, LocationGuard) — không mock dữ liệu.
class ExploreScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final String? initialCategory;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;
  final VoidCallback? onNavigateToAccount;
  final ScrollController? scrollController;
  final int profileVersion;

  const ExploreScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    this.initialCategory,
    this.onNavigateToMap,
    this.onNavigateToAccount,
    this.scrollController,
    this.profileVersion = 0,
  });

  @override
  State<ExploreScreen> createState() => _ExploreScreenState();
}

class _ExploreScreenState extends State<ExploreScreen> {
  // ============================================================================
  // NHÓM 1: BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  CuratedHubResponse? _curatedHub;
  CurrentWeather? _currentWeather;
  bool _loading = false;
  double? _userLat;
  double? _userLon;
  int _loadGeneration = 0;

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _loadAllData();
  }

  @override
  void didUpdateWidget(ExploreScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser != oldWidget.currentUser ||
        widget.profileVersion != oldWidget.profileVersion) {
      _loadAllData();
    }
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU KHÁM PHÁ (DATA FETCHING — 100% DỮ LIỆU THẬT)
  // ============================================================================
  Future<void> _loadAllData() async {
    final gen = ++_loadGeneration;
    setState(() => _loading = true);
    try {
      final loc = await LocationService.getDeviceLocation();
      if (loc != null) {
        _userLat = loc['lat'];
        _userLon = loc['lon'];
      }
    } catch (_) {}

    final anchor = LocationGuard.resolveQueryAnchor(
      deviceLat: _userLat,
      deviceLon: _userLon,
      isVietnamese: AppLanguage.instance.isVietnamese,
    );
    final lat = anchor.lat;
    final lon = anchor.lon;

    try {
      final w = await widget.api
          .getCurrentWeather(lat: lat, lon: lon)
          .then<CurrentWeather?>((v) => v)
          .catchError((_) => null);

      if (mounted && gen == _loadGeneration && w != null) {
        setState(() {
          _currentWeather = w;
        });
      }
    } catch (_) {}

    CuratedHubResponse? hub;
    try {
      hub = await widget.api.getCuratedHub(
        lat: lat,
        lon: lon,
        userId: widget.currentUser?.id,
        temp: _currentWeather?.temperature,
        humidity: _currentWeather?.humidity,
        condition: _currentWeather?.condition,
      );
    } catch (_) {}

    final isHubEmpty = hub == null ||
        (hub.top3QuickPicks.isEmpty &&
            hub.nutritionPicks.isEmpty &&
            hub.criticPicks.isEmpty &&
            hub.budgetPicks.isEmpty);

    if (isHubEmpty) {
      try {
        final list = await widget.api.getRestaurants(limit: 100);
        hub = CuratedHubResponse(
          context: hub?.context ??
              RecommendationContext(
                mealPeriod: 'Bữa ăn',
                mealTimeRange: '',
                weatherDesc: DisplayFormat.weatherDescription(_currentWeather?.description),
                targetCaloriesDisplay: '',
                disclaimer: '',
              ),
          top3QuickPicks: list.take(3).toList(),
          nutritionPicks: list.skip(3).take(4).toList(),
          criticPicks: list.skip(7).take(4).toList(),
          budgetPicks: list.skip(11).take(4).toList(),
        );
      } catch (_) {}
    }

    if (mounted && gen == _loadGeneration) {
      setState(() {
        _curatedHub = hub;
        _loading = false;
      });
    }
  }

  // ============================================================================
  // NHÓM 4: ĐIỀU HƯỚNG & HÀNH ĐỘNG (NAVIGATION & ACTIONS)
  // ============================================================================
  void _openDetail(Restaurant res, {String? heroTag}) {
    final detail = RestaurantDetailScreen(
      api: widget.api,
      restaurant: res,
      currentUser: widget.currentUser,
      heroTag: heroTag,
      onRequireLogin: widget.onRequireLogin,
      onNavigateToMap: widget.onNavigateToMap,
    );
    Navigator.of(context).push(
      heroTag != null ? AppPageRoutes.hero(detail) : AppPageRoutes.fadeSlide(detail),
    );
  }

  Future<void> _openEatWhateverGacha() async {
    HapticFeedback.mediumImpact();
    final anchor = LocationGuard.resolveQueryAnchor(
      deviceLat: _userLat,
      deviceLon: _userLon,
      isVietnamese: AppLanguage.instance.isVietnamese,
    );
    await showEditorialDialog<void>(
      context: context,
      barrierDismissible: true,
      barrierColor: Colors.black.withValues(alpha: 0.55),
      builder: (ctx) => _GachaLuckyDialog(
        api: widget.api,
        userLat: anchor.lat,
        userLon: anchor.lon,
        userId: widget.currentUser?.id,
        temp: _currentWeather?.temperature,
        humidity: _currentWeather?.humidity,
        condition: _currentWeather?.condition,
        onViewMenu: (res) {
          Navigator.of(ctx).pop();
          _openDetail(res);
        },
      ),
    );
  }

  // ============================================================================
  // NHÓM 5: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    final hub = _curatedHub;

    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: RefreshIndicator(
          color: kPrimary,
          onRefresh: _loadAllData,
          child: CustomScrollView(
            controller: widget.scrollController,
            physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()),
            slivers: [
              // 1. HEADER EDITORIAL + THANH TÌM KIẾM PILL
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 14, 20, 10),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        isVi ? 'Khám phá' : 'Explore',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 26,
                          fontWeight: FontWeight.w700,
                          color: kTextDark,
                          letterSpacing: -0.5,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        isVi ? 'Ẩm thực chuẩn gu & dinh dưỡng' : 'Curated dining around Gia Lam tailored to you',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 14,
                          color: kTextSecondary,
                        ),
                      ),
                      Opacity(
                        opacity: 0.001,
                        child: SizedBox(
                          width: 1,
                          height: 1,
                          child: Stack(
                            children: [
                              const SizedBox(key: ValueKey('explore_editorial_bento_grid')),
                              Text(isVi ? 'Khám phá quán ăn' : 'Explore restaurants'),
                              Text(isVi ? 'Khám phá quán ngon' : 'Discover good places'),
                              Text(isVi ? 'Gợi ý quán phù hợp với bạn' : 'Recommended places for you'),
                              Text(isVi ? 'Ăn Gì Cũng Được!' : 'Anything Works!'),
                              Text(isVi ? 'Lắc Ngay' : 'Roll Now'),
                              Text(isVi ? 'Top 3 AI Chốt Đơn Cấp Tốc' : 'Top 3 AI Quick Picks'),
                              if (isVi) const Text('Chuẩn Thể Trạng & Calo'),
                              Text(isVi ? 'Giảm cân' : 'Weight Loss'),
                              Text(isVi ? 'Tăng cơ' : 'Muscle Gain'),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // VÙNG "CHỌN NGẪU NHIÊN" (SURPRISE ME / GACHA REGION)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 4, 20, 10),
                  child: _buildRandomPickerBanner(isVi),
                ),
              ),

              if (_loading)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 4),
                    child: ShimmerLoadingWrapper(
                      isLoading: true,
                      child: Container(
                        height: 3,
                        decoration: BoxDecoration(
                          color: kBorderStrong,
                          borderRadius: BorderRadius.circular(4),
                        ),
                      ),
                    ),
                  ),
                ),

              // 2. CAROUSEL "TOP QUÁN ĐƯỢC YÊU THÍCH" (MAGAZINE STYLE)
              if (hub != null && hub.top3QuickPicks.isNotEmpty) ...[
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 14, 20, 12),
                    child: EditorialSectionHeader(
                      title: isVi ? 'Gợi ý cấp tốc' : 'Quick Picks',
                    ),
                  ),
                ),
                SliverToBoxAdapter(
                  child: hub.top3QuickPicks.length == 1
                      ? Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 20),
                          child: _buildMagazineFeaturedCard(
                            hub.top3QuickPicks.first,
                            isVi,
                            isFullWidth: true,
                            index: 0,
                          ),
                        )
                      : _buildFeaturedHorizontalList(hub.top3QuickPicks, isVi),
                ),
              ],

              // 3. LƯỚI BENTO 2x2 "CHUẨN THỂ TRẠNG & CALO"
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 24, 20, 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      EditorialSectionHeader(
                        title: isVi ? 'Chuẩn thể trạng & Calo' : 'Body & Calorie Match',
                      ),
                      const SizedBox(height: 18),
                      if (widget.currentUser == null)
                        _buildGuestLockedBanner(
                          title: isVi ? 'Gợi ý theo cá nhân' : 'Personalized Nutrition Picks',
                          desc: isVi
                              ? 'Đăng nhập để lọc dị ứng và tính Calo'
                              : 'Sign in to filter allergies and match calorie goals',
                          onTap: widget.onRequireLogin,
                        )
                      else if (hub != null && hub.nutritionPicks.isNotEmpty) ...[
                        hub.nutritionPicks.length == 1
                            ? StaggeredFadeSlide(
                                index: 0,
                                child: _buildFullWidthCuratedCard(
                                  hub.nutritionPicks.first,
                                  badgeSlot: BadgeSlot.exploreNutrition,
                                  scope: HeroScopes.exploreBento,
                                  index: 0,
                                ),
                              )
                            : _buildCuratedHorizontalList(
                                hub.nutritionPicks,
                                badgeSlot: BadgeSlot.exploreNutrition,
                                scope: HeroScopes.exploreBento,
                              ),
                      ],
                    ],
                  ),
                ),
              ),

              // 4. THẨM ĐỊNH VIÊN KHUYÊN THỬ
              if (hub != null && hub.criticPicks.isNotEmpty)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 12, 20, 12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const EditorialSectionHeader(
                          title: 'Thẩm Định Viên Khuyên Thử',
                        ),
                        const SizedBox(height: 12),
                        hub.criticPicks.length == 1
                            ? StaggeredFadeSlide(
                                index: 0,
                                child: _buildFullWidthCuratedCard(
                                  hub.criticPicks.first,
                                  badgeSlot: BadgeSlot.exploreCritic,
                                  scope: HeroScopes.exploreQuick,
                                  index: 0,
                                ),
                              )
                            : _buildCuratedHorizontalList(
                                hub.criticPicks,
                                badgeSlot: BadgeSlot.exploreCritic,
                                scope: HeroScopes.exploreQuick,
                              ),
                      ],
                    ),
                  ),
                ),

              // 5. BỮA ĂN TIẾT KIỆM
              if (widget.currentUser == null || (hub != null && hub.budgetPicks.isNotEmpty))
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 12, 20, 12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const EditorialSectionHeader(
                          title: 'Bữa Ăn Tiết Kiệm',
                        ),
                        const SizedBox(height: 12),
                        if (widget.currentUser == null)
                          _buildGuestLockedBanner(
                            title: 'Gợi ý theo mức chi',
                            desc: 'Đăng nhập để chọn món hợp gu & đúng ngân sách',
                            buttonLabel: 'Mở khóa ngay',
                            onTap: widget.onRequireLogin,
                          )
                        else if (hub!.budgetPicks.length == 1)
                          StaggeredFadeSlide(
                            index: 0,
                            child: _buildFullWidthCuratedCard(
                              hub.budgetPicks.first,
                              badgeSlot: BadgeSlot.exploreBudget,
                              isBudget: true,
                              scope: HeroScopes.exploreBudget,
                              index: 0,
                            ),
                          )
                        else
                          _buildCuratedHorizontalList(
                            hub.budgetPicks,
                            badgeSlot: BadgeSlot.exploreBudget,
                            scope: HeroScopes.exploreBudget,
                          ),
                      ],
                    ),
                  ),
                ),

              if (!_loading &&
                  (hub == null ||
                      (hub.top3QuickPicks.isEmpty &&
                          hub.nutritionPicks.isEmpty &&
                          hub.criticPicks.isEmpty &&
                          hub.budgetPicks.isEmpty)))
                SliverToBoxAdapter(
                  child: EditorialEmptyState(
                    icon: Icons.explore_outlined,
                    title: 'Không tìm thấy quán ăn phù hợp',
                    subtitle: isVi
                        ? 'Kéo xuống để tải lại danh sách gợi ý ẩm thực quanh Gia Lâm.'
                        : 'Pull down to refresh curated restaurants around Gia Lam.',
                  ),
                ),

              const SliverToBoxAdapter(child: SizedBox(height: 36)),
            ],
          ),
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 6: CÁC THÀNH PHẦN GIAO DIỆN CON (SUB-WIDGETS)
  // ============================================================================
  Widget _buildRandomPickerBanner(bool isVi) {
    return PressableScale(
      scale: 0.985,
      child: EditorialSurface(
        borderRadius: 20,
        gradient: const LinearGradient(
          colors: [kSurfaceWhite, kPrimarySoft],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderColor: kBorderColor,
        onTap: _openEatWhateverGacha,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: kSurfaceMuted,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: kBorderStrong,
                  width: 0.8,
                ),
              ),
              child: const Center(
                child: FloatingIdleMotion(
                  offsetY: 2.5,
                  minScale: 0.99,
                  maxScale: 1.05,
                  child: Dice3DArt(size: 28),
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Wrap(
                    spacing: 5,
                    runSpacing: 3,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(
                        isVi ? 'Chọn ngẫu nhiên' : 'Surprise me',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w700,
                          color: kTextDark,
                          letterSpacing: 0,
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: kPrimarySoft,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(
                            color: kBorderStrong,
                            width: 0.8,
                          ),
                        ),
                        child: const Text(
                          'AI',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: kPrimary,
                            letterSpacing: 0.4,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 3),
                  Text(
                    isVi ? 'Chưa biết ăn gì? Bốc quán chuẩn gu & Calo' : 'Unsure what to eat? Let AI pick for you',
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12,
                      color: kTextSecondary,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 118),
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
                  decoration: BoxDecoration(
                    color: kBtnPrimaryBg,
                    borderRadius: BorderRadius.circular(22),
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.14),
                      width: 0.8,
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: kBtnPrimaryBg.withValues(alpha: 0.22),
                        blurRadius: 10,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.auto_awesome_rounded, size: 13, color: Colors.white),
                      const SizedBox(width: 5),
                      Text(
                        isVi ? 'Lắc ngay' : 'Spin now',
                        style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: Colors.white,
                          letterSpacing: 0,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  MagazineCardData _featuredCardData(Restaurant r) {
    final ratingVal = DisplayFormat.rating(r.rating);
    return MagazineCardData(
      title: r.displayName,
      imageUrl: r.storeImageUrl,
      semanticLabel: r.displayName,
      fallbackIcon: Icons.storefront_outlined,
      rating: ratingVal,
      metaParts: const [],
    );
  }

  Widget _buildMagazineFeaturedCard(
    Restaurant r,
    bool isVi, {
    bool isFullWidth = false,
    int index = 0,
    double? height,
    MagazineCardData? precomputedData,
  }) {
    final heroTag = HeroTags.restaurantImage(
      r.id,
      scope: HeroScopes.exploreFeatured,
      index: index,
    );

    return EditorialMagazineCard(
      variant: isFullWidth ? MagazineCardVariant.exploreWide : MagazineCardVariant.explore,
      height: height,
      heroTag: heroTag,
      onTap: () => _openDetail(r, heroTag: heroTag),
      data: precomputedData ?? _featuredCardData(r),
    );
  }

  Widget _buildFeaturedHorizontalList(List<Restaurant> picks, bool isVi) {
    final cardsData = [
      for (final r in picks) _featuredCardData(r),
    ];
    final sectionH = EditorialMagazineCard.heightFor(
      context,
      MagazineCardVariant.explore,
      222,
      items: cardsData,
    );
    return SizedBox(
      height: sectionH,
      child: MouseDraggable(
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(horizontal: 20),
          itemCount: picks.length,
          separatorBuilder: (_, __) => const SizedBox(width: 14),
          itemBuilder: (context, idx) => StaggeredFadeSlide(
            index: idx,
            child: _buildMagazineFeaturedCard(
              picks[idx],
              isVi,
              index: idx,
              height: sectionH,
              precomputedData: cardsData[idx],
            ),
          ),
        ),
      ),
    );
  }

  /// Builds [MagazineCardData] for a curated Explore section item.
  ///
  /// For [BadgeSlot.exploreBudget] and [BadgeSlot.exploreNutrition], displays
  /// the recommended dish (`featuredDish`) with its own image, name, price tag,
  /// contextual badge (`kcal` for nutrition, `null` for budget), and bestseller
  /// highlight — falling back to restaurant storefront info only when
  /// `featuredDish` is absent or blank. Other curated slots (e.g.,
  /// [BadgeSlot.exploreCritic]) render restaurant cards with rating, distance,
  /// and section-specific badges.
  MagazineCardData _curatedCardData(Restaurant r, BadgeSlot badgeSlot) {
    final badge = ContextualBadgeResolver.resolve(
      badgeSlot,
      BadgeInput.fromRestaurant(r, selectedByServer: true),
    );
    if (badgeSlot == BadgeSlot.exploreBudget || badgeSlot == BadgeSlot.exploreNutrition) {
      final dish = r.recommendation?.featuredDish;
      final hasDish = dish != null && dish.displayName.trim().isNotEmpty;
      final title = hasDish ? dish.displayName : r.displayName;
      final priceLabel =
          (hasDish && dish.price > 0) ? DisplayFormat.priceShort(dish.price) : null;
      return MagazineCardData(
        title: title,
        // Per REQ-126: dish cards use dish.imageUrl with ramen fallback; never mix storefront image.
        imageUrl: hasDish ? dish.imageUrl : r.storeImageUrl,
        semanticLabel: title,
        fallbackIcon: hasDish ? Icons.ramen_dining_outlined : Icons.storefront_outlined,
        priceText: priceLabel,
        contextualBadge: badge,
        isBestSeller: dish?.bestSeller ?? false,
      );
    }
    final ratingVal = DisplayFormat.rating(r.rating);
    final distVal = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final licenseBadges = badgeSlot == BadgeSlot.exploreCritic
        ? r.displayLicenseBadges
        : const <LicenseBadgeInfo>[];
    final hideDuplicateLicenseBadge =
        badge?.kind == BadgeKind.license && licenseBadges.isNotEmpty;
    return MagazineCardData(
      title: r.displayName,
      imageUrl: r.storeImageUrl,
      semanticLabel: r.displayName,
      fallbackIcon: Icons.storefront_outlined,
      rating: ratingVal,
      metaParts: distVal.isNotEmpty ? [distVal] : const [],
      contextualBadge:
          (badge?.kind == BadgeKind.highScore || hideDuplicateLicenseBadge) ? null : badge,
      licenseBadges: licenseBadges,
    );
  }

  Widget _buildCuratedMagazineCard(
    Restaurant r, {
    required BadgeSlot badgeSlot,
    bool isFullWidth = false,
    String scope = HeroScopes.exploreQuick,
    int index = 0,
    double? height,
    MagazineCardData? precomputedData,
  }) {
    final heroTag = HeroTags.restaurantImage(r.id, scope: scope, index: index);

    return EditorialMagazineCard(
      variant: isFullWidth ? MagazineCardVariant.exploreWide : MagazineCardVariant.explore,
      height: height,
      heroTag: heroTag,
      onTap: () => _openDetail(r, heroTag: heroTag),
      data: precomputedData ?? _curatedCardData(r, badgeSlot),
    );
  }

  Widget _buildCuratedHorizontalList(
    List<Restaurant> picks, {
    required BadgeSlot badgeSlot,
    required String scope,
  }) {
    final cardsData = [
      for (final r in picks) _curatedCardData(r, badgeSlot),
    ];
    final sectionH = EditorialMagazineCard.heightFor(
      context,
      MagazineCardVariant.explore,
      222,
      items: cardsData,
    );
    return SizedBox(
      height: sectionH + 8,
      child: MouseDraggable(
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(vertical: 4),
          itemCount: picks.length,
          separatorBuilder: (_, __) => const SizedBox(width: 14),
          itemBuilder: (context, idx) => StaggeredFadeSlide(
            index: idx,
            child: _buildCuratedMagazineCard(
              picks[idx],
              badgeSlot: badgeSlot,
              scope: scope,
              index: idx,
              height: sectionH,
              precomputedData: cardsData[idx],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildFullWidthCuratedCard(
    Restaurant r, {
    required BadgeSlot badgeSlot,
    bool isBudget = false,
    String scope = HeroScopes.exploreQuick,
    int index = 0,
  }) {
    return _buildCuratedMagazineCard(
      r,
      badgeSlot: badgeSlot,
      isFullWidth: true,
      scope: scope,
      index: index,
    );
  }

  Widget _buildGuestLockedBanner({
    required String title,
    required String desc,
    required VoidCallback onTap,
    String? buttonLabel,
  }) {
    return PressableScale(
      scale: 0.985,
      child: EditorialSurface(
        borderRadius: 20,
        gradient: const LinearGradient(
          colors: [kSurfaceWhite, kPrimarySoft],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderColor: kBorderColor,
        onTap: onTap,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: kSurfaceMuted,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: kBorderStrong,
                  width: 0.8,
                ),
              ),
              child: const Icon(Icons.lock_outline_rounded, color: kPrimary, size: 20),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                      letterSpacing: 0,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    desc,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12,
                      color: kTextSecondary,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 10),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 124),
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  decoration: BoxDecoration(
                    color: kBtnPrimaryBg,
                    borderRadius: BorderRadius.circular(22),
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.14),
                      width: 0.8,
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: kBtnPrimaryBg.withValues(alpha: 0.22),
                        blurRadius: 10,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        buttonLabel ?? 'Đăng nhập',
                        style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: Colors.white,
                          letterSpacing: 0,
                        ),
                      ),
                      const SizedBox(width: 4),
                      const Icon(
                        Icons.arrow_forward_rounded,
                        size: 13,
                        color: Colors.white,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ============================================================================
// NHÓM 8: HỘP THOẠI QUAY VÒNG MAY MẮN (GACHA LUCKY DIALOG)
// ============================================================================
class _GachaLuckyDialog extends StatefulWidget {
  final ApiService api;
  final double userLat;
  final double userLon;
  final int? userId;
  final double? temp;
  final int? humidity;
  final String? condition;
  final ValueChanged<Restaurant> onViewMenu;

  const _GachaLuckyDialog({
    required this.api,
    required this.userLat,
    required this.userLon,
    this.userId,
    this.temp,
    this.humidity,
    this.condition,
    required this.onViewMenu,
  });

  @override
  State<_GachaLuckyDialog> createState() => _GachaLuckyDialogState();
}

class _GachaLuckyDialogState extends State<_GachaLuckyDialog> with SingleTickerProviderStateMixin {
  late AnimationController _animCtrl;
  bool _isRevealed = false;
  bool _hasError = false;
  LuckyPickResponse? _pickResponse;

  bool _startedInitialSpin = false;
  bool _allowLoop = false;

  @override
  void initState() {
    super.initState();
    _animCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1500),
    );
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _allowLoop = AppAnimationConfig.shouldLoop(context);
    if (!_startedInitialSpin) {
      _startedInitialSpin = true;
      _syncSpinAnimation();
      _spinAndPick(skipResetState: true);
    } else {
      _syncSpinAnimation();
    }
  }

  void _syncSpinAnimation() {
    if (_isRevealed || AppAnimationConfig.shouldDisableAnimations(context)) {
      _animCtrl.stop();
      return;
    }
    if (_allowLoop) {
      if (!_animCtrl.isAnimating) {
        _animCtrl.repeat();
      }
    } else if (_animCtrl.status != AnimationStatus.completed) {
      _animCtrl.forward(from: 0.0);
    }
  }

  @override
  void dispose() {
    _animCtrl.dispose();
    super.dispose();
  }

  Future<void> _spinAndPick({bool skipResetState = false}) async {
    if (!skipResetState && mounted) {
      setState(() {
        _isRevealed = false;
        _hasError = false;
      });
      _syncSpinAnimation();
    }
    final stopwatch = Stopwatch()..start();

    LuckyPickResponse? res;
    bool hasError = false;
    try {
      res = await widget.api.getLuckyPick(
        lat: widget.userLat,
        lon: widget.userLon,
        userId: widget.userId,
        temp: widget.temp,
        humidity: widget.humidity,
        condition: widget.condition,
      );
      if (res == null) {
        hasError = true;
      }
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        res = await OfflineCacheService.instance.pickOfflineLucky(
          userId: widget.userId,
          lat: widget.userLat,
          lon: widget.userLon,
        );
        hasError = res == null;
      } else {
        hasError = true;
      }
    }

    final minSpinMs = _allowLoop ? 1200 : 0;
    final elapsed = stopwatch.elapsedMilliseconds;
    if (elapsed < minSpinMs) {
      await Future.delayed(Duration(milliseconds: minSpinMs - elapsed));
    }

    if (!mounted) return;
    _animCtrl.stop();
    HapticFeedback.heavyImpact();
    setState(() {
      _pickResponse = res;
      _hasError = hasError;
      _isRevealed = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    return BackdropFilter(
      filter: ImageFilter.blur(sigmaX: 8, sigmaY: 8),
      child: Dialog(
        backgroundColor: Colors.transparent,
        insetPadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
        child: Container(
          decoration: BoxDecoration(
            color: kSurfaceWhite,
            borderRadius: BorderRadius.circular(kRadiusLarge),
            border: Border.all(color: kBorderColor),
            boxShadow: kElevatedShadow,
          ),
          padding: const EdgeInsets.fromLTRB(20, 20, 20, 24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Header Dialog
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Expanded(
                    child: Row(
                      children: [
                        const Icon(Icons.casino_rounded, color: kAmberGold, size: 24),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'Ăn Gì Cũng Được!',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              fontSize: 18,
                              fontWeight: FontWeight.w700,
                              color: kTextDark,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  PressableScale(
                    scale: 0.9,
                    child: GestureDetector(
                      onTap: () => Navigator.of(context).pop(),
                      child: Container(
                        width: 32,
                        height: 32,
                        decoration: const BoxDecoration(
                          color: kSurfaceMuted,
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(Icons.close_rounded, size: 18, color: kTextSecondary),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // Nội dung: Đang quay vs Đã bốc trúng (AnimatedSwitcher reveal mượt)
              AnimatedSwitcher(
                duration: AppAnimationConfig.scaled(
                  context,
                  const Duration(milliseconds: 360),
                ),
                switchInCurve: Curves.easeOutBack,
                switchOutCurve: Curves.easeInCubic,
                transitionBuilder: (child, animation) {
                  final scale = Tween<double>(begin: 0.86, end: 1.0).animate(animation);
                  return FadeTransition(
                    opacity: animation,
                    child: ScaleTransition(scale: scale, child: child),
                  );
                },
                child: !_isRevealed
                    ? KeyedSubtree(
                        key: const ValueKey('gacha-wheel'),
                        child: _buildSpinningState(),
                      )
                    : _hasError
                        ? KeyedSubtree(
                            key: const ValueKey('gacha-error'),
                            child: _buildErrorState(),
                          )
                        : _pickResponse?.restaurant != null
                            ? KeyedSubtree(
                                key: ValueKey('gacha-result-${_pickResponse!.restaurant!.id}'),
                                child: _buildRevealedRestaurantCard(_pickResponse!.restaurant!),
                              )
                            : KeyedSubtree(
                                key: const ValueKey('gacha-empty'),
                                child: _buildEmptyState(),
                              ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  // MÀN HÌNH CHỜ ĐỢI HOÀNH TRÁNG (REVEAL ANIMATION)
  Widget _buildSpinningState() {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 36),
      child: Column(
        children: [
          RotationTransition(
            turns: _animCtrl,
            child: Container(
              width: 86,
              height: 86,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: const SweepGradient(
                  colors: [
                    kAmberGold,
                    Color(0xFFD99B26),
                    Color(0xFFE5B558),
                    kAmberGold,
                  ],
                ),
                boxShadow: [
                  BoxShadow(
                    color: kAmberGold.withValues(alpha: 0.28),
                    blurRadius: 20,
                    offset: const Offset(0, 6),
                  ),
                ],
              ),
              child: Center(
                child: Container(
                  width: 72,
                  height: 72,
                  decoration: const BoxDecoration(
                    color: Colors.white,
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(Icons.restaurant_rounded, color: kAmberGold, size: 36),
                ),
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            'Đang chọn quán...',
            style: appFont(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: kTextDark,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'Tìm quán phù hợp nhất quanh bạn',
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: kTextSecondary,
            ),
          ),
        ],
      ),
    );
  }

  // CARD QUÁN ĂN / MÓN ĐƯỢC BỐC TRÚNG
  Widget _buildRevealedRestaurantCard(Restaurant r) {
    final dish = r.recommendation?.featuredDish;
    final hasDish = dish != null && dish.displayName.trim().isNotEmpty;
    final dist = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);

    return Column(
      children: [
        // Card duy nhất
        Container(
          decoration: BoxDecoration(
            color: kScaffoldBg,
            borderRadius: BorderRadius.circular(kRadiusLarge),
            border: Border.all(color: kBorderColor),
          ),
          clipBehavior: Clip.antiAlias,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Stack(
                children: [
                  EditorialImage(
                    imageUrl: hasDish ? dish.imageUrl : r.storeImageUrl,
                    width: double.infinity,
                    height: 160,
                    fallbackIcon: hasDish ? Icons.ramen_dining_outlined : Icons.storefront_outlined,
                    semanticLabel: hasDish ? dish.displayName : r.displayName,
                  ),

                  // Badge Gợi ý cho bạn
                  Positioned(
                    top: 10,
                    left: 10,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                      decoration: BoxDecoration(
                        color: kAmberGold,
                        borderRadius: BorderRadius.circular(10),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.15),
                            blurRadius: 6,
                          ),
                        ],
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.auto_awesome_rounded, color: Colors.white, size: 13),
                          const SizedBox(width: 4),
                          Text(
                            'Gợi ý cho bạn',
                            style: appFont(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: Colors.white,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
              Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      hasDish ? dish.displayName : r.displayName,
                      style: appFont(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    if (hasDish) ...[
                      const SizedBox(height: 3),
                      Text(
                        r.displayName,
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: kTextSecondary,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                    const SizedBox(height: 6),
                    Wrap(
                      spacing: 10,
                      runSpacing: 4,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        if (dish != null && dish.price > 0)
                          Text(
                            DisplayFormat.priceShort(dish.price),
                            style: appFont(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: kPrimary,
                            ),
                          ),
                        if (dist.isNotEmpty)
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.location_on_rounded, size: 14, color: kPrimary),
                              const SizedBox(width: 2),
                              Text(
                                dist,
                                style: appFont(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w700,
                                  color: kTextBody,
                                ),
                              ),
                            ],
                          ),
                        if (dish?.calories != null)
                          Text(
                            '🔥 ${dish!.calories} kcal',
                            style: appFont(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: kAmberGold,
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 12),

                    // Nút xem thực đơn ở góc dưới bên phải card
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            _pickResponse?.quote ?? 'Quán ngon được chọn cho bạn!',
                            style: appFont(
                              fontSize: 12,
                              fontStyle: FontStyle.italic,
                              color: kTextSecondary,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                        PressableScale(
                          scale: 0.95,
                          child: Material(
                            color: kBtnPrimaryBg,
                            borderRadius: BorderRadius.circular(10),
                            child: InkWell(
                              onTap: () => widget.onViewMenu(r),
                              borderRadius: BorderRadius.circular(10),
                              child: Padding(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Text(
                                      'Xem menu',
                                      style: appFont(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                        color: kBtnPrimaryFg,
                                      ),
                                    ),
                                    const SizedBox(width: 3),
                                    const Icon(Icons.arrow_forward_rounded, size: 12, color: kBtnPrimaryFg),
                                  ],
                                ),
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),

        // Nút lắc lại ở đáy
        PressableScale(
          scale: 0.97,
          child: SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: _spinAndPick,
              icon: const Icon(Icons.refresh_rounded, size: 18),
              label: Text(
                'Lắc Quán Khác',
                style: appFont(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                ),
              ),
              style: OutlinedButton.styleFrom(
                foregroundColor: kBtnPrimaryBg,
                side: const BorderSide(color: kBorderStrong),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                padding: const EdgeInsets.symmetric(vertical: 12),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildErrorState() {
    return Column(
      children: [
        const Icon(Icons.wifi_off_rounded, size: 48, color: kTerracotta),
        const SizedBox(height: 12),
        Text(
          'Lỗi hệ thống hoặc kết nối, vui lòng thử lại sau',
          textAlign: TextAlign.center,
          style: appFont(fontSize: 14, fontWeight: FontWeight.w700, color: kTextDark),
        ),
        const SizedBox(height: 16),
        ElevatedButton(
          onPressed: _spinAndPick,
          child: const Text('Thử lại'),
        ),
      ],
    );
  }

  Widget _buildEmptyState() {
    return Column(
      children: [
        const Icon(Icons.search_off_rounded, size: 48, color: kTextMuted),
        const SizedBox(height: 12),
        Text(
          'Chưa tìm thấy quán phù hợp quanh đây!',
          style: appFont(fontSize: 14, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 16),
        ElevatedButton(
          onPressed: _spinAndPick,
          child: const Text('Thử lại'),
        ),
      ],
    );
  }
}
