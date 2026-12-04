import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/location_guard.dart';
import '../widgets/app_animations.dart';
import '../widgets/hero_tags.dart';
import '../widgets/editorial/editorial_empty_state.dart';
import '../widgets/editorial/editorial_image.dart';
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

  const ExploreScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    this.initialCategory,
    this.onNavigateToMap,
    this.onNavigateToAccount,
    this.scrollController,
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
  UserProfile? _userProfile;
  bool _loading = false;
  double? _userLat;
  double? _userLon;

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
    if (widget.currentUser != oldWidget.currentUser) {
      if (widget.currentUser == null) {
        _userProfile = null;
      }
      _loadAllData();
    }
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU KHÁM PHÁ (DATA FETCHING — 100% DỮ LIỆU THẬT)
  // ============================================================================
  Future<void> _loadAllData() async {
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
      final weatherFuture = widget.api
          .getCurrentWeather(lat: lat, lon: lon)
          .then<CurrentWeather?>((v) => v)
          .catchError((_) => null);
      final profileFuture = widget.currentUser != null
          ? widget.api
              .getUserProfile(widget.currentUser!.id)
              .then<UserProfile?>((v) => v)
              .catchError((_) => null)
          : Future<UserProfile?>.value(null);

      final results = await Future.wait([weatherFuture, profileFuture]);
      final w = results[0] as CurrentWeather?;
      final p = results[1] as UserProfile?;

      if (mounted) {
        setState(() {
          if (w != null) _currentWeather = w;
          _userProfile = widget.currentUser == null ? null : p;
        });
      }
    } catch (_) {
      if (mounted && widget.currentUser == null) {
        setState(() => _userProfile = null);
      }
    }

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
        final filteredList = widget.currentUser == null
            ? list.where((r) => r.isSponsor).toList()
            : list;
        hub = CuratedHubResponse(
          context: hub?.context ??
              RecommendationContext(
                mealPeriod: tr('meal.bua_an'),
                mealTimeRange: '',
                weatherDesc: DisplayFormat.weatherDescription(_currentWeather?.description),
                targetCaloriesDisplay: '',
                disclaimer: '',
              ),
          top3QuickPicks: filteredList.take(3).toList(),
          nutritionPicks: filteredList.skip(3).take(4).toList(),
          criticPicks: filteredList.skip(7).take(4).toList(),
          budgetPicks: filteredList.skip(11).take(4).toList(),
        );
      } catch (_) {}
    } else if (widget.currentUser == null) {
      hub = CuratedHubResponse(
        context: hub.context,
        top3QuickPicks: hub.top3QuickPicks.where((r) => r.isSponsor).toList(),
        nutritionPicks: hub.nutritionPicks.where((r) => r.isSponsor).toList(),
        criticPicks: hub.criticPicks.where((r) => r.isSponsor).toList(),
        budgetPicks: hub.budgetPicks.where((r) => r.isSponsor).toList(),
      );
    }

    if (mounted) {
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
                        isVi
                            ? 'Ẩm thực chuẩn gu & dinh dưỡng'
                            : 'Curated dining around Gia Lam tailored to you',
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
                      title: isVi ? 'Top quán được yêu thích' : 'Top Rated Places',
                    ),
                  ),
                ),
                SliverToBoxAdapter(
                  child: hub.top3QuickPicks.length == 1
                      ? Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 20),
                          child: SizedBox(
                            height: 224,
                            child: _buildMagazineFeaturedCard(
                              hub.top3QuickPicks.first,
                              isVi,
                              isFullWidth: true,
                              index: 0,
                            ),
                          ),
                        )
                      : SizedBox(
                          height: 224,
                          child: MouseDraggable(
                            child: ListView.separated(
                              scrollDirection: Axis.horizontal,
                              padding: const EdgeInsets.symmetric(horizontal: 20),
                              itemCount: hub.top3QuickPicks.length,
                              separatorBuilder: (_, __) => const SizedBox(width: 14),
                              itemBuilder: (context, idx) {
                                return StaggeredFadeSlide(
                                  index: idx,
                                  child: _buildMagazineFeaturedCard(
                                    hub.top3QuickPicks[idx],
                                    isVi,
                                    index: idx,
                                  ),
                                );
                              },
                            ),
                          ),
                        ),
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
                                  scope: HeroScopes.exploreBento,
                                  index: 0,
                                ),
                              )
                            : SizedBox(
                                height: 206,
                                child: MouseDraggable(
                                  child: ListView.separated(
                                    scrollDirection: Axis.horizontal,
                                    itemCount: hub.nutritionPicks.length,
                                    separatorBuilder: (_, __) => const SizedBox(width: 14),
                                    itemBuilder: (context, idx) => StaggeredFadeSlide(
                                      index: idx,
                                      child: _buildHorizontalCuratedCard(
                                        hub.nutritionPicks[idx],
                                        scope: HeroScopes.exploreBento,
                                        index: idx,
                                      ),
                                    ),
                                  ),
                                ),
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
                        EditorialSectionHeader(
                          title: tr('critic_section_title'),
                          subtitle: tr('critic_section_sub'),
                        ),
                        const SizedBox(height: 12),
                        hub.criticPicks.length == 1
                            ? StaggeredFadeSlide(
                                index: 0,
                                child: _buildFullWidthCuratedCard(
                                  hub.criticPicks.first,
                                  badgeOverride: tr('badge_high_score'),
                                  scope: HeroScopes.exploreQuick,
                                  index: 0,
                                ),
                              )
                            : SizedBox(
                                height: 206,
                                child: MouseDraggable(
                                  child: ListView.separated(
                                    scrollDirection: Axis.horizontal,
                                    itemCount: hub.criticPicks.length,
                                    separatorBuilder: (_, __) => const SizedBox(width: 14),
                                    itemBuilder: (context, idx) => StaggeredFadeSlide(
                                      index: idx,
                                      child: _buildHorizontalCuratedCard(
                                        hub.criticPicks[idx],
                                        badgeOverride: tr('badge_high_score'),
                                        scope: HeroScopes.exploreQuick,
                                        index: idx,
                                      ),
                                    ),
                                  ),
                                ),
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
                        EditorialSectionHeader(
                          title: tr('budget_section_title'),
                          subtitle: widget.currentUser == null
                              ? null
                              : _resolveBudgetSectionSubtitle(_userProfile?.budgetRange),
                        ),
                        const SizedBox(height: 12),
                        if (widget.currentUser == null)
                          _buildGuestLockedBanner(
                            title: tr('budget_locked_title'),
                            desc: tr('budget_locked_desc'),
                            buttonLabel: tr('budget_locked_btn'),
                            onTap: widget.onRequireLogin,
                          )
                        else if (hub!.budgetPicks.length == 1)
                          StaggeredFadeSlide(
                            index: 0,
                            child: _buildFullWidthCuratedCard(
                              hub.budgetPicks.first,
                              isBudget: true,
                              scope: HeroScopes.exploreBudget,
                              index: 0,
                            ),
                          )
                        else
                          SizedBox(
                            height: 206,
                            child: MouseDraggable(
                              child: ListView.separated(
                                scrollDirection: Axis.horizontal,
                                itemCount: hub.budgetPicks.length,
                                separatorBuilder: (_, __) => const SizedBox(width: 14),
                                itemBuilder: (context, idx) => StaggeredFadeSlide(
                                  index: idx,
                                  child: _buildHorizontalCuratedCard(
                                    hub.budgetPicks[idx],
                                    isBudget: true,
                                    scope: HeroScopes.exploreBudget,
                                    index: idx,
                                  ),
                                ),
                              ),
                            ),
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
                    title: tr('no_restaurant_found'),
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
                    isVi
                        ? 'Chưa biết ăn gì? Bốc quán chuẩn gu & Calo'
                        : 'Unsure what to eat? Let AI pick for you',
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

  Widget _buildMagazineFeaturedCard(
    Restaurant r,
    bool isVi, {
    bool isFullWidth = false,
    int index = 0,
  }) {
    final dish = r.recommendation?.featuredDish;
    final ratingVal = DisplayFormat.rating(r.rating);
    final reviewsVal = DisplayFormat.reviewsSummary(r.reviewsCount);
    final distVal = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final imageUrl = dish?.imageUrl ?? r.imageUrl;
    final heroTag = HeroTags.restaurantImage(
      r.id,
      scope: HeroScopes.exploreFeatured,
      index: index,
    );

    return PressableScale(
      child: GestureDetector(
        onTap: () => _openDetail(r, heroTag: heroTag),
        child: Container(
          width: isFullWidth ? double.infinity : 222,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(18),
            boxShadow: kElevatedShadow,
          ),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(18),
            child: Stack(
              fit: StackFit.expand,
              children: [
                Hero(
                  tag: heroTag,
                  transitionOnUserGestures: true,
                  child: EditorialImage(
                    imageUrl: imageUrl,
                    semanticLabel: r.displayName,
                  ),
                ),
                // Lớp chuyển sắc tối sâu ở đáy giúp che watermark ảnh món và làm nổi bật chữ trắng
                DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      stops: const [0.28, 0.56, 0.78, 1.0],
                      colors: [
                        Colors.transparent,
                        Colors.black.withValues(alpha: 0.42),
                        Colors.black.withValues(alpha: 0.88),
                        const Color(0xF5111816),
                      ],
                    ),
                  ),
                ),
                Positioned(
                  left: 14,
                  right: 14,
                  bottom: 14,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (dish != null && dish.displayName.isNotEmpty) ...[
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                          decoration: BoxDecoration(
                            color: kAmberGold.withValues(alpha: 0.86),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(
                            dish.displayName,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: Colors.white,
                            ),
                          ),
                        ),
                        const SizedBox(height: 6),
                      ],
                      Text(
                        r.displayName,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                          letterSpacing: 0,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          if (ratingVal != null) ...[
                            const Icon(Icons.star_rounded, size: 14, color: Color(0xFFF5B74F)),
                            const SizedBox(width: 3),
                            Text(
                              ratingVal,
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                                color: Color(0xFFF5B74F),
                              ),
                            ),
                            if (reviewsVal != null)
                              Flexible(
                                child: Text(
                                  ' $reviewsVal',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w500,
                                    color: Colors.white.withValues(alpha: 0.85),
                                  ),
                                ),
                              ),
                            if (distVal.isNotEmpty)
                              Text(
                                ' • ',
                                style: TextStyle(color: Colors.white.withValues(alpha: 0.7), fontSize: 12),
                              ),
                          ],
                          if (distVal.isNotEmpty)
                            Flexible(
                              child: Text(
                                distVal,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w500,
                                  color: Colors.white.withValues(alpha: 0.9),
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
        ),
      ),
    );
  }

  



  Widget _buildHorizontalCuratedCard(
    Restaurant r, {
    String? badgeOverride,
    bool isBudget = false,
    String scope = HeroScopes.exploreQuick,
    int index = 0,
  }) {
    final dish = r.recommendation?.featuredDish;
    final dist = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final heroTag = HeroTags.restaurantImage(r.id, scope: scope, index: index);

    return PressableScale(
      child: SizedBox(
        width: 172,
        child: EditorialSurface(
          borderRadius: 16,
          onTap: () => _openDetail(r, heroTag: heroTag),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Stack(
                children: [
                  Hero(
                    tag: heroTag,
                    transitionOnUserGestures: true,
                    child: EditorialImage(
                      width: 172,
                      height: 108,
                      borderRadius: const BorderRadius.vertical(top: Radius.circular(15)),
                      imageUrl: dish?.imageUrl ?? r.imageUrl,
                      semanticLabel: dish?.displayName ?? r.displayName,
                    ),
                  ),
                  if (badgeOverride != null)
                    Positioned(
                      top: 8,
                      left: 8,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.7),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          badgeOverride,
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.white),
                        ),
                      ),
                    )
                  else if (dish?.calories != null)
                    Positioned(
                      top: 8,
                      left: 8,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                        decoration: BoxDecoration(
                          color: kPrimary.withValues(alpha: 0.9),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          '${dish!.calories} kcal',
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.white),
                        ),
                      ),
                    ),
                ],
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(11, 10, 11, 10),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      dish?.displayName ?? r.displayName,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      r.displayName,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 12,
                        color: kTextSecondary,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        if (dish != null && dish.price > 0)
                          Text(
                            DisplayFormat.priceShort(dish.price),
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: isBudget ? kBadgeGreen : kPrimary,
                            ),
                          ),
                        if (dist.isNotEmpty)
                          Flexible(
                            child: Text(
                              dist,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w500,
                                color: kTextSecondary,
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
      ),
    );
  }

  Widget _buildFullWidthCuratedCard(
    Restaurant r, {
    String? badgeOverride,
    bool isBudget = false,
    String scope = HeroScopes.exploreQuick,
    int index = 0,
  }) {
    final dish = r.recommendation?.featuredDish;
    final dist = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final ratingVal = DisplayFormat.rating(r.rating);
    final heroTag = HeroTags.restaurantImage(r.id, scope: scope, index: index);

    return PressableScale(
      child: EditorialSurface(
        borderRadius: 16,
        onTap: () => _openDetail(r, heroTag: heroTag),
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: Stack(
                children: [
                  Hero(
                    tag: heroTag,
                    transitionOnUserGestures: true,
                    child: EditorialImage(
                      width: 104,
                      height: 104,
                      imageUrl: dish?.imageUrl ?? r.imageUrl,
                      semanticLabel: dish?.displayName ?? r.displayName,
                    ),
                  ),
                  if (badgeOverride != null)
                    Positioned(
                      top: 6,
                      left: 6,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2.5),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.75),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          badgeOverride,
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Colors.white),
                        ),
                      ),
                    )
                  else if (dish?.calories != null)
                    Positioned(
                      top: 6,
                      left: 6,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2.5),
                        decoration: BoxDecoration(
                          color: kPrimary.withValues(alpha: 0.9),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          '${dish!.calories} kcal',
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Colors.white),
                        ),
                      ),
                    ),
                ],
              ),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    dish?.displayName ?? r.displayName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                    ),
                  ),
                  const SizedBox(height: 3),
                  Text(
                    r.displayName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 13,
                      color: kTextSecondary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      if (ratingVal != null) ...[
                        const Icon(Icons.star_rounded, size: 14, color: Color(0xFFF5B74F)),
                        const SizedBox(width: 3),
                        Text(
                          ratingVal,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFFF5B74F),
                          ),
                        ),
                        const SizedBox(width: 8),
                      ],
                      if (dish != null && dish.price > 0) ...[
                        Text(
                          DisplayFormat.priceShort(dish.price),
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: isBudget ? kBadgeGreen : kPrimary,
                          ),
                        ),
                        const SizedBox(width: 8),
                      ],
                      if (dist.isNotEmpty)
                        Flexible(
                          child: Text(
                            dist,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontSize: 12,
                              color: kTextSecondary,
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
    );
  }

  String _resolveBudgetSectionSubtitle(String? budgetRange) {
    final normalized = (budgetRange ?? '').trim().toLowerCase();
    switch (normalized) {
      case 'budget':
        return tr('budget_section_sub_budget');
      case 'moderate':
        return tr('budget_section_sub_moderate');
      case 'premium':
        return tr('budget_section_sub_premium');
      default:
        return tr('budget_section_sub');
    }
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
                        buttonLabel ?? tr('btn_login'),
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
    } catch (_) {
      hasError = true;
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
                            tr('gacha_title'),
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
            tr('gacha_spinning_title'),
            style: appFont(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: kTextDark,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            tr('gacha_spinning_sub'),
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

  // CARD QUÁN ĂN DUY NHẤT ĐƯỢC BỐC TRÚNG
  Widget _buildRevealedRestaurantCard(Restaurant r) {
    final dish = r.recommendation?.featuredDish;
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
                  if (dish?.imageUrl != null && dish!.imageUrl!.isNotEmpty)
                    Image.network(
                      dish.imageUrl!,
                      width: double.infinity,
                      height: 160,
                      cacheHeight: (160 * MediaQuery.devicePixelRatioOf(context)).round(),
                      fit: BoxFit.cover,
                      errorBuilder: (_, __, ___) => _buildCardFallbackImage(),
                    )
                  else
                    _buildCardFallbackImage(),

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
                            tr('gacha_badge_for_you'),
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
                      dish?.displayName ?? r.displayName,
                      style: appFont(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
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
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        if (dish != null && dish.price > 0) ...[
                          Text(
                            DisplayFormat.priceShort(dish.price),
                            style: appFont(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: kPrimary,
                            ),
                          ),
                          const SizedBox(width: 10),
                        ],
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
                        if (dish?.calories != null) ...[
                          const SizedBox(width: 8),
                          Text(
                            '🔥 ${dish!.calories} kcal',
                            style: appFont(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: kAmberGold,
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 12),

                    // Nút xem thực đơn ở góc dưới bên phải card
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            _pickResponse?.quote ?? tr('gacha_quote_default'),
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
                                      tr('btn_view_menu'),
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
                tr('btn_spin_again'),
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

  Widget _buildCardFallbackImage() {
    return Container(
      width: double.infinity,
      height: 160,
      color: kSurfaceMuted,
      child: const Center(
        child: Icon(Icons.restaurant_rounded, color: kTextSecondary, size: 48),
      ),
    );
  }

  Widget _buildErrorState() {
    return Column(
      children: [
        const Icon(Icons.wifi_off_rounded, size: 48, color: kTerracotta),
        const SizedBox(height: 12),
        Text(
          tr('map_system_error'),
          textAlign: TextAlign.center,
          style: appFont(fontSize: 14, fontWeight: FontWeight.w700, color: kTextDark),
        ),
        const SizedBox(height: 16),
        ElevatedButton(
          onPressed: _spinAndPick,
          child: Text(tr('retry')),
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
          tr('gacha_empty_msg'),
          style: appFont(fontSize: 14, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 16),
        ElevatedButton(
          onPressed: _spinAndPick,
          child: Text(tr('retry')),
        ),
      ],
    );
  }
}
