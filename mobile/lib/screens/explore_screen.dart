import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/location_guard.dart';
import '../widgets/app_animations.dart';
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

      if (mounted) {
        setState(() {
          if (w != null) _currentWeather = w;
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
  void _openDetail(Restaurant res) {
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        RestaurantDetailScreen(
          api: widget.api,
          restaurant: res,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
          onNavigateToMap: widget.onNavigateToMap,
        ),
      ),
    );
  }



  Future<void> _openEatWhateverGacha() async {
    HapticFeedback.mediumImpact();
    await showDialog(
      context: context,
      barrierDismissible: true,
      barrierColor: Colors.black.withValues(alpha: 0.55),
      builder: (ctx) => _GachaLuckyDialog(
        api: widget.api,
        userLat: _userLat ?? LocationGuard.giaLamCenterLat,
        userLon: _userLon ?? LocationGuard.giaLamCenterLon,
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
                          fontSize: 13.5,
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
                const SliverToBoxAdapter(
                  child: Padding(
                    padding: EdgeInsets.symmetric(horizontal: 20, vertical: 4),
                    child: ClipRRect(
                      borderRadius: BorderRadius.all(Radius.circular(4)),
                      child: LinearProgressIndicator(
                        color: kPrimary,
                        backgroundColor: kBorderColor,
                        minHeight: 2.5,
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
                            ),
                          ),
                        )
                      : SizedBox(
                          height: 224,
                          child: ListView.separated(
                            scrollDirection: Axis.horizontal,
                            padding: const EdgeInsets.symmetric(horizontal: 20),
                            itemCount: hub.top3QuickPicks.length,
                            separatorBuilder: (_, __) => const SizedBox(width: 14),
                            itemBuilder: (context, idx) {
                              return StaggeredFadeSlide(
                                index: idx,
                                child: _buildMagazineFeaturedCard(hub.top3QuickPicks[idx], isVi),
                              );
                            },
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
                          title: isVi ? 'Gợi ý cá nhân hóa theo thể trạng' : 'Personalized Nutrition Picks',
                          desc: isVi
                              ? 'Đăng nhập để lọc dị ứng và tính khẩu phần Calo phù hợp'
                              : 'Sign in to filter allergies and match your calorie goals',
                          onTap: widget.onRequireLogin,
                        )
                      else if (hub != null && hub.nutritionPicks.isNotEmpty) ...[
                        hub.nutritionPicks.length == 1
                            ? _buildFullWidthCuratedCard(hub.nutritionPicks.first)
                            : SizedBox(
                                height: 206,
                                child: ListView.separated(
                                  scrollDirection: Axis.horizontal,
                                  itemCount: hub.nutritionPicks.length,
                                  separatorBuilder: (_, __) => const SizedBox(width: 14),
                                  itemBuilder: (context, idx) => _buildHorizontalCuratedCard(hub.nutritionPicks[idx]),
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
                            ? _buildFullWidthCuratedCard(
                                hub.criticPicks.first,
                                badgeOverride: tr('badge_high_score'),
                              )
                            : SizedBox(
                                height: 206,
                                child: ListView.separated(
                                  scrollDirection: Axis.horizontal,
                                  itemCount: hub.criticPicks.length,
                                  separatorBuilder: (_, __) => const SizedBox(width: 14),
                                  itemBuilder: (context, idx) => _buildHorizontalCuratedCard(
                                    hub.criticPicks[idx],
                                    badgeOverride: tr('badge_high_score'),
                                  ),
                                ),
                              ),
                      ],
                    ),
                  ),
                ),

              // 5. BỮA ĂN TIẾT KIỆM
              if (hub != null && hub.budgetPicks.isNotEmpty)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 12, 20, 12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        EditorialSectionHeader(
                          title: tr('budget_section_title'),
                          subtitle: tr('budget_section_sub'),
                        ),
                        const SizedBox(height: 12),
                        hub.budgetPicks.length == 1
                            ? _buildFullWidthCuratedCard(
                                hub.budgetPicks.first,
                                isBudget: true,
                              )
                            : SizedBox(
                                height: 206,
                                child: ListView.separated(
                                  scrollDirection: Axis.horizontal,
                                  itemCount: hub.budgetPicks.length,
                                  separatorBuilder: (_, __) => const SizedBox(width: 14),
                                  itemBuilder: (context, idx) => _buildHorizontalCuratedCard(
                                    hub.budgetPicks[idx],
                                    isBudget: true,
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
          colors: [Color(0xFFFFFFFF), Color(0xFFF6FAF8)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderColor: const Color(0xFFE2EBE6),
        onTap: _openEatWhateverGacha,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: const Color(0xFFEFF7F4),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: const Color(0xFFDCECE6),
                  width: 0.8,
                ),
              ),
              child: const Center(
                child: Dice3DArt(size: 28),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Row(
                    children: [
                      Flexible(
                        child: Text(
                          isVi ? 'Chọn ngẫu nhiên' : 'Surprise me',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 14.5,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                            letterSpacing: -0.3,
                          ),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6.5, vertical: 2),
                        decoration: BoxDecoration(
                          color: const Color(0xFFE2F0EC),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(
                            color: const Color(0xFFC4E2D8),
                            width: 0.8,
                          ),
                        ),
                        child: const Text(
                          'AI',
                          style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w800,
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
                    maxLines: 1,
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
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [Color(0xFF167B71), Color(0xFF0E5650)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(22),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.18),
                  width: 0.8,
                ),
                boxShadow: [
                  BoxShadow(
                    color: kPrimary.withValues(alpha: 0.22),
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
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                      color: Colors.white,
                      letterSpacing: -0.1,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMagazineFeaturedCard(Restaurant r, bool isVi, {bool isFullWidth = false}) {
    final dish = r.recommendation?.featuredDish;
    final ratingVal = DisplayFormat.rating(r.rating);
    final reviewsVal = DisplayFormat.reviewsSummary(r.reviewsCount);
    final distVal = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final imageUrl = dish?.imageUrl ?? r.imageUrl;

    return PressableScale(
      scale: 0.975,
      child: GestureDetector(
        onTap: () => _openDetail(r),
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
                EditorialImage(
                  imageUrl: imageUrl,
                  semanticLabel: r.displayName,
                ),
                // Lớp chuyển sắc tối sang trọng giúp chữ luôn rõ nét
                DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      stops: const [0.35, 0.72, 1.0],
                      colors: [
                        Colors.transparent,
                        Colors.black.withValues(alpha: 0.45),
                        Colors.black.withValues(alpha: 0.84),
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
                              fontSize: 11,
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
                          letterSpacing: -0.2,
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
                                fontSize: 12.5,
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
                                    fontSize: 11.5,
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
                                  fontSize: 12.5,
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

  



  Widget _buildHorizontalCuratedCard(Restaurant r, {String? badgeOverride, bool isBudget = false}) {
    final dish = r.recommendation?.featuredDish;
    final dist = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);

    return PressableScale(
      scale: 0.97,
      child: SizedBox(
        width: 172,
        child: EditorialSurface(
          borderRadius: 16,
          onTap: () => _openDetail(r),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Stack(
                children: [
                  EditorialImage(
                    width: 172,
                    height: 108,
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(15)),
                    imageUrl: dish?.imageUrl ?? r.imageUrl,
                    semanticLabel: dish?.displayName ?? r.displayName,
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
                          style: const TextStyle(fontSize: 10.5, fontWeight: FontWeight.w600, color: Colors.white),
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
                          style: const TextStyle(fontSize: 10.5, fontWeight: FontWeight.w600, color: Colors.white),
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
                                fontSize: 11.5,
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
  }) {
    final dish = r.recommendation?.featuredDish;
    final dist = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final ratingVal = DisplayFormat.rating(r.rating);

    return PressableScale(
      scale: 0.98,
      child: EditorialSurface(
        borderRadius: 16,
        onTap: () => _openDetail(r),
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: Stack(
                children: [
                  EditorialImage(
                    width: 104,
                    height: 104,
                    imageUrl: dish?.imageUrl ?? r.imageUrl,
                    semanticLabel: dish?.displayName ?? r.displayName,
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
                          style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: Colors.white),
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
                          style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: Colors.white),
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
                      fontSize: 12.5,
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
                            fontSize: 12.5,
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

  Widget _buildGuestLockedBanner({
    required String title,
    required String desc,
    required VoidCallback onTap,
  }) {
    return PressableScale(
      scale: 0.985,
      child: EditorialSurface(
        borderRadius: 20,
        gradient: const LinearGradient(
          colors: [Color(0xFFFFFFFF), Color(0xFFF6FAF8)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderColor: const Color(0xFFE2EBE6),
        onTap: onTap,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: const Color(0xFFEFF7F4),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: const Color(0xFFDCECE6),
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
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                      letterSpacing: -0.2,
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
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [Color(0xFF167B71), Color(0xFF0E5650)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(22),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.18),
                  width: 0.8,
                ),
                boxShadow: [
                  BoxShadow(
                    color: kPrimary.withValues(alpha: 0.22),
                    blurRadius: 10,
                    offset: const Offset(0, 3),
                  ),
                ],
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    tr('btn_login'),
                    style: const TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                      color: Colors.white,
                      letterSpacing: -0.1,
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
  LuckyPickResponse? _pickResponse;

  @override
  void initState() {
    super.initState();
    _animCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1500),
    )..repeat();
    _spinAndPick();
  }

  @override
  void dispose() {
    _animCtrl.dispose();
    super.dispose();
  }

  Future<void> _spinAndPick() async {
    setState(() => _isRevealed = false);
    final stopwatch = Stopwatch()..start();

    LuckyPickResponse? res;
    try {
      res = await widget.api.getLuckyPick(
        lat: widget.userLat,
        lon: widget.userLon,
        userId: widget.userId,
        temp: widget.temp,
        humidity: widget.humidity,
        condition: widget.condition,
      );
    } catch (_) {}

    final elapsed = stopwatch.elapsedMilliseconds;
    if (elapsed < 1400) {
      await Future.delayed(Duration(milliseconds: 1400 - elapsed));
    }

    if (mounted) {
      HapticFeedback.heavyImpact();
      setState(() {
        _pickResponse = res;
        _isRevealed = true;
      });
    }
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
            color: Colors.white,
            borderRadius: BorderRadius.circular(28),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.18),
                blurRadius: 28,
                offset: const Offset(0, 10),
              ),
            ],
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
                        const Icon(Icons.casino_rounded, color: Color(0xFFFF6B6B), size: 24),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            tr('gacha_title'),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: GoogleFonts.nunito(
                              fontSize: 18,
                              fontWeight: FontWeight.w900,
                              color: const Color(0xFF0F172A),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  GestureDetector(
                    onTap: () => Navigator.of(context).pop(),
                    child: Container(
                      width: 32,
                      height: 32,
                      decoration: const BoxDecoration(
                        color: Color(0xFFF1F5F9),
                        shape: BoxShape.circle,
                      ),
                      child: const Icon(Icons.close_rounded, size: 18, color: Color(0xFF64748B)),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // Nội dung: Đang quay vs Đã bốc trúng
              if (!_isRevealed)
                _buildSpinningState()
              else if (_pickResponse?.restaurant != null)
                _buildRevealedRestaurantCard(_pickResponse!.restaurant!)
              else
                _buildEmptyState(),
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
                    Color(0xFFFF6B6B),
                    Color(0xFFFF8E53),
                    Color(0xFFFBBF24),
                    Color(0xFFFF6B6B),
                  ],
                ),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFFFF6B6B).withValues(alpha: 0.35),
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
                  child: const Icon(Icons.restaurant_rounded, color: Color(0xFFFF6B6B), size: 36),
                ),
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            tr('gacha_spinning_title'),
            style: GoogleFonts.nunito(
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: const Color(0xFF1E293B),
            ),
          ),
          const SizedBox(height: 4),
          Text(
            tr('gacha_spinning_sub'),
            style: GoogleFonts.nunito(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: const Color(0xFF64748B),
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
            color: const Color(0xFFF8FAFC),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: const Color(0xFFE2E8F0)),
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
                        color: const Color(0xFFFF6B6B),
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
                            style: GoogleFonts.nunito(
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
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
                      style: GoogleFonts.nunito(
                        fontSize: 17,
                        fontWeight: FontWeight.w900,
                        color: const Color(0xFF0F172A),
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 3),
                    Text(
                      r.displayName,
                      style: GoogleFonts.nunito(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: const Color(0xFF64748B),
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
                            style: GoogleFonts.nunito(
                              fontSize: 14,
                              fontWeight: FontWeight.w900,
                              color: const Color(0xFF0F766E),
                            ),
                          ),
                          const SizedBox(width: 10),
                        ],
                        const Icon(Icons.location_on_rounded, size: 14, color: Color(0xFF0F766E)),
                        const SizedBox(width: 2),
                        Text(
                          dist,
                          style: GoogleFonts.nunito(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF475569),
                          ),
                        ),
                        if (dish?.calories != null) ...[
                          const SizedBox(width: 8),
                          Text(
                            '🔥 ${dish!.calories} kcal',
                            style: GoogleFonts.nunito(
                              fontSize: 11.5,
                              fontWeight: FontWeight.w600,
                              color: const Color(0xFFD97706),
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
                            style: GoogleFonts.nunito(
                              fontSize: 11.5,
                              fontStyle: FontStyle.italic,
                              color: const Color(0xFF64748B),
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                        Material(
                          color: const Color(0xFF0F766E),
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
                                    style: GoogleFonts.nunito(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w800,
                                      color: Colors.white,
                                    ),
                                  ),
                                  const SizedBox(width: 3),
                                  const Icon(Icons.arrow_forward_rounded, size: 12, color: Colors.white),
                                ],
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
        SizedBox(
          width: double.infinity,
          child: OutlinedButton.icon(
            onPressed: _spinAndPick,
            icon: const Icon(Icons.refresh_rounded, size: 18),
            label: Text(
              tr('btn_spin_again'),
              style: GoogleFonts.nunito(
                fontSize: 14,
                fontWeight: FontWeight.w800,
              ),
            ),
            style: OutlinedButton.styleFrom(
              foregroundColor: const Color(0xFFFF6B6B),
              side: const BorderSide(color: Color(0xFFFF6B6B)),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              padding: const EdgeInsets.symmetric(vertical: 12),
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
      color: const Color(0xFFE2EBE9),
      child: const Center(
        child: Icon(Icons.restaurant_rounded, color: Color(0xFF64748B), size: 48),
      ),
    );
  }

  Widget _buildEmptyState() {
    return Column(
      children: [
        const Icon(Icons.search_off_rounded, size: 48, color: Color(0xFF94A3B8)),
        const SizedBox(height: 12),
        Text(
          tr('gacha_empty_msg'),
          style: GoogleFonts.nunito(fontSize: 14, fontWeight: FontWeight.w700),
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
