import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../screens/restaurant_detail_screen.dart';
import '../services/api_service.dart';
import '../services/favorite_dishes_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/offline_viewed_cache_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import 'app_animations.dart';
import 'editorial/editorial_empty_state.dart';
import 'editorial/editorial_image.dart';
import 'editorial/editorial_magazine_card.dart';
import 'editorial/editorial_surface.dart';

/// Offline fallback screen displayed inside `MainShell` when the device cannot reach the server.
///
/// Gives users read-only access to cached favorite restaurants/dishes (logged-in users)
/// and recently viewed restaurants (both logged-in users and guests), along with a retry action.
class OfflineContentView extends StatefulWidget {
  final int tabIndex;
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final bool retrying;
  final VoidCallback onRetry;
  final VoidCallback? onRequireLogin;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;

  const OfflineContentView({
    super.key,
    this.tabIndex = 0,
    required this.api,
    required this.currentUser,
    required this.retrying,
    required this.onRetry,
    this.onRequireLogin,
    this.onNavigateToMap,
  });

  @override
  State<OfflineContentView> createState() => _OfflineContentViewState();
}

class _OfflineContentViewState extends State<OfflineContentView> {
  final TextEditingController _exploreQueryController = TextEditingController();
  String _exploreQuery = '';
  List<Restaurant> _favRestaurants = const [];
  List<FavouriteDish> _favDishes = const [];
  List<Restaurant> _recentRestaurants = const [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    FavoriteRestaurantsService().addListener(_onLocalCacheChanged);
    FavoriteDishesService().addListener(_onLocalCacheChanged);
    OfflineViewedCacheService.instance.addListener(_onLocalCacheChanged);
    _loadCachedData();
  }

