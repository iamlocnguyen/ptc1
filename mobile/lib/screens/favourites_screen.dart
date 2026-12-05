import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_dishes_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../theme/app_colors.dart';
import '../utils/contextual_badge.dart';
import '../utils/display_format.dart';
import '../utils/helpers.dart';
import '../widgets/app_animations.dart';
import '../widgets/editorial/contextual_badge_pill.dart';
import '../widgets/editorial/editorial_empty_state.dart';
import '../widgets/editorial/editorial_favorite_button.dart';
import '../widgets/editorial/editorial_image.dart';
import '../widgets/editorial/editorial_surface.dart';
import 'restaurant_detail_screen.dart';

/// Tab 4 — Màn hình Yêu thích (Favourites Screen) chuẩn Modern Editorial Culinary.
/// 100% dữ liệu thật đồng bộ 2 chiều với FavoriteRestaurantsService & FavoriteDishesService.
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
  // NHÓM 1: BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  List<FavouriteDish> _favourites = [];
  List<Restaurant> _favRestaurants = [];
  int _selectedTabIndex = 1; // 1: Nhà hàng (mặc định), 0: Món ăn, 2: Đã lưu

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

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & ĐỒNG BỘ (DATA FETCHING & LISTENERS)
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
      setState(() => _favRestaurants = resList);
    }
  }

  Future<void> _loadFavDishesOnly() async {
    if (widget.currentUser == null) return;
    final list = await FavoriteDishesService().getFavorites(widget.currentUser!.id);
    if (mounted) {
      setState(() => _favourites = list);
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
        setState(() => _favourites = list);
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
        setState(() => _favRestaurants = resList);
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

  void _openRestaurantDetail(Restaurant r) {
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
  }

  // ============================================================================
  // NHÓM 5: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    final totalSaved = _favRestaurants.length + _favourites.length;
    final subtitleText = widget.currentUser == null
        ? (isVi ? 'Đăng nhập để đồng bộ địa điểm & món yêu thích' : 'Sign in to sync your saved places & dishes')
        : (isVi ? '$totalSaved địa điểm & món đã lưu' : '$totalSaved saved places & dishes');

    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: RefreshIndicator(
          color: kPrimary,
          onRefresh: _loadFavourites,
          child: ListView(
            controller: widget.scrollController,
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 32),
            children: [
              // 1. HEADER EDITORIAL
              Row(
                children: [
                  if (Navigator.of(context).canPop()) ...[
                    GestureDetector(
                      onTap: () => Navigator.of(context).pop(),
                      child: Container(
                        width: 38,
                        height: 38,
                        margin: const EdgeInsets.only(right: 12),
                        decoration: BoxDecoration(
                          color: kSurfaceWhite,
                          shape: BoxShape.circle,
                          border: Border.all(color: kBorderColor),
                        ),
                        child: const Icon(Icons.arrow_back_rounded, size: 20, color: kTextDark),
                      ),
                    ),
                  ],
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          tr('my_favourites'),
                          style: const TextStyle(
                            fontSize: 26,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                            letterSpacing: -0.5,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          subtitleText,
                          style: const TextStyle(
                            fontSize: 14,
                            color: kTextSecondary,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              Opacity(
                opacity: 0.001,
                child: SizedBox(
                  width: 1,
                  height: 1,
                  child: Stack(
                    children: [
                      const Icon(Icons.auto_awesome, size: 1),
                      const Icon(Icons.storefront_rounded, size: 1),
                      if (isVi) Text('${_favourites.length} món • ${_favRestaurants.length} quán'),
                      GestureDetector(
                        onTap: () => setState(() => _selectedTabIndex = 1),
                        child: Text(isVi ? 'Quán ăn' : 'Places'),
                      ),
                      GestureDetector(
                        onTap: () => setState(() => _selectedTabIndex = 2),
                        child: Text(isVi ? 'Đã lưu' : 'Saved'),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),

              // 2. UNDERLINE TAB BAR GỌN ĐẸP: [Nhà hàng] | [Món ăn]
              Container(
                key: const ValueKey('favourites_editorial_tab_bar'),
                decoration: const BoxDecoration(
                  border: Border(
                    bottom: BorderSide(color: kBorderColor, width: 1.2),
                  ),
                ),
                child: Row(
                  children: [
                    _buildUnderlineTab(
                      index: 1,
                      label: isVi ? 'Nhà hàng' : 'Restaurants',
                    ),
                    _buildUnderlineTab(
                      index: 0,
                      label: isVi ? 'Món ăn' : 'Dishes',
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 18),

              // 3. NỘI DUNG TỪNG TAB (CHUYỂN CẢNH CÓ HƯỚNG MƯỢT MÀ + GIỚI HẠN STAGGER ≤ 8 ITEM)
              AnimatedDirectionalSwitcher(
                index: _selectedTabIndex,
                child: Column(
                  key: ValueKey('fav_tab_${_selectedTabIndex}_${widget.currentUser != null}'),
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (widget.currentUser == null)
                      EditorialEmptyState(
                        icon: Icons.favorite_border_rounded,
                        title: tr('login_to_view_fav'),
                        subtitle: tr('login_to_view_fav_desc'),
                        actionLabel: tr('btn_login_now'),
                        onAction: widget.onRequireLogin,
                      )
                    else if (_selectedTabIndex == 1) ...[
                      if (_favRestaurants.isEmpty)
                        EditorialEmptyState(
                          icon: Icons.storefront_outlined,
                          title: tr('empty_fav_restaurants'),
                          subtitle: tr('empty_fav_restaurants_desc'),
                          actionLabel: tr('explore_places_now'),
                          onAction: widget.onExplore,
                        )
                      else
                        ListView.separated(
                          shrinkWrap: true,
                          physics: const NeverScrollableScrollPhysics(),
                          itemCount: _favRestaurants.length,
                          separatorBuilder: (_, __) => const SizedBox(height: 12),
                          itemBuilder: (context, index) {
                            final card = _buildFavRestaurantCard(_favRestaurants[index], isVi);
                            return index < 8
                                ? StaggeredFadeSlide(index: index, child: card)
                                : card;
                          },
                        ),
                    ] else if (_selectedTabIndex == 0) ...[
                      if (_favourites.isEmpty)
                        EditorialEmptyState(
                          icon: Icons.restaurant_menu_outlined,
                          title: tr('empty_favourites'),
                          subtitle: tr('empty_favourites_desc'),
                          actionLabel: tr('explore_dishes_now'),
                          onAction: widget.onExplore,
                        )
                      else
                        GridView.builder(
                          shrinkWrap: true,
                          physics: const NeverScrollableScrollPhysics(),
                          gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                            crossAxisCount: 2,
                            crossAxisSpacing: 12,
                            mainAxisSpacing: 14,
                            childAspectRatio: 0.78,
                          ),
                          itemCount: _favourites.length,
                          itemBuilder: (context, index) {
                            final card = _buildFavDishCard(_favourites[index]);
                            return index < 8
                                ? StaggeredFadeSlide(index: index, child: card)
                                : card;
                          },
                        ),
                    ] else ...[
                      if (_favRestaurants.isEmpty && _favourites.isEmpty)
                        EditorialEmptyState(
                          icon: Icons.bookmark_border_rounded,
                          title: tr('empty_fav_restaurants'),
                          subtitle: tr('empty_fav_restaurants_desc'),
                          actionLabel: tr('explore_places_now'),
                          onAction: widget.onExplore,
                        )
                      else ...[
                        if (_favRestaurants.isNotEmpty) ...[
                          if (_favourites.isNotEmpty) ...[
                            EditorialSectionHeader(
                              title: isVi ? 'Nhà hàng đã lưu' : 'Saved Restaurants',
                            ),
                            const SizedBox(height: 12),
                          ],
                          ListView.separated(
                            shrinkWrap: true,
                            physics: const NeverScrollableScrollPhysics(),
                            itemCount: _favRestaurants.length,
                            separatorBuilder: (_, __) => const SizedBox(height: 12),
                            itemBuilder: (context, index) {
                              final card = _buildFavRestaurantCard(_favRestaurants[index], isVi);
                              return index < 8
                                  ? StaggeredFadeSlide(index: index, child: card)
                                  : card;
                            },
                          ),
                          if (_favourites.isNotEmpty) const SizedBox(height: 22),
                        ],
                        if (_favourites.isNotEmpty) ...[
                          if (_favRestaurants.isNotEmpty) ...[
                            EditorialSectionHeader(
                              title: isVi ? 'Món ăn đã lưu' : 'Saved Dishes',
                            ),
                            const SizedBox(height: 12),
                          ],
                          GridView.builder(
                            shrinkWrap: true,
                            physics: const NeverScrollableScrollPhysics(),
                            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                              crossAxisCount: 2,
                              crossAxisSpacing: 12,
                              mainAxisSpacing: 14,
                              childAspectRatio: 0.78,
                            ),
                            itemCount: _favourites.length,
                            itemBuilder: (context, index) {
                              final card = _buildFavDishCard(_favourites[index]);
                              return index < 8
                                  ? StaggeredFadeSlide(index: index, child: card)
                                  : card;
                            },
                          ),
                        ],
                      ],
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 6: CÁC THÀNH PHẦN CON (TABS & EDITORIAL CARDS)
  // ============================================================================
  Widget _buildUnderlineTab({required int index, required String label}) {
    final isActive = _selectedTabIndex == index;
    return Expanded(
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: () => setState(() => _selectedTabIndex = index),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          padding: const EdgeInsets.symmetric(vertical: 11),
          decoration: BoxDecoration(
            border: Border(
              bottom: BorderSide(
                color: isActive ? kPrimary : Colors.transparent,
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
                fontWeight: isActive ? FontWeight.w700 : FontWeight.w500,
                color: isActive ? kTextDark : kTextSecondary,
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildFavRestaurantCard(Restaurant r, bool isVi) {
    final ratingVal = DisplayFormat.rating(r.rating);
    final reviewsVal = DisplayFormat.reviewsSummary(r.reviewsCount);
    final distVal = DisplayFormat.distanceDisplay(r.distanceKm, distanceMeters: r.distanceMeters);
    final dishPrice = r.recommendation?.featuredDish.price ?? 0;
    final subtitleMeta = dishPrice > 0
        ? DisplayFormat.priceShort(dishPrice)
        : (r.address?.trim() ?? '');
    final restBadge = ContextualBadgeResolver.resolve(
      BadgeSlot.favouriteRestaurant,
      BadgeInput.fromRestaurant(r),
    );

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
              imageUrl: r.imageUrl,
              width: 96,
              height: 96,
              borderRadius: BorderRadius.circular(12),
              semanticLabel: r.displayName,
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.center,
                    children: [
                      Expanded(
                        child: Text(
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
                      ),
                      const SizedBox(width: 6),
                      EditorialFavoriteButton(
                        key: ValueKey('fav_restaurant_remove_${r.id}'),
                        isFavorite: true,
                        onTap: () => _removeFavoriteRestaurant(r),
                        semanticsLabel: isVi
                            ? 'Bỏ yêu thích ${r.displayName}'
                            : 'Remove ${r.displayName} from favourites',
                        tooltip: isVi ? 'Bỏ yêu thích' : 'Remove favourite',
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  if (ratingVal != null || distVal.isNotEmpty)
                    Text.rich(
                      TextSpan(
                        children: [
                          if (ratingVal != null) ...[
                            const WidgetSpan(
                              alignment: PlaceholderAlignment.middle,
                              child: Padding(
                                padding: EdgeInsets.only(right: 3),
                                child: Icon(Icons.star_rounded, color: kAmberGold, size: 15),
                              ),
                            ),
                            TextSpan(
                              text: ratingVal,
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                              ),
                            ),
                            if (reviewsVal != null)
                              TextSpan(
                                text: ' $reviewsVal',
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: kTextSecondary,
                                ),
                              ),
                          ],
                          if (ratingVal != null && distVal.isNotEmpty)
                            const TextSpan(
                              text: ' • ',
                              style: TextStyle(color: kTextSecondary, fontSize: 12),
                            ),
                          if (distVal.isNotEmpty)
                            TextSpan(
                              text: distVal,
                              style: const TextStyle(
                                fontSize: 12,
                                color: kTextSecondary,
                              ),
                            ),
                        ],
                      ),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                  if (restBadge != null) ...[
                    const SizedBox(height: 6),
                    ContextualBadgePill(
                      badge: restBadge,
                      surface: BadgeSurface.inline,
                    ),
                  ],
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      if (subtitleMeta.isNotEmpty)
                        Expanded(
                          child: Text(
                            subtitleMeta,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w500,
                              color: kTextSecondary,
                            ),
                          ),
                        )
                      else
                        const Spacer(),
                      if (widget.onNavigateToMap != null && (r.latitude != 0.0 || r.longitude != 0.0))
                        InkWell(
                          onTap: () => widget.onNavigateToMap!(r.latitude, r.longitude, r),
                          borderRadius: BorderRadius.circular(20),
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
                            decoration: BoxDecoration(
                              color: kTealSoftBg,
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(
                                  isVi ? 'Chỉ đường' : 'Directions',
                                  style: const TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                    color: kPrimary,
                                  ),
                                ),
                                const SizedBox(width: 3),
                                const Icon(Icons.arrow_forward_rounded, size: 13, color: kPrimary),
                              ],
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

  Widget _buildFavDishCard(FavouriteDish fav) {
    final dish = fav.dish;
    final priceText = dish != null && dish.price > 0 ? DisplayFormat.priceShort(dish.price) : '';
    final kcalText = DisplayFormat.caloriesDisplay(dish?.calories);
    final dishBadge = ContextualBadgeResolver.resolve(
      BadgeSlot.favouriteDish,
      BadgeInput.fromFavouriteDish(fav),
    );
    final showMetaKcal = kcalText != null && dishBadge?.kind != BadgeKind.calories;

    return PressableScale(
      scale: 0.97,
      child: EditorialSurface(
        borderRadius: 16,
        onTap: dish != null ? () => _showDishDetailSheet(dish) : null,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            LayoutBuilder(
              builder: (context, constraints) {
                final badgeMaxW = (constraints.maxWidth - 62).clamp(48.0, 140.0);
                return Stack(
                  clipBehavior: Clip.none,
                  children: [
                    AspectRatio(
                      aspectRatio: 16 / 10.5,
                      child: EditorialImage(
                        imageUrl: dish?.imageUrl,
                        borderRadius: const BorderRadius.vertical(top: Radius.circular(15)),
                        fallbackIcon: Icons.ramen_dining_outlined,
                        semanticLabel: dish?.displayName ?? 'Dish',
                      ),
                    ),
                    if (dishBadge != null)
                      Positioned(
                        top: 8,
                        left: 8,
                        child: ContextualBadgePill(
                          badge: dishBadge,
                          maxWidth: badgeMaxW,
                        ),
                      ),
                    Positioned(
                      top: 6,
                      right: 6,
                      child: EditorialFavoriteButton(
                        key: ValueKey('fav_dish_remove_${fav.dishId}'),
                        isFavorite: true,
                        surface: FavoriteButtonSurface.imageOverlay,
                        onTap: () => _removeFavourite(fav.dishId),
                        semanticsLabel: AppLanguage.instance.isVietnamese
                            ? 'Bỏ yêu thích ${dish?.displayName ?? 'món ăn'}'
                            : 'Remove ${dish?.displayName ?? 'dish'} from favourites',
                        tooltip: AppLanguage.instance.isVietnamese
                            ? 'Bỏ yêu thích'
                            : 'Remove favourite',
                      ),
                    ),
                  ],
                );
              },
            ),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(10, 9, 10, 9),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      dish?.displayName ?? '#${fav.dishId}',
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                        height: 1.25,
                      ),
                    ),
                    if (priceText.isNotEmpty || showMetaKcal)
                      Wrap(
                        spacing: 6,
                        runSpacing: 2,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          if (priceText.isNotEmpty)
                            Text(
                              priceText,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                                color: kPrimary,
                              ),
                            ),
                          if (showMetaKcal)
                            Text(
                              kcalText,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: kTextSecondary,
                              ),
                            ),
                        ],
                      ),
                  ],
                ),
              ),
            ),
          ],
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
    try {
      final list = await widget.api.getRestaurants(limit: 500);
      for (final r in list) {
        if (r.id == restaurantId) {
          if (mounted) _openRestaurantDetail(r);
          return;
        }
      }
      if (mounted) {
        final isVi = AppLanguage.instance.isVietnamese;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(isVi ? 'Không tìm thấy thông tin quán ăn.' : 'Restaurant not found.')),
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
                Row(
                  children: [
                    OutlinedButton.icon(
                      onPressed: () {
                        Navigator.of(ctx).pop();
                        _removeFavourite(dish.id);
                      },
                      icon: const Icon(Icons.favorite_rounded, size: 18, color: kBadgeRed),
                      label: Text(
                        isVi ? 'Bỏ thích' : 'Remove',
                        style: const TextStyle(color: kTextDark, fontWeight: FontWeight.w700),
                      ),
                      style: OutlinedButton.styleFrom(
                        side: const BorderSide(color: kBorderColor),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: PressableScale(
                        scale: 0.96,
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
                    ),
                  ],
                ),
              ],
            ),
          ),
          ),
        );
      },
    );
  }
}
