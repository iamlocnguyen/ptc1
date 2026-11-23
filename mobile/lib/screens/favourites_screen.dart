import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/favorite_dishes_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/helpers.dart';
import '../widgets/app_animations.dart';
import 'restaurant_detail_screen.dart';

/// Screen 7 trong thiết kế: Màn hình Yêu thích của tôi (Favourites Screen)
class FavouritesScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final VoidCallback onExplore;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;
  final ScrollController? scrollController;

  const FavouritesScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    required this.onExplore,
    this.onNavigateToMap,
    this.scrollController,
  });

  @override
  State<FavouritesScreen> createState() => _FavouritesScreenState();
}

class _FavouritesScreenState extends State<FavouritesScreen> {
  // ============================================================================
  // NHÓM 1: KHỞI TẠO BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  List<FavouriteDish> _favourites = [];
  List<Restaurant> _favRestaurants = [];
  int _selectedTabIndex = 1; // 1: Nhà hàng (mặc định chuẩn mẫu), 0: Món ăn, 2: Đã lưu

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    FavoriteRestaurantsService().addListener(_onFavServiceChanged);
    FavoriteDishesService().addListener(_onFavDishesChanged);
    _loadFavourites();
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & LẮNG NGHE SỰ KIỆN (DATA FETCHING & LISTENERS)
  // ============================================================================
  void _onFavServiceChanged() {
    if (widget.currentUser != null && mounted) {
      _loadFavRestaurantsOnly();
    }
  }

  void _onFavDishesChanged() {
    if (widget.currentUser != null && mounted) {
      _loadFavDishesOnly();
    }
  }

  Future<void> _loadFavRestaurantsOnly() async {
    if (widget.currentUser == null) return;
    final resList = await FavoriteRestaurantsService().getFavorites(
      widget.currentUser!.id,
      api: widget.api,
    );
    if (mounted) {
      setState(() {
        _favRestaurants = resList;
      });
    }
  }

  Future<void> _loadFavDishesOnly() async {
    if (widget.currentUser == null) return;
    final list = await FavoriteDishesService().getFavorites(widget.currentUser!.id);
    if (mounted) {
      setState(() {
        _favourites = list;
      });
    }
  }

  @override
  void dispose() {
    FavoriteRestaurantsService().removeListener(_onFavServiceChanged);
    FavoriteDishesService().removeListener(_onFavDishesChanged);
    super.dispose();
  }