  @override
  void didUpdateWidget(covariant OfflineContentView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.currentUser?.id != widget.currentUser?.id) {
      _loadCachedData();
    }
  }

  @override
  void dispose() {
    _exploreQueryController.dispose();
    FavoriteRestaurantsService().removeListener(_onLocalCacheChanged);
    FavoriteDishesService().removeListener(_onLocalCacheChanged);
    OfflineViewedCacheService.instance.removeListener(_onLocalCacheChanged);
    super.dispose();
  }

  void _onLocalCacheChanged() {
    if (mounted) {
      _loadCachedData();
    }
  }

  /// Loads cached favorites (without hitting the network) and recently viewed places.
  Future<void> _loadCachedData() async {
    final user = widget.currentUser;
    try {
      final recent = await OfflineViewedCacheService.instance.getRecentRestaurants(
        userId: user?.id,
      );
      List<Restaurant> favRests = const [];
      List<FavouriteDish> favDishes = const [];
      if (user != null) {
        favRests = await FavoriteRestaurantsService().getFavorites(user.id);
        favDishes = await FavoriteDishesService().getFavorites(user.id);
      }
      if (!mounted) return;
      setState(() {
        _recentRestaurants = recent;
        _favRestaurants = favRests;
        _favDishes = favDishes;
        _loading = false;
      });
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _openRestaurantDetail(Restaurant restaurant) {
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        RestaurantDetailScreen(
          api: widget.api,
          restaurant: restaurant,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
          onNavigateToMap: widget.onNavigateToMap,
        ),
      ),
    );
  }

  Future<void> _openRestaurantById(int restaurantId) async {
    for (final r in _favRestaurants) {
      if (r.id == restaurantId) {
        _openRestaurantDetail(r);
        return;
      }
    }
    final cached = await OfflineViewedCacheService.instance.getRestaurant(
      restaurantId,
      userId: widget.currentUser?.id,
    );
    if (!mounted) return;
    if (cached != null) {
      _openRestaurantDetail(cached);
      return;
    }
    final isVi = AppLanguage.instance.isVietnamese;
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text(
            isVi
                ? 'Chưa lưu thông tin quán này để xem ngoại tuyến.'
                : 'This restaurant has not been cached for offline viewing.',
          ),
          duration: const Duration(seconds: 2),
        ),
      );
  }

  void _showDishDetailSheet(Dish dish) {
    final isVi = AppLanguage.instance.isVietnamese;
    final priceText = dish.price > 0 ? DisplayFormat.priceShort(dish.price) : '';
    final kcalText = DisplayFormat.caloriesDisplay(dish.calories);
    final macro = dish.macroEstimate;

    showEditorialSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return SafeArea(
          child: EditorialSheetEntrance(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(20, 14, 20, 20),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Center(
                    child: Container(
                      width: 40,
                      height: 4,
                      decoration: BoxDecoration(
                        color: const Color(0xFFE2E8F0),
                        borderRadius: BorderRadius.circular(2),
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(16),
                    child: AspectRatio(
                      aspectRatio: 16 / 9,
                      child: EditorialImage(
                        imageUrl: dish.imageUrl,
                        fallbackIcon: Icons.ramen_dining_outlined,
                        semanticLabel: dish.displayName,
                      ),
                    ),
                  ),
                  const SizedBox(height: 14),
                  Text(
                    dish.displayName,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      if (priceText.isNotEmpty)
                        Text(
                          priceText,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: kPrimary,
                          ),
                        ),
                      if (priceText.isNotEmpty && kcalText != null)
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 8),
                          child: Text('•', style: TextStyle(color: kTextSecondary)),
                        ),
                      if (kcalText != null) ...[
                        const Icon(Icons.local_fire_department_rounded, size: 15, color: Color(0xFFEF4444)),
                        const SizedBox(width: 3),
                        Text(
                          kcalText,
                          style: const TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                            color: kTextSecondary,
                          ),
                        ),
                      ],
                    ],
                  ),
                  if (macro != null) ...[
                    const SizedBox(height: 10),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      decoration: BoxDecoration(
                        color: kSurfaceMuted,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceAround,
                        children: [
                          Text(
                            '${isVi ? 'Tinh bột' : 'Carbs'}: ${macro.carbsG}g',
                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: kMacroCarbs),
                          ),
                          Text(
                            '${isVi ? 'Đạm' : 'Protein'}: ${macro.proteinG}g',
                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: kMacroProtein),
                          ),
                          Text(
                            '${isVi ? 'Béo' : 'Fat'}: ${macro.fatG}g',
                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: kMacroFat),
                          ),
                        ],
                      ),
                    ),
                  ],
                  if (dish.description != null && dish.description!.trim().isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Text(
                      dish.description!.trim(),
                      style: const TextStyle(fontSize: 14, color: kTextSecondary, height: 1.4),
                    ),
                  ],
                  const SizedBox(height: 18),
                  SizedBox(
                    width: double.infinity,
                    child: ElevatedButton.icon(
                      onPressed: () {
                        Navigator.of(ctx).pop();
                        _openRestaurantById(dish.restaurantId);
                      },
                      icon: const Icon(Icons.storefront_rounded, size: 18),
                      label: Text(
                        isVi ? 'Xem quán bán món này' : 'View restaurant',
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: kBtnPrimaryBg,
                        foregroundColor: kBtnPrimaryFg,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                        padding: const EdgeInsets.symmetric(vertical: 12),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  String _bannerLabel(bool isVi) {
    switch (widget.tabIndex) {
      case 1:
        return isVi
            ? 'Ngoại tuyến · Tìm trong quán đã lưu'
            : 'Offline · Search cached places';
      case 2:
        return isVi
            ? 'Ngoại tuyến · Bản đồ cần kết nối mạng'
            : 'Offline · Map requires internet';
      case 3:
        return isVi
            ? 'Ngoại tuyến · Dữ liệu lưu cục bộ'
            : 'Offline · Local cached data';
      default:
        return isVi
            ? 'Ngoại tuyến · Hiển thị quán đã xem'
            : 'Offline · Showing recently viewed';
    }
  }

  Widget _buildTabBody(bool isVi) {
    switch (widget.tabIndex) {
      case 1:
        return _buildExploreOfflineTab(isVi);
      case 2:
        return _buildMapOfflineTab(isVi);
      case 3:
        return _buildAccountOfflineTab(isVi);
      default:
        return _buildRecentTab(isVi);
    }
  }

  List<Restaurant> _allCachedRestaurants() {
    final seen = <int>{};
    final result = <Restaurant>[];
    for (final r in [..._favRestaurants, ..._recentRestaurants]) {
      if (seen.add(r.id)) result.add(r);
    }
    return result;
  }

  Widget _buildExploreOfflineTab(bool isVi) {
    final all = _allCachedRestaurants();
    final q = _exploreQuery.trim().toLowerCase();
    final filtered = q.isEmpty
        ? all
        : all.where((r) {
            final name = r.displayName.toLowerCase();
            final addr = (r.displayAddress ?? '').toLowerCase();
            return name.contains(q) || addr.contains(q);
          }).toList();

    return Column(
      key: const ValueKey('offline_tab_explore_view'),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
          child: TextField(
            controller: _exploreQueryController,
            onChanged: (v) => setState(() => _exploreQuery = v),
            decoration: InputDecoration(
              hintText: isVi ? 'Tìm trong quán đã lưu...' : 'Search cached places...',
              prefixIcon: const Icon(Icons.search_rounded, size: 20, color: kTextSecondary),
              suffixIcon: _exploreQuery.isNotEmpty
                  ? IconButton(
                      icon: const Icon(Icons.close_rounded, size: 18),
                      onPressed: () {
                        _exploreQueryController.clear();
                        setState(() => _exploreQuery = '');
                      },
                    )
                  : null,
              filled: true,
              fillColor: Colors.white,
              contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(14),
                borderSide: const BorderSide(color: kBorderColor),
              ),
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(14),
                borderSide: const BorderSide(color: kBorderColor),
              ),
            ),
          ),
        ),
        Expanded(
          child: filtered.isEmpty
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: EditorialEmptyState(
                      icon: Icons.explore_off_rounded,
                      title: all.isEmpty
                          ? (isVi ? 'Chưa có dữ liệu khám phá ngoại tuyến' : 'No cached places to explore')
                          : (isVi ? 'Không tìm thấy quán phù hợp' : 'No matching cached places'),
                      subtitle: all.isEmpty
                          ? (isVi
                              ? 'Các quán bạn mở xem hoặc yêu thích khi có mạng sẽ hiển thị để tìm nhanh tại đây.'
                              : 'Places you view or favourite online will appear here.')
                          : (isVi ? 'Thử từ khóa khác ngắn gọn hơn.' : 'Try a different keyword.'),
                    ),
                  ),
                )
              : ListView.separated(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
                  itemCount: filtered.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 10),
                  itemBuilder: (_, index) => _buildRestaurantCard(filtered[index]),
                ),
        ),
      ],
    );
  }

  Widget _buildMapOfflineTab(bool isVi) {
    final all = _allCachedRestaurants();
    return ListView(
      key: const ValueKey('offline_tab_map_view'),
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
      children: [
        EditorialSurface(
          borderRadius: 16,
          padding: const EdgeInsets.all(18),
          child: Column(
            children: [
              const Icon(Icons.map_outlined, size: 42, color: kPrimary),
              const SizedBox(height: 10),
              Text(
                isVi ? 'Bản đồ cần kết nối mạng' : 'Map requires internet',
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: kTextDark),
              ),
              const SizedBox(height: 6),
              Text(
                isVi
                    ? 'Không thể tải bản đồ và chỉ đường khi ngoại tuyến. Bạn vẫn có thể xem địa chỉ các quán đã lưu bên dưới.'
                    : 'Map tiles and routing are unavailable offline. Saved restaurant addresses are listed below.',
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 13, color: kTextSecondary, height: 1.4),
              ),
            ],
          ),
        ),
        if (all.isNotEmpty) ...[
          const SizedBox(height: 18),
          EditorialSectionHeader(title: isVi ? 'Địa chỉ quán đã lưu' : 'Saved Addresses'),
          const SizedBox(height: 10),
          for (int i = 0; i < all.length; i++) ...[
            _buildRestaurantCard(all[i]),
            if (i < all.length - 1) const SizedBox(height: 10),
          ],
        ],
      ],
    );
  }

  Widget _buildAccountOfflineTab(bool isVi) {
    final user = widget.currentUser;
    return Column(
      key: const ValueKey('offline_tab_account_view'),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 6, 16, 4),
          child: EditorialSurface(
            borderRadius: 16,
            padding: const EdgeInsets.all(14),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 22,
                  backgroundColor: kAmberSoftBg,
                  child: Icon(
                    user != null ? Icons.person_rounded : Icons.person_outline_rounded,
                    color: kPrimaryDark,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        user != null
                            ? ((user.fullName?.trim().isNotEmpty ?? false)
                                ? user.fullName!.trim()
                                : user.email)
                            : (isVi ? 'Khách vãng lai (ngoại tuyến)' : 'Guest mode (offline)'),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: kTextDark),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        user != null
                            ? user.email
                            : (isVi ? 'Kết nối mạng để đăng nhập & đồng bộ' : 'Connect to sign in & sync'),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 12, color: kTextSecondary),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        Expanded(child: _buildFavouritesTab(isVi)),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    return SafeArea(
      child: Column(
        key: const ValueKey('main_offline_required'),
        children: [
          // Slim 1-line offline status bar (YouTube/Spotify style) with inline Retry.
          Container(
            width: double.infinity,
            margin: const EdgeInsets.fromLTRB(16, 10, 16, 8),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
            decoration: BoxDecoration(
              color: const Color(0xFF18181B),
              borderRadius: BorderRadius.circular(12),
            ),
            child: Row(
              children: [
                const Icon(Icons.wifi_off_rounded, size: 16, color: Colors.white70),
                const SizedBox(width: 9),
                Expanded(
                  child: Text(
                    _bannerLabel(isVi),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w500,
                      color: Colors.white,
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                GestureDetector(
                  key: const ValueKey('offline_retry_btn'),
                  behavior: HitTestBehavior.opaque,
                  onTap: widget.retrying ? null : widget.onRetry,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
                    child: widget.retrying
                        ? Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const SizedBox(
                                width: 13,
                                height: 13,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: kAmberGold,
                                ),
                              ),
                              const SizedBox(width: 6),
                              Text(
                                isVi ? 'Đang thử...' : 'Retrying...',
                                style: const TextStyle(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w600,
                                  color: kAmberGold,
                                ),
                              ),
                            ],
                          )
                        : Text(
                            isVi ? 'Thử lại' : 'Retry',
                            style: const TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w700,
                              color: kAmberGold,
                            ),
                          ),
                  ),
                ),
              ],
            ),
          ),

          // Tab-specific offline body
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator(color: kPrimary))
                : _buildTabBody(isVi),
          ),
        ],
      ),
    );
  }

  Widget _buildFavouritesTab(bool isVi) {
    if (widget.currentUser == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: EditorialEmptyState(
            icon: Icons.favorite_border_rounded,
            title: isVi ? 'Chưa đăng nhập tài khoản' : 'Not signed in',
            subtitle: isVi
                ? 'Hãy kết nối mạng và đăng nhập để đồng bộ quán & món yêu thích.'
                : 'Connect to the internet and sign in to sync your favourites.',
          ),
        ),
      );
    }

    if (_favRestaurants.isEmpty && _favDishes.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: EditorialEmptyState(
            icon: Icons.bookmark_border_rounded,
            title: isVi ? 'Chưa có mục yêu thích nào được lưu' : 'No cached favourites yet',
            subtitle: isVi
                ? 'Các quán và món ăn bạn thích khi có mạng sẽ tự động hiện tại đây.'
                : 'Places and dishes you favourite online will appear here offline.',
          ),
        ),
      );
    }

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 28),
      children: [
        if (_favRestaurants.isNotEmpty) ...[
          EditorialSectionHeader(title: isVi ? 'Quán ăn đã lưu' : 'Saved Restaurants'),
          const SizedBox(height: 10),
          for (int i = 0; i < _favRestaurants.length; i++) ...[
            _buildRestaurantCard(_favRestaurants[i]),
            if (i < _favRestaurants.length - 1) const SizedBox(height: 10),
          ],
          if (_favDishes.isNotEmpty) const SizedBox(height: 22),
        ],
        if (_favDishes.isNotEmpty) ...[
          EditorialSectionHeader(title: isVi ? 'Món ăn đã lưu' : 'Saved Dishes'),
          const SizedBox(height: 10),
          _buildFavDishGrid(),
        ],
      ],
    );
  }

  Widget _buildRecentTab(bool isVi) {
    if (_recentRestaurants.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: EditorialEmptyState(
            icon: Icons.history_rounded,
            title: isVi ? 'Chưa có quán ăn đã xem' : 'No recently viewed places',
            subtitle: isVi
                ? 'Khi có mạng, các quán bạn mở xem sẽ được lưu để xem lại ngoại tuyến.'
                : 'Restaurants you open online are saved here for offline viewing.',
          ),
        ),
      );
    }

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 28),
      children: [
        EditorialSectionHeader(title: isVi ? 'Quán đã xem gần đây' : 'Recently Viewed'),
        const SizedBox(height: 10),
        for (int i = 0; i < _recentRestaurants.length; i++) ...[
          _buildRestaurantCard(_recentRestaurants[i]),
          if (i < _recentRestaurants.length - 1) const SizedBox(height: 10),
        ],
      ],
    );
  }

  Widget _buildRestaurantCard(Restaurant r) {
    final ratingVal = DisplayFormat.rating(r.rating);
    final reviewsVal = DisplayFormat.reviewsSummary(r.reviewsCount);
    final address = r.displayAddress?.trim() ?? '';

    return PressableScale(
      scale: 0.985,
      child: EditorialSurface(
        borderRadius: 16,
        padding: const EdgeInsets.all(12),
        onTap: () => _openRestaurantDetail(r),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            EditorialImage(
              imageUrl: r.storeImageUrl,
              width: 78,
              height: 78,
              borderRadius: BorderRadius.circular(12),
              fallbackIcon: Icons.storefront_outlined,
              semanticLabel: r.displayName,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    r.displayName,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                      height: 1.25,
                    ),
                  ),
                  if (ratingVal != null) ...[
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        const Icon(Icons.star_rounded, size: 15, color: kAmberGold),
                        const SizedBox(width: 3),
                        Text(
                          ratingVal,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                        ),
                        if (reviewsVal != null) ...[
                          const SizedBox(width: 4),
                          Text(
                            reviewsVal,
                            style: const TextStyle(fontSize: 12, color: kTextSecondary),
                          ),
                        ],
                      ],
                    ),
                  ],
                  if (address.isNotEmpty) ...[
                    const SizedBox(height: 4),
                    Text(
                      address,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 12, color: kTextSecondary),
                    ),
                  ],
                ],
              ),
            ),
            const Icon(Icons.chevron_right_rounded, color: kTextMuted),
          ],
        ),
      ),
    );
  }

  Widget _buildFavDishGrid() {
    final cardsData = [
      for (final fav in _favDishes)
        MagazineCardData(
          title: fav.dish?.displayName ?? '#${fav.dishId}',
          imageUrl: fav.dish?.imageUrl,
          fallbackIcon: Icons.ramen_dining_outlined,
          semanticLabel: fav.dish?.displayName ?? 'Dish',
          priceText: fav.dish != null && fav.dish!.price > 0
              ? DisplayFormat.priceShort(fav.dish!.price)
              : null,
          isBestSeller: fav.dish?.bestSeller ?? false,
        ),
    ];

    return LayoutBuilder(
      builder: (context, constraints) {
        final tileWidth = ((constraints.maxWidth - 12) / 2).clamp(120.0, 400.0);
        final extent = EditorialMagazineCard.heightFor(
          context,
          MagazineCardVariant.favouriteGrid,
          tileWidth,
          items: cardsData,
        );
        return GridView.builder(
          shrinkWrap: true,
          clipBehavior: Clip.none,
          physics: const NeverScrollableScrollPhysics(),
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: 2,
            crossAxisSpacing: 12,
            mainAxisSpacing: 14,
            mainAxisExtent: extent,
          ),
          itemCount: _favDishes.length,
          itemBuilder: (_, index) {
            final dish = _favDishes[index].dish;
            return EditorialMagazineCard(
              variant: MagazineCardVariant.favouriteGrid,
              width: tileWidth,
              height: extent,
              onTap: dish != null ? () => _showDishDetailSheet(dish) : null,
              data: cardsData[index],
            );
          },
        );
      },
    );
  }
}
