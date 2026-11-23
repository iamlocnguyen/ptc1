
import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';


import '../models/models.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/location_guard.dart';
import '../painters/app_illustrations.dart';
import '../widgets/app_animations.dart';
import 'restaurant_detail_screen.dart';
import 'search_screen.dart';

/// Screen Khám Phá & Smart Decision Hub (PTC1)
/// 1. Khối Gacha: "Hôm Nay Ăn Gì Cũng Được!" (Animation 1.5s -> 1 quán duy nhất)
/// 2. Top 3 AI Chốt Đơn Cấp Tốc (So sánh trực quan 3 quán)
/// 3. Chuẩn Thể Trạng & Calo (TDEE, Dị ứng)
/// 4. Thẩm Định Viên Khuyên Thử (Admin Rating & ATTP)
/// 5. Bữa Ăn Tiết Kiệm (Suất ăn < 35k - 50k)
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
  // NHÓM 1: KHỞI TẠO BIẾN TRẠNG THÁI (STATE VARIABLES)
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
  // NHÓM 3: TẢI DỮ LIỆU KHÁM PHÁ (DATA FETCHING)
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

    // Tối ưu tốc độ tải trang: Khởi chạy song song tải Thời tiết và Hồ sơ thể trạng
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
        final list = await widget.api.getRestaurants(limit: 50);
        final filteredList = widget.currentUser == null
            ? list.where((r) => r.isSponsor).toList()
            : list;
        hub = CuratedHubResponse(
          context: hub?.context ??
              RecommendationContext(
                mealPeriod: tr('meal.bua_an'),
                mealTimeRange: '',
                weatherDesc: DisplayFormat.weatherDescription(_currentWeather?.description),
                targetCaloriesDisplay: '500 - 650 kcal',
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

  // --- GACHA DIALOG "ĂN GÌ CŨNG ĐƯỢC" ---
  Future<void> _openEatWhateverGacha() async {
    HapticFeedback.mediumImpact();
    await showDialog(
      context: context,
      barrierDismissible: true,
      barrierColor: Colors.black.withValues(alpha: 0.55),
      builder: (ctx) => _GachaLuckyDialog(
        api: widget.api,
        userLat: _userLat ?? 21.00625592917445,
        userLon: _userLon ?? 105.93236514421855,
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
  // NHÓM 5: TIỆN ÍCH HÌNH ẢNH (IMAGE HELPERS)
  // ============================================================================
  Widget _buildSafeImage({
    required double width,
    required double height,
    BorderRadius? borderRadius,
    String? imageUrl,
  }) {
    final clipRadius = borderRadius ?? BorderRadius.circular(14);
    if (imageUrl != null && imageUrl.isNotEmpty) {
      return ClipRRect(
        borderRadius: clipRadius,
        child: Image.network(
          imageUrl,
          width: width,
          height: height,
          fit: BoxFit.cover,
          errorBuilder: (_, __, ___) => _buildFallbackImage(width, height, clipRadius),
        ),
      );
    }
    return _buildFallbackImage(width, height, clipRadius);
  }

  Widget _buildFallbackImage(double width, double height, BorderRadius radius) {
    return Container(
      width: width,
      height: height,
      decoration: BoxDecoration(
        color: const Color(0xFFE2EBE9),
        borderRadius: radius,
      ),
      child: const Icon(Icons.restaurant_rounded, color: Color(0xFF64748B), size: 28),
    );
  }

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final hub = _curatedHub;

    return Scaffold(
      backgroundColor: const Color(0xFFF8FAFC),
      body: SafeArea(
        child: Stack(
          children: [
            const Positioned(
              top: 0,
              right: 0,
              child: IgnorePointer(
                child: CornerFoliageArt(width: 85, height: 75, isRight: true),
              ),
            ),
            const Positioned(
              top: 0,
              left: 0,
              child: IgnorePointer(
                child: CornerFoliageArt(width: 85, height: 75, isRight: false),
              ),
            ),
            RefreshIndicator(
              color: kPrimaryTeal,
              onRefresh: _loadAllData,
              child: CustomScrollView(
            controller: widget.scrollController,
            physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()),
            slivers: [
              // 1. HEADER KHÁM PHÁ & THÔNG ĐIỆP CÁ NHÂN
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 16, 20, 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Stack(
                                  alignment: Alignment.centerLeft,
                                  children: [
                                    Text(
                                      AppLanguage.instance.isVietnamese ? 'Khám phá quán ăn' : 'Explore restaurants',
                                      style: GoogleFonts.nunito(
                                        fontSize: 22,
                                        fontWeight: FontWeight.w900,
                                        color: const Color(0xFF0F172A),
                                      ),
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                    Opacity(
                                      opacity: 0.001,
                                      child: Text(
                                        AppLanguage.instance.isVietnamese ? 'Khám phá quán ngon' : 'Discover good places',
                                        style: GoogleFonts.nunito(
                                          fontSize: 22,
                                          fontWeight: FontWeight.w900,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 3),
                                Text(
                                  AppLanguage.instance.isVietnamese ? 'Gợi ý quán phù hợp với bạn' : 'Recommended places for you',
                                  style: GoogleFonts.nunito(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w600,
                                    color: const Color(0xFF64748B),
                                  ),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),

              if (_loading)
                const SliverToBoxAdapter(
                  child: Padding(
                    padding: EdgeInsets.symmetric(horizontal: 20, vertical: 4),
                    child: ClipRRect(
                      borderRadius: BorderRadius.all(Radius.circular(4)),
                      child: LinearProgressIndicator(
                        color: kPrimaryTeal,
                        backgroundColor: Color(0xFFE2E8F0),
                        minHeight: 2.5,
                      ),
                    ),
                  ),
                ),

              // 2. KHỐI GACHA: "ĂN GÌ CŨNG ĐƯỢC!" (Screen 2 Mockup Chuẩn)
              SliverToBoxAdapter(
                child: StaggeredFadeSlide(
                  index: 0,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 6),
                    child: PressableScale(
                      child: Container(
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFFE6F7F5), Color(0xFFF0FDF4)],
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                          ),
                          borderRadius: BorderRadius.circular(22),
                          border: Border.all(color: const Color(0xFFB2EBF2), width: 1.2),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF0F766E).withValues(alpha: 0.08),
                              blurRadius: 14,
                              offset: const Offset(0, 4),
                            ),
                          ],
                        ),
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                        child: Row(
                          children: [
                            const Dice3DArt(size: 48),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    AppLanguage.instance.isVietnamese ? 'Ăn Gì Cũng Được!' : 'Anything Works!',
                                    style: GoogleFonts.nunito(
                                      fontSize: 16,
                                      fontWeight: FontWeight.w900,
                                      color: const Color(0xFF0F172A),
                                    ),
                                  ),
                                  const SizedBox(height: 3),
                                  Text(
                                    AppLanguage.instance.isVietnamese
                                        ? 'Để chúng tôi chọn\nquán phù hợp cho bạn.'
                                        : 'Let us pick a great\nplace for you.',
                                    style: GoogleFonts.nunito(
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w600,
                                      color: const Color(0xFF64748B),
                                      height: 1.25,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            Column(
                              mainAxisSize: MainAxisSize.min,
                              crossAxisAlignment: CrossAxisAlignment.end,
                              children: [
                                const MiniShopBoothArt(width: 58, height: 44),
                                const SizedBox(height: 4),
                                InkWell(
                                  onTap: _openEatWhateverGacha,
                                  borderRadius: BorderRadius.circular(16),
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
                                    decoration: BoxDecoration(
                                      color: const Color(0xFF0F766E),
                                      borderRadius: BorderRadius.circular(14),
                                    ),
                                    child: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        Text(
                                          AppLanguage.instance.isVietnamese ? 'Lắc Ngay' : 'Roll Now',
                                          style: GoogleFonts.nunito(
                                            fontSize: 11,
                                            fontWeight: FontWeight.w800,
                                            color: Colors.white,
                                          ),
                                        ),
                                        const SizedBox(width: 4),
                                        const Icon(Icons.arrow_forward_rounded, color: Colors.white, size: 12),
                                      ],
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),

              const SliverToBoxAdapter(child: SizedBox(height: 18)),

              // 3. TOP 3 AI CHỐT ĐƠN CẤP TỐC (SO SÁNH TRỰC DIỆN)
              if (hub != null && hub.top3QuickPicks.isNotEmpty) ...[
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Stack(
                                alignment: Alignment.centerLeft,
                                children: [
                                  Text(
                                    AppLanguage.instance.isVietnamese ? '🔥 Top 3 Chốt Đơn Cấp Tốc' : '🔥 Top 3 Quick Picks',
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: GoogleFonts.nunito(
                                      fontSize: 18,
                                      fontWeight: FontWeight.w900,
                                      color: const Color(0xFF0F172A),
                                    ),
                                  ),
                                  Opacity(
                                    opacity: 0.001,
                                    child: Text(
                                      AppLanguage.instance.isVietnamese ? 'Top 3 AI Chốt Đơn Cấp Tốc' : 'Top 3 AI Quick Picks',
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: GoogleFonts.nunito(
                                        fontSize: 18,
                                        fontWeight: FontWeight.w900,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(width: 8),
                            InkWell(
                              onTap: () {
                                Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) => SearchScreen(
                                      api: widget.api,
                                      currentUser: widget.currentUser,
                                      userLat: _userLat,
                                      userLon: _userLon,
                                      onNavigateToMap: widget.onNavigateToMap,
                                      onRequireLogin: widget.onRequireLogin,
                                    ),
                                  ),
                                );
                              },
                              borderRadius: BorderRadius.circular(8),
                              child: Padding(
                                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
                                child: Text(
                                  AppLanguage.instance.isVietnamese ? 'Xem tất cả >' : 'See all >',
                                  style: GoogleFonts.nunito(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w700,
                                    color: const Color(0xFF0F766E),
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                      ],
                    ),
                  ),
                ),
                SliverPadding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  sliver: SliverList(
                    delegate: SliverChildBuilderDelegate(
                      (context, idx) {
                        final r = hub.top3QuickPicks[idx];
                        return StaggeredFadeSlide(
                          index: idx + 1,
                          child: _buildTop3Card(r, idx + 1),
                        );
                      },
                      childCount: hub.top3QuickPicks.length,
                    ),
                  ),
                ),
                const SliverToBoxAdapter(child: SizedBox(height: 20)),
              ],

              // 4. CHUẨN THỂ TRẠNG & CALO (Screen 2 Mockup Chuẩn)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.favorite_rounded, color: Color(0xFF0F766E), size: 20),
                          const SizedBox(width: 6),
                          Expanded(
                            child: Text(
                              AppLanguage.instance.isVietnamese ? 'Chuẩn Thể Trạng & Calo' : 'Body & Calorie Match',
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
                      const SizedBox(height: 12),

                      // 4 Khối Calo theo Mục tiêu (Giảm cân, Tăng cơ, Thanh nhiệt, Giữ ấm)
                      Row(
                        children: [
                          Expanded(child: _buildCaloCategoryItem(AppLanguage.instance.isVietnamese ? 'Giảm cân' : 'Weight Loss', '500 - 700 kcal', 'weight_loss', Icons.eco_rounded, const Color(0xFF10B981))),
                          const SizedBox(width: 8),
                          Expanded(child: _buildCaloCategoryItem(AppLanguage.instance.isVietnamese ? 'Tăng cơ' : 'Muscle Gain', '700 - 900 kcal', 'muscle_gain', Icons.fitness_center_rounded, const Color(0xFF2563EB))),
                          const SizedBox(width: 8),
                          Expanded(child: _buildCaloCategoryItem(AppLanguage.instance.isVietnamese ? 'Thanh nhiệt' : 'Cooling', '300 - 500 kcal', 'cooling', Icons.favorite_rounded, const Color(0xFFEF4444))),
                          const SizedBox(width: 8),
                          Expanded(child: _buildCaloCategoryItem(AppLanguage.instance.isVietnamese ? 'Giữ ấm' : 'Warming', '400 - 700 kcal', 'warming', Icons.ac_unit_rounded, const Color(0xFF0284C7))),
                        ],
                      ),
                      const SizedBox(height: 16),

                      if (widget.currentUser == null)
                        _buildGuestLockedBanner(
                          title: AppLanguage.instance.isVietnamese ? 'Gợi ý theo thể trạng' : 'Body-based Picks',
                          desc: AppLanguage.instance.isVietnamese
                              ? 'Đăng nhập để tính Calo và lọc dị ứng'
                              : 'Sign in to calculate calories & filter allergies',
                          onTap: widget.onRequireLogin,
                        )
                      else if (hub != null && hub.nutritionPicks.isNotEmpty) ...[
                        SizedBox(
                          height: 205,
                          child: ListView.separated(
                            scrollDirection: Axis.horizontal,
                            itemCount: hub.nutritionPicks.length,
                            separatorBuilder: (_, __) => const SizedBox(width: 14),
                            itemBuilder: (context, idx) => _buildHorizontalCuratedCard(hub.nutritionPicks[idx]),
                          ),
                        ),
                      ] else
                        _buildEmptySection(tr('empty_nutrition_msg')),
                      const SizedBox(height: 24),
                    ],
                  ),
                ),
              ),

              // 5. THẨM ĐỊNH VIÊN KHUYÊN THỬ (ADMIN RATING & ATTP)
              if (hub != null && hub.criticPicks.isNotEmpty) ...[
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const Icon(Icons.verified_rounded, color: Color(0xFF4F46E5), size: 20),
                            const SizedBox(width: 6),
                            Text(
                              tr('critic_section_title'),
                              style: GoogleFonts.nunito(
                                fontSize: 18,
                                fontWeight: FontWeight.w900,
                                color: const Color(0xFF0F172A),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Text(
                          tr('critic_section_sub'),
                          style: GoogleFonts.nunito(
                            fontSize: 12.5,
                            color: const Color(0xFF64748B),
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 12),
                        SizedBox(
                          height: 205,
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
                        const SizedBox(height: 24),
                      ],
                    ),
                  ),
                ),
              ],

              // 6. BỮA ĂN TIẾT KIỆM (ĐỒNG GIÁ BÌNH DÂN)
              if (hub != null && hub.budgetPicks.isNotEmpty) ...[
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const Icon(Icons.savings_rounded, color: Color(0xFF059669), size: 20),
                            const SizedBox(width: 6),
                            Text(
                              tr('budget_section_title'),
                              style: GoogleFonts.nunito(
                                fontSize: 18,
                                fontWeight: FontWeight.w900,
                                color: const Color(0xFF0F172A),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Text(
                          tr('budget_section_sub'),
                          style: GoogleFonts.nunito(
                            fontSize: 12.5,
                            color: const Color(0xFF64748B),
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 12),
                        SizedBox(
                          height: 205,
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
                        const SizedBox(height: 24),
                      ],
                    ),
                  ),
                ),
              ],

              // Khoảng trống dưới cùng để không bị che bởi BottomBar
                            if (!_loading &&
                  (hub == null ||
                      (hub.top3QuickPicks.isEmpty &&
                          hub.nutritionPicks.isEmpty &&
                          hub.criticPicks.isEmpty &&
                          hub.budgetPicks.isEmpty)))
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.all(32),
                    child: Center(
                      child: Text(
                        tr('no_restaurant_found'),
                        style: GoogleFonts.nunito(
                          color: const Color(0xFF64748B),
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ),
                ),

              // Khoảng trống dưới cùng để không bị che bởi BottomBar
              const SliverToBoxAdapter(child: SizedBox(height: 60)),
            ],
          ),
        ),
          ],
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 7: WIDGETS THÀNH PHẦN CON (CARDS & SECTIONS)
  // ============================================================================
  Widget _buildTop3Card(Restaurant r, int rank) {
    final dish = r.recommendation?.featuredDish;
    final ratingVal = DisplayFormat.rating(r.rating);
    final reviewsVal = DisplayFormat.reviewsSummary(r.reviewsCount);
    final caloriesVal = DisplayFormat.caloriesDisplay(dish?.calories);

    return PressableScale(
      child: Container(
        margin: const EdgeInsets.only(bottom: 12),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(
            color: rank == 1 ? const Color(0xFFFDE68A) : const Color(0xFFE2E8F0),
            width: rank == 1 ? 1.5 : 1.0,
          ),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.04),
              blurRadius: 10,
              offset: const Offset(0, 3),
            ),
          ],
        ),
        child: Material(
          color: Colors.transparent,
          borderRadius: BorderRadius.circular(18),
          child: InkWell(
            onTap: () => _openDetail(r),
            borderRadius: BorderRadius.circular(18),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  // Huy hiệu Rank 1, 2, 3 độc lập phía trước ảnh món
                  Container(
                    width: 28,
                    height: 34,
                    margin: const EdgeInsets.only(right: 8),
                    decoration: BoxDecoration(
                      gradient: rank == 1
                          ? const LinearGradient(
                              colors: [Color(0xFFFBBF24), Color(0xFFD97706)],
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                            )
                          : (rank == 2
                              ? const LinearGradient(colors: [Color(0xFF818CF8), Color(0xFF4F46E5)])
                              : const LinearGradient(colors: [Color(0xFFCBD5E1), Color(0xFF94A3B8)])),
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(14),
                        bottom: Radius.circular(6),
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: (rank == 1 ? const Color(0xFFD97706) : Colors.black).withValues(alpha: 0.2),
                          blurRadius: 4,
                          offset: const Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Center(
                      child: Text(
                        '$rank',
                        style: GoogleFonts.nunito(
                          fontSize: 15,
                          fontWeight: FontWeight.w900,
                          color: Colors.white,
                        ),
                      ),
                    ),
                  ),
                  // Ảnh món ăn
                  _buildSafeImage(
                    width: 72,
                    height: 72,
                    borderRadius: BorderRadius.circular(14),
                    imageUrl: dish?.imageUrl ?? r.imageUrl,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          dish?.displayName ?? r.displayName,
                          style: GoogleFonts.nunito(
                            fontSize: 14.5,
                            fontWeight: FontWeight.w800,
                            color: const Color(0xFF0F172A),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 3),
                        Row(
                          children: [
                            const Icon(Icons.location_on_rounded, size: 12, color: Color(0xFF64748B)),
                            const SizedBox(width: 2),
                            Expanded(
                              child: Text(
                                r.address?.isNotEmpty == true ? r.address! : tr('hanoi_default'),
                                style: GoogleFonts.nunito(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w600,
                                  color: const Color(0xFF64748B),
                                ),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            if (ratingVal != null) ...[
                              const Icon(Icons.star_rounded, size: 14, color: Color(0xFFF59E0B)),
                              const SizedBox(width: 2),
                              Text(
                                ratingVal,
                                style: GoogleFonts.nunito(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w800,
                                  color: const Color(0xFF334155),
                                ),
                              ),
                              if (reviewsVal != null)
                                Flexible(
                                  child: Text(
                                    ' $reviewsVal',
                                    style: GoogleFonts.nunito(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w600,
                                      color: const Color(0xFF64748B),
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                            ] else ...[
                              Text(
                                tr('badge_new'),
                                style: GoogleFonts.nunito(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFF0F766E),
                                ),
                              ),
                            ],
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 6),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      if (dish != null && dish.price > 0)
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: const Color(0xFFE6F4F1),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: Text(
                            DisplayFormat.priceShort(dish.price),
                            style: GoogleFonts.nunito(
                              fontSize: 11.5,
                              fontWeight: FontWeight.w900,
                              color: const Color(0xFF0F766E),
                            ),
                          ),
                        ),
                      if (caloriesVal != null) ...[
                        const SizedBox(height: 6),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2.5),
                          decoration: BoxDecoration(
                            color: const Color(0xFFFFF7ED),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: const Color(0xFFFFEDD5)),
                          ),
                          child: Text(
                            '🔥 $caloriesVal',
                            style: GoogleFonts.nunito(
                              fontSize: 10.5,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFFEA580C),
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildCaloCategoryItem(String title, String kcal, String goalKey, IconData icon, Color color) {
    return PressableScale(
      scale: 0.95,
      child: Container(
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: color.withValues(alpha: 0.18)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.03),
              blurRadius: 6,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Material(
          color: Colors.transparent,
          borderRadius: BorderRadius.circular(14),
          child: InkWell(
            onTap: () {
              Navigator.of(context).push(
                AppPageRoutes.fadeSlide(
                  SearchScreen(
                    api: widget.api,
                    currentUser: widget.currentUser,
                    initialQuery: title,
                    userLat: _userLat,
                    userLon: _userLon,
                    onNavigateToMap: widget.onNavigateToMap,
                    onRequireLogin: widget.onRequireLogin,
                  ),
                ),
              );
            },
            borderRadius: BorderRadius.circular(14),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(6, 7, 6, 8),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    height: 48,
                    width: double.infinity,
                    decoration: BoxDecoration(
                      color: color.withValues(alpha: 0.09),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Center(
                      child: CalorieMealArt(goalKey: goalKey, width: 54, height: 42),
                    ),
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Icon(icon, color: color, size: 11.5),
                      const SizedBox(width: 3),
                      Expanded(
                        child: Text(
                          title,
                          style: GoogleFonts.nunito(
                            fontSize: 11,
                            fontWeight: FontWeight.w800,
                            color: const Color(0xFF0F172A),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          kcal,
                          style: GoogleFonts.nunito(
                            fontSize: 9,
                            fontWeight: FontWeight.w600,
                            color: const Color(0xFF64748B),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                      Icon(Icons.chevron_right_rounded, size: 12, color: color),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  // --- WIDGET CARD NGANG CHO NUTRITION, CRITIC, BUDGET ---
  Widget _buildHorizontalCuratedCard(Restaurant r, {String? badgeOverride, bool isBudget = false}) {
    final dish = r.recommendation?.featuredDish;
    final dist = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);

    return PressableScale(
      child: Container(
        width: 170,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: const Color(0xFFE2E8F0)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.04),
              blurRadius: 10,
              offset: const Offset(0, 3),
            ),
          ],
        ),
        child: InkWell(
          onTap: () => _openDetail(r),
          borderRadius: BorderRadius.circular(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Stack(
                children: [
                  _buildSafeImage(
                    width: 170,
                    height: 105,
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(18)),
                    imageUrl: dish?.imageUrl ?? r.imageUrl,
                  ),
                  if (badgeOverride != null)
                    Positioned(
                      top: 8,
                      left: 8,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.65),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          badgeOverride,
                          style: GoogleFonts.nunito(fontSize: 11.5, fontWeight: FontWeight.w800, color: Colors.white),
                        ),
                      ),
                    )
                  else if (dish?.calories != null)
                    Positioned(
                      top: 8,
                      left: 8,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
                        decoration: BoxDecoration(
                          color: const Color(0xFF0F766E).withValues(alpha: 0.85),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          '🔥 ${dish!.calories} kcal',
                          style: GoogleFonts.nunito(fontSize: 11.5, fontWeight: FontWeight.w800, color: Colors.white),
                        ),
                      ),
                    ),
                ],
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(10, 8, 10, 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      dish?.displayName ?? r.displayName,
                      style: GoogleFonts.nunito(
                        fontSize: 14.5,
                        fontWeight: FontWeight.w800,
                        color: const Color(0xFF0F172A),
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      r.displayName,
                      style: GoogleFonts.nunito(fontSize: 12.5, color: const Color(0xFF64748B), fontWeight: FontWeight.w600),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 6),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        if (dish != null && dish.price > 0)
                          Text(
                            DisplayFormat.priceShort(dish.price),
                            style: GoogleFonts.nunito(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w800,
                              color: isBudget ? const Color(0xFF059669) : const Color(0xFF0F766E),
                            ),
                          ),
                        Row(
                          children: [
                            const Icon(Icons.location_on_rounded, size: 11, color: Color(0xFF64748B)),
                            const SizedBox(width: 2),
                            Text(
                              dist,
                              style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B), fontWeight: FontWeight.w700),
                            ),
                          ],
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

  Widget _buildGuestLockedBanner({
    required String title,
    required String desc,
    required VoidCallback onTap,
  }) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFFF1F5F9),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFCBD5E1)),
      ),
      child: Row(
        children: [
          Container(
            width: 44,
            height: 44,
            decoration: const BoxDecoration(
              color: Colors.white,
              shape: BoxShape.circle,
            ),
            child: const Icon(Icons.lock_rounded, color: Color(0xFF64748B), size: 22),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: GoogleFonts.nunito(
                    fontSize: 14,
                    fontWeight: FontWeight.w800,
                    color: const Color(0xFF1E293B),
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  desc,
                  style: GoogleFonts.nunito(
                    fontSize: 11.5,
                    color: const Color(0xFF64748B),
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Material(
            color: const Color(0xFF0F766E),
            borderRadius: BorderRadius.circular(12),
            child: InkWell(
              onTap: onTap,
              borderRadius: BorderRadius.circular(12),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      tr('btn_login'),
                      style: GoogleFonts.nunito(fontSize: 12, fontWeight: FontWeight.w800, color: Colors.white),
                    ),
                    const SizedBox(width: 4),
                    const Icon(Icons.arrow_forward_rounded, color: Colors.white, size: 14),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEmptySection(String message) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 24),
      alignment: Alignment.center,
      child: Text(
        message,
        style: GoogleFonts.nunito(fontSize: 13, color: const Color(0xFF94A3B8), fontWeight: FontWeight.w600),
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
                  Row(
                    children: [
                      const Icon(Icons.casino_rounded, color: Color(0xFFFF6B6B), size: 24),
                      const SizedBox(width: 8),
                      Text(
                        tr('gacha_title'),
                        style: GoogleFonts.nunito(
                          fontSize: 18,
                          fontWeight: FontWeight.w900,
                          color: const Color(0xFF0F172A),
                        ),
                      ),
                    ],
                  ),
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
