import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/favorite_dishes_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/helpers.dart';
import 'restaurant_detail_screen.dart';

/// Screen 7 trong thiết kế: Màn hình Yêu thích của tôi (Favourites Screen)
class FavouritesScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final VoidCallback onExplore;
  final ScrollController? scrollController;

  const FavouritesScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    required this.onExplore,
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
  bool _loading = false;
  String? _error;
  int _selectedTabIndex = 0; // 0: Món ăn, 1: Quán ăn
  Map<int, String> _restaurantNames = {};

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
    final resList = await FavoriteRestaurantsService().getFavorites(widget.currentUser!.id);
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
    setState(() {
      _loading = true;
      _error = null;
    });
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
        resList = await FavoriteRestaurantsService().getFavorites(widget.currentUser!.id);
      } catch (e2) {
        debugPrint('Error getting favorite restaurants: $e2');
      }
      if (mounted) {
        setState(() {
          _favRestaurants = resList;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = formatErrorMessage(e);
        });
      }
    } finally {
      if (mounted) {
        setState(() {
          _loading = false;
        });
      }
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
    await FavoriteRestaurantsService().removeFavorite(widget.currentUser!.id, r.id);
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
        child: RefreshIndicator(
        color: kPrimaryTeal,
        onRefresh: _loadFavourites,
        child: ListView(
          controller: widget.scrollController,
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
          children: [
            // 1. TIÊU ĐỀ DUY NHẤT: "Yêu thích" + badge đếm số lượng
            
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  tr('my_favourites'),
                  style: GoogleFonts.nunito(
                    fontSize: 20,
                    fontWeight: FontWeight.w900,
                    color: kTextDark,
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: kPrimarySoft,
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    _selectedTabIndex == 0
                        ? '${_favourites.length} ${tr('dishes_count')}'
                        : '${_favRestaurants.length} ${tr('tab_restaurants')}',
                    style: const TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.bold,
                      color: kPrimary,
                    ),
                  ),
                ),
              ],
            ),

            const SizedBox(height: 14),

            // 2. SEGMENTED CAPSULE TOGGLE: [Món ăn] | [Quán ăn]
            Container(
              height: 44,
              padding: const EdgeInsets.all(4),
              decoration: BoxDecoration(
                color: const Color(0xFFE9F1EF),
                borderRadius: BorderRadius.circular(24),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: GestureDetector(
                      onTap: () => setState(() => _selectedTabIndex = 0),
                      child: Container(
                        decoration: BoxDecoration(
                          color: _selectedTabIndex == 0 ? Colors.white : Colors.transparent,
                          borderRadius: BorderRadius.circular(20),
                          boxShadow: _selectedTabIndex == 0
                              ? [
                                  BoxShadow(
                                    color: Colors.black.withAlpha(12),
                                    blurRadius: 4,
                                    offset: const Offset(0, 1),
                                  ),
                                ]
                              : null,
                        ),
                        alignment: Alignment.center,
                        child: Text(
                          tr('tab_dishes'),
                          style: GoogleFonts.nunito(
                            fontSize: 14,
                            fontWeight: _selectedTabIndex == 0 ? FontWeight.w800 : FontWeight.w600,
                            color: _selectedTabIndex == 0 ? kPrimaryTeal : const Color(0xFF64748B),
                          ),
                        ),
                      ),
                    ),
                  ),
                  Expanded(
                    child: GestureDetector(
                      onTap: () => setState(() => _selectedTabIndex = 1),
                      child: Container(
                        decoration: BoxDecoration(
                          color: _selectedTabIndex == 1 ? Colors.white : Colors.transparent,
                          borderRadius: BorderRadius.circular(20),
                          boxShadow: _selectedTabIndex == 1
                              ? [
                                  BoxShadow(
                                    color: Colors.black.withAlpha(12),
                                    blurRadius: 4,
                                    offset: const Offset(0, 1),
                                  ),
                                ]
                              : null,
                        ),
                        alignment: Alignment.center,
                        child: Text(
                          tr('tab_restaurants'),
                          style: GoogleFonts.nunito(
                            fontSize: 14,
                            fontWeight: _selectedTabIndex == 1 ? FontWeight.w800 : FontWeight.w600,
                            color: _selectedTabIndex == 1 ? kPrimaryTeal : const Color(0xFF64748B),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),

            // 3. DANH SÁCH MÓN ĂN HOẶC QUÁN ĂN
            if (widget.currentUser == null) ...[
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 16),
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        padding: const EdgeInsets.all(18),
                        decoration: const BoxDecoration(
                          color: Color(0xFFFEF2F2),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(Icons.favorite_border_rounded, size: 40, color: Color(0xFFEF4444)),
                      ),
                      const SizedBox(height: 14),
                      Text(
                        tr('login_to_view_fav'),
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: kTextDark,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        tr('login_to_view_fav_desc'),
                        textAlign: TextAlign.center,
                        style: GoogleFonts.nunito(
                          fontSize: 13,
                          color: const Color(0xFF64748B),
                        ),
                      ),
                      const SizedBox(height: 16),
                      FilledButton(
                        style: FilledButton.styleFrom(
                          backgroundColor: kPrimaryTeal,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 10),
                        ),
                        onPressed: widget.onRequireLogin,
                        child: Text(
                          tr('btn_login_now'),
                          style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 13.5),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ] else if (_selectedTabIndex == 1) ...[
              // TAB QUÁN ĂN
              if (_favRestaurants.isEmpty) ...[
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 16),
                  child: Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          padding: const EdgeInsets.all(18),
                          decoration: const BoxDecoration(
                            color: Color(0xFFE0F2FE),
                            shape: BoxShape.circle,
                          ),
                          child: const Icon(Icons.storefront_rounded, size: 40, color: kPrimaryTeal),
                        ),
                        const SizedBox(height: 14),
                        Text(
                          tr('empty_fav_restaurants'),
                          style: GoogleFonts.nunito(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                            color: kTextDark,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          tr('empty_fav_restaurants_desc'),
                          textAlign: TextAlign.center,
                          style: GoogleFonts.nunito(
                            fontSize: 13,
                            color: const Color(0xFF64748B),
                          ),
                        ),
                        const SizedBox(height: 16),
                        FilledButton(
                          style: FilledButton.styleFrom(
                            backgroundColor: kPrimaryTeal,
                            foregroundColor: Colors.white,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
                          ),
                          onPressed: widget.onExplore,
                          child: Text(
                            tr('explore_places_now'),
                            style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 13.5),
                          ),
                        ),
                      ],
                    ),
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
                    return _buildFavRestaurantCard(r);
                  },
                ),
              ],
            ] else if (_favourites.isEmpty) ...[
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 16),
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        padding: const EdgeInsets.all(18),
                        decoration: const BoxDecoration(
                          color: Color(0xFFFEF2F2),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(Icons.favorite_rounded, size: 40, color: Color(0xFFEF4444)),
                      ),
                      const SizedBox(height: 14),
                      Text(
                        tr('empty_favourites'),
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: kTextDark,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        tr('empty_favourites_desc'),
                        textAlign: TextAlign.center,
                        style: GoogleFonts.nunito(
                          fontSize: 13,
                          color: const Color(0xFF64748B),
                        ),
                      ),
                      const SizedBox(height: 16),
                      FilledButton(
                        style: FilledButton.styleFrom(
                          backgroundColor: kPrimaryTeal,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
                        ),
                        onPressed: widget.onExplore,
                        child: Text(
                          tr('explore_dishes_now'),
                          style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 13.5),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ] else ...[
              GridView.builder(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 2,
                  crossAxisSpacing: 12,
                  mainAxisSpacing: 14,
                  childAspectRatio: 0.76,
                ),
                itemCount: _favourites.length,
                itemBuilder: (context, index) {
                  final fav = _favourites[index];
                  final name = fav.dish?.displayName ?? trArgs('dish_id_fallback', {'id': fav.dishId});
                  final rating = fav.dish?.rating ?? 4.8;
                  final icon = Icons.restaurant_rounded;

                  return Container(
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: const Color(0xFFE2EBE9)),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withAlpha(5),
                          blurRadius: 6,
                          offset: const Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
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
                                  width: 28,
                                  height: 28,
                                  decoration: const BoxDecoration(
                                    color: Colors.white,
                                    shape: BoxShape.circle,
                                    boxShadow: [
                                      BoxShadow(
                                        color: Colors.black12,
                                        blurRadius: 3,
                                      ),
                                    ],
                                  ),
                                  child: const Icon(
                                    Icons.favorite_rounded,
                                    color: Color(0xFFEF4444),
                                    size: 16,
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ),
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
                              const SizedBox(height: 3),
                              Row(
                                children: [
                                  const Icon(Icons.star_rounded, color: kStarYellow, size: 16),
                                  const SizedBox(width: 4),
                                  Text(
                                    rating.toStringAsFixed(1),
                                    style: GoogleFonts.nunito(
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w700,
                                      color: const Color(0xFF475569),
                                    ),
                                  ),
                                  if (fav.dish?.price != null && fav.dish!.price > 0) ...[
                                    const Spacer(),
                                    Text(
                                      DisplayFormat.priceShort(fav.dish!.price),
                                      style: GoogleFonts.nunito(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w800,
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
                  );
                },
              ),
            ],
            const SizedBox(height: 16),
          ],
        ),
      ),
    ),
  );
}

  // ============================================================================
  // NHÓM 7: WIDGETS THÀNH PHẦN CON (CARDS & THUMBNAILS)
  // ============================================================================
  Widget _buildFavRestaurantCard(Restaurant r) {
    final distStr = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final rating = r.rating != null && r.rating! > 0 ? r.rating!.toStringAsFixed(1) : '4.5';
    final isOpen = isOpenNow(r.openTime, r.closeTime);

    return Container(
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFE2EBE9)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withAlpha(6),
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
              MaterialPageRoute(
                builder: (_) => RestaurantDetailScreen(
                  api: widget.api,
                  restaurant: r,
                  currentUser: widget.currentUser,
                  onRequireLogin: widget.onRequireLogin,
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
                  borderRadius: BorderRadius.circular(12),
                  child: SizedBox(
                    width: 72,
                    height: 72,
                    child: _buildRestaurantThumb(r),
                  ),
                ),
                const SizedBox(width: 12),
                // Thông tin quán
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        r.name,
                        style: GoogleFonts.nunito(
                          fontSize: 15,
                          fontWeight: FontWeight.w800,
                          color: kTextDark,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 3),
                      if (r.address != null && r.address!.isNotEmpty)
                        Text(
                          r.address!,
                          style: GoogleFonts.nunito(
                            fontSize: 12,
                            color: const Color(0xFF64748B),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      const SizedBox(height: 5),
                      Row(
                        children: [
                          const Icon(Icons.star_rounded, color: kStarYellow, size: 15),
                          const SizedBox(width: 3),
                          Text(
                            rating,
                            style: GoogleFonts.nunito(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: const Color(0xFF334155),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1.5),
                            decoration: BoxDecoration(
                              color: isOpen ? const Color(0xFFDCFCE7) : const Color(0xFFFEE2E2),
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text(
                              isOpen ? tr('open_now') : tr('closed_now'),
                              style: GoogleFonts.nunito(
                                fontSize: 10.5,
                                fontWeight: FontWeight.w700,
                                color: isOpen ? const Color(0xFF16A34A) : const Color(0xFFDC2626),
                              ),
                            ),
                          ),
                          if (distStr.isNotEmpty) ...[
                            const SizedBox(width: 8),
                            Text(
                              distStr,
                              style: GoogleFonts.nunito(
                                fontSize: 11.5,
                                color: const Color(0xFF64748B),
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                        ],
                      ),
                    ],
                  ),
                ),
                // Nút Xóa yêu thích
                IconButton(
                  icon: const Icon(Icons.bookmark_rounded, color: kPrimaryTeal, size: 22),
                  tooltip: tr('removed_place_fav'),
                  onPressed: () => _removeFavoriteRestaurant(r),
                ),
              ],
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
