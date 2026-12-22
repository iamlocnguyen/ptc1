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
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final bool retrying;
  final VoidCallback onRetry;
  final VoidCallback? onRequireLogin;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;

  const OfflineContentView({
    super.key,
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
  int _selectedTab = 0; // 0: Favourites, 1: Recently Viewed
  List<Restaurant> _favRestaurants = const [];
  List<FavouriteDish> _favDishes = const [];
  List<Restaurant> _recentRestaurants = const [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _selectedTab = widget.currentUser != null ? 0 : 1;
    FavoriteRestaurantsService().addListener(_onLocalCacheChanged);
    FavoriteDishesService().addListener(_onLocalCacheChanged);
    OfflineViewedCacheService.instance.addListener(_onLocalCacheChanged);
    _loadCachedData();
  }

  @override
  void didUpdateWidget(covariant OfflineContentView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.currentUser?.id != widget.currentUser?.id) {
      _selectedTab = widget.currentUser != null ? 0 : 1;
      _loadCachedData();
    }
  }

  @override
  void dispose() {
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

  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    return SafeArea(
      child: Column(
        key: const ValueKey('main_offline_required'),
        children: [
          // Top offline status banner with Retry button.
          Container(
            margin: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
            decoration: BoxDecoration(
              color: kAmberSoftBg,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: kAmberGold.withValues(alpha: 0.35)),
            ),
            child: Row(
              children: [
                Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.8),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(Icons.wifi_off_rounded, size: 20, color: kPrimaryDark),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        isVi ? 'Đang ngoại tuyến' : 'You are offline',
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: kTextDark,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        isVi
                            ? 'Hiển thị quán đã xem & mục yêu thích đã lưu.'
                            : 'Showing cached viewed places & favourites.',
                        style: const TextStyle(
                          fontSize: 12,
                          color: kTextSecondary,
                          height: 1.3,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                ElevatedButton(
                  key: const ValueKey('offline_retry_btn'),
                  onPressed: widget.retrying ? null : widget.onRetry,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: kPrimary,
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    minimumSize: const Size(0, 36),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  child: widget.retrying
                      ? const SizedBox(
                          width: 15,
                          height: 15,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                        )
                      : Text(
                          isVi ? 'Thử lại' : 'Retry',
                          style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                        ),
                ),
              ],
            ),
          ),

          // Underline tab selector: Favourites | Recently Viewed
          Container(
            margin: const EdgeInsets.symmetric(horizontal: 16),
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: kBorderColor, width: 1.2)),
            ),
            child: Row(
              children: [
                _buildTabButton(
                  key: const ValueKey('offline_tab_favourites'),
                  index: 0,
                  label: isVi ? 'Yêu thích' : 'Favourites',
                ),
                _buildTabButton(
                  key: const ValueKey('offline_tab_recent'),
                  index: 1,
                  label: isVi ? 'Đã xem gần đây' : 'Recently viewed',
                ),
              ],
            ),
          ),

          // Tab body
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator(color: kPrimary))
                : (_selectedTab == 0 ? _buildFavouritesTab(isVi) : _buildRecentTab(isVi)),
          ),
        ],
      ),
    );
  }

  Widget _buildTabButton({required Key key, required int index, required String label}) {
    final active = _selectedTab == index;
    return Expanded(
      child: GestureDetector(
        key: key,
        behavior: HitTestBehavior.opaque,
        onTap: () => setState(() => _selectedTab = index),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          padding: const EdgeInsets.symmetric(vertical: 12),
          decoration: BoxDecoration(
            border: Border(
              bottom: BorderSide(
                color: active ? kPrimary : Colors.transparent,
                width: 2.2,
              ),
            ),
          ),
          child: Center(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 14,
                fontWeight: active ? FontWeight.w700 : FontWeight.w500,
                color: active ? kTextDark : kTextSecondary,
              ),
            ),
          ),
        ),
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
          EditorialSectionHeader(title: isVi ? 'Nhà hàng đã lưu' : 'Saved Restaurants'),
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

    return ListView.separated(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 28),
      itemCount: _recentRestaurants.length,
      separatorBuilder: (_, __) => const SizedBox(height: 10),
      itemBuilder: (_, index) => _buildRestaurantCard(_recentRestaurants[index]),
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