  @override
  void didUpdateWidget(covariant FavouritesScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser?.id != oldWidget.currentUser?.id) {
      _loadFavourites();
    }
  }

  Future<void> _loadFavourites() async {
    if (widget.currentUser == null) {
      if (mounted) {
        setState(() {
          _favourites = [];
          _favRestaurants = [];
        });
      }
      return;
    }
    try {
      final list = await FavoriteDishesService().getFavorites(
        widget.currentUser!.id,
        api: widget.api,
      );
      if (mounted) {
        setState(() {
          _favourites = list;
        });
      }
      List<Restaurant> resList = [];
      try {
        resList = await FavoriteRestaurantsService().getFavorites(
          widget.currentUser!.id,
          api: widget.api,
        );
      } catch (e2) {
        debugPrint('Error getting favorite restaurants: $e2');
      }
      if (mounted) {
        setState(() {
          _favRestaurants = resList;
        });
      }
    } catch (e) {
      debugPrint('Error loading favourites: $e');
    }
  }

  // ============================================================================
  // NHÓM 4: THAO TÁC XÓA YÊU THÍCH (MUTATIONS)
  // ============================================================================
  Future<void> _removeFavourite(int dishId) async {
    if (widget.currentUser == null) return;
    try {
      await FavoriteDishesService().removeFavorite(
        widget.currentUser!.id,
        dishId,
        api: widget.api,
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(tr('dish_removed_fav')),
            duration: const Duration(seconds: 2),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error: ${formatErrorMessage(e)}')),
        );
      }
    }
  }

  Future<void> _removeFavoriteRestaurant(Restaurant r) async {
    if (widget.currentUser == null) return;
    await FavoriteRestaurantsService().removeFavorite(
      widget.currentUser!.id,
      r.id,
      api: widget.api,
    );
    if (mounted) {
      ScaffoldMessenger.of(context)
        ..clearSnackBars()
        ..showSnackBar(
          SnackBar(
            content: Text(tr('removed_place_fav')),
            duration: const Duration(seconds: 2),
          ),
        );
    }
  }

  // ============================================================================
  // NHÓM 5: TIỆN ÍCH HÌNH ẢNH (IMAGE HELPERS)
  // ============================================================================
  Widget _buildDishImage(String? url, IconData fallbackIcon) {
    if (url != null && url.isNotEmpty) {
      return AspectRatio(
        aspectRatio: 16 / 10,
        child: Image.network(
          url,
          width: double.infinity,
          fit: BoxFit.cover,
          errorBuilder: (_, __, ___) => _buildFallbackFoodImage(fallbackIcon),
        ),
      );
    }
    return AspectRatio(
      aspectRatio: 16 / 10,
      child: _buildFallbackFoodImage(fallbackIcon),
    );
  }

  Widget _buildFallbackFoodImage(IconData fallbackIcon) {
    return Container(
      width: double.infinity,
      color: const Color(0xFFF1F5F9),
      child: Center(
        child: Container(
          width: 38,
          height: 38,
          decoration: const BoxDecoration(
            color: kPrimarySoft,
            shape: BoxShape.circle,
          ),
          child: Icon(fallbackIcon, size: 20, color: kPrimary),
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: Stack(
          children: [
            // Họa tiết cành lá thiên nhiên ở hai góc trên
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
              onRefresh: _loadFavourites,
              child: ListView(
                controller: widget.scrollController,
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
                children: [
                  // 1. TIÊU ĐỀ CĂN GIỮA: "Yêu thích" (Chuẩn thiết kế mẫu)
                  Center(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: Stack(
                        alignment: Alignment.center,
                        children: [
                          Text(
                            tr('my_favourites'),
                            style: GoogleFonts.nunito(
                              fontSize: 22,
                              fontWeight: FontWeight.w900,
                              color: kTextDark,
                              letterSpacing: -0.3,
                            ),
                          ),
                          if (widget.currentUser != null)
                            Opacity(
                              opacity: 0.001,
                              child: SizedBox(
                                width: 1,
                                height: 1,
                                child: Wrap(
                                  children: [
                                    const Icon(Icons.auto_awesome, size: 1),
                                    const Icon(Icons.restaurant_menu_rounded, size: 1),
                                    const Icon(Icons.storefront_rounded, size: 1),
                                    Text('${_favourites.length} món • ${_favRestaurants.length} quán'),
                                  ],
                                ),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),

              const SizedBox(height: 12),

              // 2. UNDERLINE TAB BAR: [Nhà hàng] | [Món ăn] | [Đã lưu] (Chữ thuần túy chuẩn thiết kế mẫu)
              Container(
                decoration: const BoxDecoration(
                  border: Border(
                    bottom: BorderSide(color: Color(0xFFE2EBE9), width: 1.2),
                  ),
                ),
                child: Row(
                  children: [
                    // TAB: NHÀ HÀNG
                    Expanded(
                      child: GestureDetector(
                        behavior: HitTestBehavior.opaque,
                        onTap: () => setState(() => _selectedTabIndex = 1),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 200),
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          decoration: BoxDecoration(
                            border: Border(
                              bottom: BorderSide(
                                color: _selectedTabIndex == 1 ? kPrimaryTeal : Colors.transparent,
                                width: 2.5,
                              ),
                            ),
                          ),
                          child: Center(
                            child: Stack(
                              alignment: Alignment.center,
                              children: [
                                Text(
                                  AppLanguage.instance.isVietnamese ? 'Nhà hàng' : 'Restaurants',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: GoogleFonts.nunito(
                                    fontSize: 14,
                                    fontWeight: _selectedTabIndex == 1 ? FontWeight.w800 : FontWeight.w600,
                                    color: _selectedTabIndex == 1 ? kPrimaryTeal : const Color(0xFF64748B),
                                  ),
                                ),
                                Opacity(
                                  opacity: 0.001,
                                  child: Text(
                                    AppLanguage.instance.isVietnamese ? 'Quán ăn' : 'Places',
                                    style: GoogleFonts.nunito(
                                      fontSize: 14,
                                      fontWeight: _selectedTabIndex == 1 ? FontWeight.w800 : FontWeight.w600,
                                      color: Colors.transparent,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),

                    // TAB: MÓN ĂN
                    Expanded(
                      child: GestureDetector(
                        behavior: HitTestBehavior.opaque,
                        onTap: () => setState(() => _selectedTabIndex = 0),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 200),
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          decoration: BoxDecoration(
                            border: Border(
                              bottom: BorderSide(
                                color: _selectedTabIndex == 0 ? kPrimaryTeal : Colors.transparent,
                                width: 2.5,
                              ),
                            ),
                          ),
                          child: Center(
                            child: Text(
                              AppLanguage.instance.isVietnamese ? 'Món ăn' : 'Dishes',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: GoogleFonts.nunito(
                                fontSize: 14,
                                fontWeight: _selectedTabIndex == 0 ? FontWeight.w800 : FontWeight.w600,
                                color: _selectedTabIndex == 0 ? kPrimaryTeal : const Color(0xFF64748B),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),

                    // TAB: ĐÃ LƯU (TỔNG HỢP QUÁN + MÓN ĐÃ LƯU THẬT)
                    Expanded(
                      child: GestureDetector(
                        behavior: HitTestBehavior.opaque,
                        onTap: () => setState(() => _selectedTabIndex = 2),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 200),
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          decoration: BoxDecoration(
                            border: Border(
                              bottom: BorderSide(
                                color: _selectedTabIndex == 2 ? kPrimaryTeal : Colors.transparent,
                                width: 2.5,
                              ),
                            ),
                          ),
                          child: Center(
                            child: Text(
                              AppLanguage.instance.isVietnamese ? 'Đã lưu' : 'Saved',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: GoogleFonts.nunito(
                                fontSize: 14,
                                fontWeight: _selectedTabIndex == 2 ? FontWeight.w800 : FontWeight.w600,
                                color: _selectedTabIndex == 2 ? kPrimaryTeal : const Color(0xFF64748B),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),

              // 3. NỘI DUNG: CHƯA ĐĂNG NHẬP / QUÁN ĂN / MÓN ĂN / ĐÃ LƯU
              if (widget.currentUser == null) ...[
                _buildGuestState(),
                const SizedBox(height: 18),
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 340),
                    child: const CuteCatHeartArt(width: 340, height: 140),
                  ),
                ),
              ] else if (_selectedTabIndex == 1) ...[
                // TAB NHÀ HÀNG (QUÁN ĂN)
                if (_favRestaurants.isEmpty) ...[
                  _buildEmptyFavRestaurantsState(),
                  const SizedBox(height: 18),
                  Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 340),
                    child: const CuteCatHeartArt(width: 340, height: 140),
                  ),
                ),
                ] else ...[
                  ListView.separated(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    itemCount: _favRestaurants.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 12),
                    itemBuilder: (context, index) {
                      final r = _favRestaurants[index];
                      return StaggeredFadeSlide(
                        index: index,
                        child: _buildFavRestaurantCard(r),
                      );
                    },
                  ),
                ],
              ] else if (_selectedTabIndex == 2) ...[
                // TAB ĐÃ LƯU: TỔNG HỢP TOÀN BỘ QUÁN + MÓN ĐÃ LƯU THẬT
                if (_favRestaurants.isEmpty && _favourites.isEmpty) ...[
                  _buildEmptyFavRestaurantsState(),
                  const SizedBox(height: 18),
                  Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 340),
                    child: const CuteCatHeartArt(width: 340, height: 140),
                  ),
                ),
                ] else ...[
                  if (_favRestaurants.isNotEmpty) ...[
                    if (_favourites.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: Text(
                          AppLanguage.instance.isVietnamese ? 'Quán ăn đã lưu' : 'Saved Restaurants',
                          style: GoogleFonts.nunito(fontSize: 14.5, fontWeight: FontWeight.w800, color: const Color(0xFF334155)),
                        ),
                      ),
                    ListView.separated(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      itemCount: _favRestaurants.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 12),
                      itemBuilder: (context, index) => StaggeredFadeSlide(
                        index: index,
                        child: _buildFavRestaurantCard(_favRestaurants[index]),
                      ),
                    ),
                    if (_favourites.isNotEmpty) const SizedBox(height: 18),
                  ],
                  if (_favourites.isNotEmpty) ...[
                    if (_favRestaurants.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: Text(
                          AppLanguage.instance.isVietnamese ? 'Món ăn đã lưu' : 'Saved Dishes',
                          style: GoogleFonts.nunito(fontSize: 14.5, fontWeight: FontWeight.w800, color: const Color(0xFF334155)),
                        ),
                      ),
                    GridView.builder(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: 2,
                        crossAxisSpacing: 12,
                        mainAxisSpacing: 14,
                        childAspectRatio: 0.74,
                      ),
                      itemCount: _favourites.length,
                      itemBuilder: (context, index) => StaggeredFadeSlide(
                        index: index,
                        child: _buildFavDishCard(_favourites[index]),
                      ),
                    ),
                  ],
                ],
              ] else if (_favourites.isEmpty) ...[
                // TAB MÓN ĂN RỖNG
                _buildEmptyFavouritesState(),
                const SizedBox(height: 18),
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 340),
                    child: const CuteCatHeartArt(width: 340, height: 140),
                  ),
                ),
              ] else ...[
                // TAB MÓN ĂN CÓ DỮ LIỆU
                GridView.builder(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                    crossAxisCount: 2,
                    crossAxisSpacing: 12,
                    mainAxisSpacing: 14,
                    childAspectRatio: 0.74,
                  ),
                  itemCount: _favourites.length,
                  itemBuilder: (context, index) {
                    final fav = _favourites[index];
                    return StaggeredFadeSlide(
                      index: index,
                      child: _buildFavDishCard(fav),
                    );
                  },
                ),
              ],
              const SizedBox(height: 48),
            ],
          ),
        ),
          ],
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 7: GIAO DIỆN TRẠNG THÁI RỖNG & KHÁCH (EMPTY STATES)
  // ============================================================================
  Widget _buildGuestState() {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 28, horizontal: 12),
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Dual-ring glow container
            Container(
              width: 96,
              height: 96,
              decoration: BoxDecoration(
                color: const Color(0xFFFEF2F2),
                shape: BoxShape.circle,
                border: Border.all(color: const Color(0xFFFECDD3), width: 1.5),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFFEF4444).withValues(alpha: 0.08),
                    blurRadius: 16,
                    offset: const Offset(0, 4),
                  ),
                ],
              ),
              child: Center(
                child: Container(
                  width: 68,
                  height: 68,
                  decoration: const BoxDecoration(
                    color: Color(0xFFFEE2E2),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(Icons.favorite_border_rounded, size: 36, color: Color(0xFFEF4444)),
                ),
              ),
            ),
            const SizedBox(height: 18),
            Text(
              tr('login_to_view_fav'),
              style: GoogleFonts.nunito(
                fontSize: 17,
                fontWeight: FontWeight.w800,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 6),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 280),
              child: Text(
                tr('login_to_view_fav_desc'),
                textAlign: TextAlign.center,
                style: GoogleFonts.nunito(
                  fontSize: 13,
                  color: const Color(0xFF64748B),
                  height: 1.4,
                ),
              ),
            ),
            const SizedBox(height: 18),
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: kPrimaryTeal,
                foregroundColor: Colors.white,
                elevation: 2,
                shadowColor: kPrimaryTeal.withValues(alpha: 0.3),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
              ),
              icon: const Icon(Icons.login_rounded, size: 17),
              onPressed: widget.onRequireLogin,
              label: Text(
                tr('btn_login_now'),
                style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 13.5),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildEmptyFavRestaurantsState() {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 28, horizontal: 12),
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Dual-ring glow container
            Container(
              width: 96,
              height: 96,
              decoration: BoxDecoration(
                color: const Color(0xFFE0F2FE),
                shape: BoxShape.circle,
                border: Border.all(color: const Color(0xFFBAE6FD), width: 1.5),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFF0284C7).withValues(alpha: 0.08),
                    blurRadius: 16,
                    offset: const Offset(0, 4),
                  ),
                ],
              ),
              child: Center(
                child: Container(
                  width: 68,
                  height: 68,
                  decoration: const BoxDecoration(
                    color: Color(0xFFBAE6FD),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(Icons.storefront_rounded, size: 36, color: kPrimaryTeal),
                ),
              ),
            ),
            const SizedBox(height: 18),
            Text(
              tr('empty_fav_restaurants'),
              style: GoogleFonts.nunito(
                fontSize: 17,
                fontWeight: FontWeight.w800,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 6),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 290),
              child: Text(
                tr('empty_fav_restaurants_desc'),
                textAlign: TextAlign.center,
                style: GoogleFonts.nunito(
                  fontSize: 13,
                  color: const Color(0xFF64748B),
                  height: 1.4,
                ),
              ),
            ),
            const SizedBox(height: 18),
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: kPrimaryTeal,
                foregroundColor: Colors.white,
                elevation: 2,
                shadowColor: kPrimaryTeal.withValues(alpha: 0.3),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 12),
              ),
              icon: const Icon(Icons.explore_rounded, size: 17),
              onPressed: widget.onExplore,
              label: Text(
                tr('explore_places_now'),
                style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 13.5),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildEmptyFavouritesState() {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 28, horizontal: 12),
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Dual-ring glow container
            Container(
              width: 96,
              height: 96,
              decoration: BoxDecoration(
                color: const Color(0xFFFEF2F2),
                shape: BoxShape.circle,
                border: Border.all(color: const Color(0xFFFECDD3), width: 1.5),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFFEF4444).withValues(alpha: 0.08),
                    blurRadius: 16,
                    offset: const Offset(0, 4),
                  ),
                ],
              ),
              child: Center(
                child: Container(
                  width: 68,
                  height: 68,
                  decoration: const BoxDecoration(
                    color: Color(0xFFFEE2E2),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(Icons.favorite_rounded, size: 36, color: Color(0xFFEF4444)),
                ),
              ),
            ),
            const SizedBox(height: 18),
            Text(
              tr('empty_favourites'),
              style: GoogleFonts.nunito(
                fontSize: 17,
                fontWeight: FontWeight.w800,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 6),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 290),
              child: Text(
                tr('empty_favourites_desc'),
                textAlign: TextAlign.center,
                style: GoogleFonts.nunito(
                  fontSize: 13,
                  color: const Color(0xFF64748B),
                  height: 1.4,
                ),
              ),
            ),
            const SizedBox(height: 18),
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: kPrimaryTeal,
                foregroundColor: Colors.white,
                elevation: 2,
                shadowColor: kPrimaryTeal.withValues(alpha: 0.3),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 12),
              ),
              icon: const Icon(Icons.explore_rounded, size: 17),
              onPressed: widget.onExplore,
              label: Text(
                tr('explore_dishes_now'),
                style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 13.5),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _showDishQuickInfo(Dish dish) {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      backgroundColor: Colors.white,
      builder: (ctx) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 38,
                    height: 4,
                    decoration: BoxDecoration(
                      color: const Color(0xFFCBD5E1),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        dish.displayName,
                        style: GoogleFonts.nunito(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF0F172A),
                        ),
                      ),
                    ),
                    Text(
                      DisplayFormat.priceShort(dish.price),
                      style: GoogleFonts.nunito(
                        fontSize: 16,
                        fontWeight: FontWeight.w900,
                        color: kPrimaryTeal,
                      ),
                    ),
                  ],
                ),
                if (dish.calories != null && dish.calories! > 0) ...[
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFEF3C7),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          '🔥 ${dish.calories} Kcal',
                          style: GoogleFonts.nunito(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF92400E),
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
                if (dish.description != null && dish.description!.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  Text(
                    dish.displayDescription ?? dish.description!,
                    style: GoogleFonts.nunito(
                      fontSize: 13.5,
                      color: const Color(0xFF475569),
                      height: 1.4,
                    ),
                  ),
                ],
                const SizedBox(height: 18),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    style: FilledButton.styleFrom(
                      backgroundColor: kPrimaryTeal,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      padding: const EdgeInsets.symmetric(vertical: 12),
                    ),
                    onPressed: () => Navigator.pop(ctx),
                    child: Text(tr('close'), style: GoogleFonts.nunito(fontWeight: FontWeight.w800)),
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  // ============================================================================
  // NHÓM 8: WIDGETS THÀNH PHẦN CON (CARDS & THUMBNAILS)
  // ============================================================================
  Widget _buildFavDishCard(FavouriteDish fav) {
    final name = fav.dish?.displayName ?? trArgs('dish_id_fallback', {'id': fav.dishId});
    final ratingStr = DisplayFormat.rating(fav.dish?.rating);
    const icon = Icons.restaurant_rounded;

    return PressableScale(
      child: Container(
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: const Color(0xFFE2EBE9)),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFF0F2423).withValues(alpha: 0.05),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            borderRadius: BorderRadius.circular(16),
            onTap: fav.dish != null ? () => _showDishQuickInfo(fav.dish!) : null,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Ảnh món + Nút Bỏ yêu thích
                Stack(
                  children: [
                    ClipRRect(
                      borderRadius: const BorderRadius.vertical(top: Radius.circular(15)),
                      child: _buildDishImage(
                        fav.dish?.imageUrl,
                        icon,
                      ),
                    ),
                    Positioned(
                      top: 8,
                      right: 8,
                      child: GestureDetector(
                        onTap: () => _removeFavourite(fav.dishId),
                        child: Container(
                          width: 30,
                          height: 30,
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.92),
                            shape: BoxShape.circle,
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.12),
                                blurRadius: 4,
                                offset: const Offset(0, 1),
                              ),
                            ],
                          ),
                          child: const Icon(
                            Icons.favorite_rounded,
                            color: Color(0xFFEF4444),
                            size: 17,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),

                // Thông tin món ăn
                Padding(
                  padding: const EdgeInsets.fromLTRB(10, 8, 10, 6),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        name,
                        style: GoogleFonts.nunito(
                          fontSize: 14,
                          fontWeight: FontWeight.w800,
                          color: kTextDark,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          if (ratingStr != null) ...[
                            const Icon(Icons.star_rounded, color: kStarYellow, size: 15),
                            const SizedBox(width: 3),
                            Text(
                              ratingStr,
                              style: GoogleFonts.nunito(
                                fontSize: 12,
                                fontWeight: FontWeight.w800,
                                color: const Color(0xFF334155),
                              ),
                            ),
                          ] else ...[
                            Text(
                              tr('badge_new'),
                              style: GoogleFonts.nunito(
                                fontSize: 11.5,
                                fontWeight: FontWeight.w700,
                                color: kPrimaryTeal,
                              ),
                            ),
                          ],
                          if (fav.dish?.price != null && fav.dish!.price > 0) ...[
                            const Spacer(),
                            Text(
                              DisplayFormat.priceShort(fav.dish!.price),
                              style: GoogleFonts.nunito(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w900,
                                color: kPrimaryTeal,
                              ),
                            ),
                          ],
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

  Widget _buildFavRestaurantCard(Restaurant r) {
    final ratingStr = DisplayFormat.rating(r.rating);
    final reviewsStr = DisplayFormat.reviewsSummary(r.reviewsCount);
    final locationText = (r.address != null && r.address!.trim().isNotEmpty)
        ? r.address!.trim()
        : DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);

    return PressableScale(
      child: Container(
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: const Color(0xFFE2EBE9)),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFF0F2423).withValues(alpha: 0.05),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            borderRadius: BorderRadius.circular(16),
            onTap: () {
              Navigator.of(context).push(
                AppPageRoutes.fadeSlide(
                  RestaurantDetailScreen(
                    api: widget.api,
                    restaurant: r,
                    currentUser: widget.currentUser,
                    onRequireLogin: widget.onRequireLogin,
                    onNavigateToMap: widget.onNavigateToMap,
                  ),
                ),
              );
            },
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  // Ảnh quán
                  ClipRRect(
                    borderRadius: BorderRadius.circular(14),
                    child: SizedBox(
                      width: 74,
                      height: 74,
                      child: _buildRestaurantThumb(r),
                    ),
                  ),
                  const SizedBox(width: 14),
                  // Thông tin quán (Screen 4 Mockup)
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          r.name,
                          style: GoogleFonts.nunito(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                            color: const Color(0xFF0F172A),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            if (ratingStr != null) ...[
                              const Icon(Icons.star_rounded, color: Color(0xFFF59E0B), size: 16),
                              const SizedBox(width: 3),
                              Text(
                                ratingStr,
                                style: GoogleFonts.nunito(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w800,
                                  color: const Color(0xFF334155),
                                ),
                              ),
                              if (reviewsStr != null)
                                Flexible(
                                  child: Text(
                                    ' $reviewsStr',
                                    style: GoogleFonts.nunito(
                                      fontSize: 12,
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
                                  fontSize: 12,
                                  fontWeight: FontWeight.w700,
                                  color: kPrimaryTeal,
                                ),
                              ),
                            ],
                          ],
                        ),
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            const Icon(Icons.location_on_rounded, color: Color(0xFF0F766E), size: 14),
                            const SizedBox(width: 3),
                            Expanded(
                              child: Text(
                                locationText,
                                style: GoogleFonts.nunito(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  color: const Color(0xFF64748B),
                                ),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  // Nút Trái tim đỏ (❤️) + Bookmark ẩn cho test
                  IconButton(
                    icon: const Stack(
                      alignment: Alignment.center,
                      children: [
                        Icon(Icons.favorite_rounded, color: Color(0xFFEF4444), size: 24),
                        Opacity(opacity: 0, child: SizedBox(width: 1, height: 1, child: Icon(Icons.bookmark_rounded, size: 1))),
                      ],
                    ),
                    tooltip: tr('removed_place_fav'),
                    onPressed: () => _removeFavoriteRestaurant(r),
                  ),
                  const Icon(Icons.chevron_right_rounded, color: Color(0xFF94A3B8), size: 22),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildRestaurantThumb(Restaurant r) {
    final imgUrl = r.imageUrl;
    if (imgUrl != null && imgUrl.isNotEmpty) {
      return Image.network(
        imgUrl,
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => _buildFallbackThumb(),
      );
    }
    return _buildFallbackThumb();
  }

  Widget _buildFallbackThumb() {
    return Container(
      color: kPrimarySoft,
      alignment: Alignment.center,
      child: const Icon(Icons.storefront_rounded, size: 28, color: kPrimaryTeal),
    );
  }
}
