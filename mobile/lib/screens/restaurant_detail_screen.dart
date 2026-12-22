import 'dart:math' as math;
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/favorite_dishes_service.dart';
import '../services/network_status.dart';
import '../services/offline_viewed_cache_service.dart';
import '../services/preference_tracker.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../widgets/app_animations.dart';
import '../widgets/editorial/editorial_empty_state.dart';
import '../widgets/editorial/editorial_image.dart';
import '../widgets/report_restaurant_dialog.dart';
import '../widgets/restaurant_image.dart';
import '../widgets/restaurant_license_proofs_section.dart';
import '../widgets/restaurant_reviews_section.dart';

/// Screen 6 trong thiết kế: Màn hình Chi Tiết Quán Ăn (Restaurant Details)
/// "Nhà hàng Phố Nướng" - Hero ảnh nướng, Badges, Tabs (Thực đơn / Đánh giá / Thông tin), Calo & Giá
class RestaurantDetailScreen extends StatefulWidget {
  final ApiService api;
  final Restaurant? restaurant;
  final RoleLoginResponse? currentUser;
  final String? heroTag;
  final VoidCallback? onRequireLogin;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;

  const RestaurantDetailScreen({
    super.key,
    required this.api,
    this.restaurant,
    this.currentUser,
    this.heroTag,
    this.onRequireLogin,
    this.onNavigateToMap,
  });

  @override
  State<RestaurantDetailScreen> createState() => _RestaurantDetailScreenState();
}

class _RestaurantDetailScreenState extends State<RestaurantDetailScreen> with SingleTickerProviderStateMixin {
  // ============================================================================
  // NHÓM 1: CONTROLLERS & BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  late TabController _tabController;
  late Restaurant _res;
  RoleLoginResponse? _currentUser;
  List<Dish> _dishes = [];
  Set<int> _favDishIds = {};
  bool _loading = false;
  bool _menuOfflineNoCache = false;
  bool _isSaved = false;
  int _licenseRefreshGen = 0;

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _currentUser = widget.currentUser ?? ApiService.currentUserNotifier.value;
    ApiService.currentUserNotifier.addListener(_onGlobalUserChanged);
    _tabController = TabController(length: 2, vsync: this);
    _tabController.addListener(() {
      if (mounted) setState(() {});
    });
    FavoriteDishesService().addListener(_onFavDishesChanged);
    _res = widget.restaurant ??
        Restaurant(
          id: 1,
          name: 'Quán ăn',
          latitude: 21.0285,
          longitude: 105.8542,
          isSponsor: true,
          rating: 4.7,
        );
    if (_currentUser != null) {
      final onlineApi = NetworkStatus.instance.isOffline.value ? null : widget.api;
      FavoriteRestaurantsService()
          .isFavorite(_currentUser!.id, _res.id, api: onlineApi)
          .then((val) {
        if (mounted) setState(() => _isSaved = val);
      });
      _loadFavDishes();
      if (onlineApi != null) {
        widget.api.recordUserHistory(
          userId: _currentUser!.id,
          restaurantId: _res.id,
          actionType: 'view',
        );
      }
    }
    _hydrateAndRecordRestaurant();
    _loadDishes();
    _refreshRestaurantLicenses();
  }

  /// Hydrates missing metadata from local cache and records this restaurant as viewed.
  Future<void> _hydrateAndRecordRestaurant() async {
    final userId = _currentUser?.id;
    final cached = await OfflineViewedCacheService.instance.getRestaurant(
      _res.id,
      userId: userId,
    );
    await OfflineViewedCacheService.instance.recordViewedRestaurant(
      _res,
      userId: userId,
      preserveExistingDetails: true,
    );
    if (!mounted || cached == null) return;
    final updated = await OfflineViewedCacheService.instance.getRestaurant(
      _res.id,
      userId: userId,
    );
    if (!mounted || updated == null) return;
    setState(() {
      _res = updated;
    });
  }

  void _syncUserState(RoleLoginResponse? nextUser) {
    if (_currentUser?.id == nextUser?.id) return;
    setState(() => _currentUser = nextUser);
    if (nextUser != null) {
      FavoriteRestaurantsService()
          .isFavorite(nextUser.id, _res.id, api: widget.api)
          .then((val) {
        if (mounted) setState(() => _isSaved = val);
      });
      _loadFavDishes();
    } else {
      setState(() {
        _isSaved = false;
        _favDishIds.clear();
      });
    }
  }

  void _onGlobalUserChanged() {
    if (!mounted) return;
    _syncUserState(ApiService.currentUserNotifier.value);
  }

  @override
  void didUpdateWidget(covariant RestaurantDetailScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser?.id != oldWidget.currentUser?.id) {
      _syncUserState(widget.currentUser);
    }
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & LẮNG NGHE SỰ KIỆN (DATA FETCHING & LISTENERS)
  // ============================================================================
  void _onFavDishesChanged() {
    if (_currentUser != null && mounted) {
      _loadFavDishes();
      widget.api.recordUserHistory(
        userId: _currentUser!.id,
        restaurantId: _res.id,
        actionType: 'view',
      );
    }
  }

  /// Làm mới âm thầm danh sách nhãn & ảnh minh chứng giấy phép từ `GET /restaurants/{id}`
  /// (stale-while-revalidate, `REQ-136`).
  ///
  /// Chỉ hợp nhất `serviceLicenses`, `licenseBadges` và `serviceLicenseImages` để giữ nguyên
  /// khoảng cách và món nổi bật được truyền từ danh sách gợi ý; chống race bằng [_licenseRefreshGen].
  Future<void> _refreshRestaurantLicenses() async {
    if (NetworkStatus.instance.isOffline.value) return;
    final gen = ++_licenseRefreshGen;
    final fresh = await widget.api.getRestaurantById(_res.id);
    if (!mounted || gen != _licenseRefreshGen || fresh == null) return;
    setState(() {
      _res = _res.copyWith(
        serviceLicenses: fresh.serviceLicenses,
        licenseBadges: fresh.licenseBadges,
        serviceLicenseImages: fresh.serviceLicenseImages,
      );
    });
    OfflineViewedCacheService.instance
        .saveRestaurantDetails(_res, userId: _currentUser?.id)
        .ignore();
  }

  Future<void> _loadFavDishes() async {
    if (_currentUser == null) return;
    final favs = await FavoriteDishesService().getFavorites(
      _currentUser!.id,
      api: NetworkStatus.instance.isOffline.value ? null : widget.api,
    );
    if (mounted) {
      setState(() {
        _favDishIds = favs.map((f) => f.dishId).toSet();
      });
    }
  }

  @override
  void dispose() {
    ApiService.currentUserNotifier.removeListener(_onGlobalUserChanged);
    FavoriteDishesService().removeListener(_onFavDishesChanged);
    _tabController.dispose();
    super.dispose();
  }

  // ============================================================================
  // NHÓM 4: THAO TÁC YÊU THÍCH (ACTIONS & MUTATIONS)
  // ============================================================================
  void _toggleSave() async {
    if (_currentUser == null) {
      showEditorialDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: const Row(
            children: [
              Icon(Icons.lock_outline_rounded, color: kPrimaryGreen),
              SizedBox(width: 8),
              Expanded(
                child: Text('Yêu cầu đăng nhập', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
              ),
            ],
          ),
          content: const Text(
            'Bạn cần đăng nhập tài khoản Thực khách để lưu quán ăn này vào danh sách yêu thích.',
            style: TextStyle(fontSize: 14, height: 1.4),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Để sau', style: TextStyle(color: Colors.grey)),
            ),
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: kPrimaryGreen,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
              onPressed: () {
                Navigator.pop(ctx);
                Navigator.pop(context);
                widget.onRequireLogin?.call();
              },
              child: const Text('Đăng nhập ngay'),
            ),
          ],
        ),
      );
      return;
    }
    final isAdded = await FavoriteRestaurantsService().toggleFavorite(
      _currentUser!.id,
      _res,
      api: widget.api,
    );
    if (!mounted) return;
    setState(() => _isSaved = isAdded);
    _showTopSafeToast(_isSaved ? 'Đã thêm quán vào danh sách yêu thích' : 'Đã xóa quán khỏi danh sách yêu thích');
  }

  void _showTopSafeToast(String message) {
    final screenH = MediaQuery.sizeOf(context).height;
    // Neo toast ở dải ảnh Hero phía trên (cách đáy >= 84px và không đè lên các dòng món ăn ở giữa màn hình)
    final double safeBottom = (screenH - 168.0).clamp(84.0, math.max(84.0, screenH - 130.0)).toDouble();
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text(message),
          behavior: SnackBarBehavior.floating,
          margin: EdgeInsets.fromLTRB(20, 0, 20, safeBottom),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          duration: const Duration(milliseconds: 950),
        ),
      );
  }

  Future<bool?> _toggleDishFavourite(Dish dish) async {
    if (_currentUser == null) {
      widget.onRequireLogin?.call();
      return null;
    }
    final isAdded = await FavoriteDishesService().toggleFavorite(
      _currentUser!.id,
      dish,
      api: widget.api,
    );
    if (!mounted) return isAdded;
    setState(() {
      if (isAdded) {
        _favDishIds.add(dish.id);
      } else {
        _favDishIds.remove(dish.id);
      }
    });
    _showTopSafeToast(isAdded ? 'Đã thêm vào danh sách yêu thích!' : 'Đã xóa khỏi danh sách yêu thích.');
    return isAdded;
  }

  Future<void> _loadDishes() async {
    setState(() {
      _loading = true;
      _menuOfflineNoCache = false;
    });
    final cached = await OfflineViewedCacheService.instance.getDishes(_res.id);
    if (!mounted) return;
    if (cached != null) {
      setState(() {
        _dishes = cached;
        _menuOfflineNoCache = false;
        _loading = false;
      });
    }
    if (NetworkStatus.instance.isOffline.value) {
      if (mounted) {
        setState(() {
          _menuOfflineNoCache = cached == null;
          _loading = false;
        });
      }
      return;
    }
    try {
      final list = await widget.api.getRestaurantDishes(_res.id);
      if (!mounted) return;
      if (list.isNotEmpty || cached == null || cached.isEmpty) {
        setState(() {
          _dishes = list;
          _menuOfflineNoCache = false;
          _loading = false;
        });
        OfflineViewedCacheService.instance
            .saveDishes(
              _res.id,
              list,
              pinnedIds: FavoriteRestaurantsService().cachedIdsFor(_currentUser?.id),
            )
            .ignore();
      } else {
        setState(() => _loading = false);
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          if (cached == null) {
            _dishes = [];
            _menuOfflineNoCache = true;
          }
          _loading = false;
        });
      }
    }
  }

  // ============================================================================
  // NHÓM 5: TIỆN ÍCH ĐỊNH DẠNG (HELPERS)
  // ============================================================================
  String _formatCurrency(double price) => DisplayFormat.priceShort(price);

  void _onPhoneTap(String? phone) {
    if (phone == null || phone.isEmpty) return;
    Clipboard.setData(ClipboardData(text: phone));
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text('Đã sao chép số hotline: $phone'),
          backgroundColor: kPrimaryTeal,
          duration: const Duration(seconds: 2),
        ),
      );
  }

  void _onAddressTap(String? address) {
    if (address == null || address.isEmpty) return;
    Clipboard.setData(ClipboardData(text: address));
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text('Đã sao chép địa chỉ quán: $address'),
          backgroundColor: kPrimaryTeal,
          duration: const Duration(seconds: 2),
        ),
      );
  }

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final res = _res;

    return Scaffold(
      backgroundColor: Colors.white,
      body: Column(
        children: [
          Expanded(
            child: CustomScrollView(
              slivers: [
                // 1. HERO PARALLAX SLIVER APP BAR (Ảnh cửa hàng + Back & Báo cáo luôn ghim trên toolbar)
                SliverAppBar(
                  pinned: true,
                  expandedHeight: 248,
                  automaticallyImplyLeading: false,
                  backgroundColor: Colors.white,
                  surfaceTintColor: Colors.transparent,
                  elevation: 0,
                  scrolledUnderElevation: 0,
                  leadingWidth: 58,
                  leading: Padding(
                    padding: const EdgeInsets.only(left: 16, top: 8, bottom: 8),
                    child: Center(
                      child: GestureDetector(
                        key: const ValueKey('detail_back_btn'),
                        onTap: () => Navigator.of(context).maybePop(),
                        child: Container(
                          width: 38,
                          height: 38,
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.92),
                            shape: BoxShape.circle,
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.12),
                                blurRadius: 8,
                                offset: const Offset(0, 2),
                              ),
                            ],
                          ),
                          child: const Icon(
                            Icons.arrow_back_ios_new_rounded,
                            size: 18,
                            color: Color(0xFF1E293B),
                          ),
                        ),
                      ),
                    ),
                  ),
                  actions: [
                    Padding(
                      padding: const EdgeInsets.only(right: 16, top: 8, bottom: 8),
                      child: Center(
                        child: Tooltip(
                          message: 'Báo cáo',
                          child: GestureDetector(
                            key: const ValueKey('detail_report_btn'),
                            onTap: () => showReportRestaurantDialog(
                              context: context,
                              restaurant: res,
                              api: widget.api,
                              currentUser: _currentUser,
                            ),
                            child: Container(
                              width: 38,
                              height: 38,
                              decoration: BoxDecoration(
                                color: Colors.white.withValues(alpha: 0.92),
                                shape: BoxShape.circle,
                                boxShadow: [
                                  BoxShadow(
                                    color: Colors.black.withValues(alpha: 0.12),
                                    blurRadius: 8,
                                    offset: const Offset(0, 2),
                                  ),
                                ],
                              ),
                              child: const Icon(Icons.flag_outlined, size: 19, color: kBadgeRed),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                  flexibleSpace: FlexibleSpaceBar(
                    collapseMode: CollapseMode.parallax,
                    background: Stack(
                      fit: StackFit.expand,
                      children: [
                        RestaurantImage(
                          restaurant: res,
                          width: double.infinity,
                          height: 248,
                          showSourceBadge: true,
                          heroTag: widget.heroTag,
                        ),
                        // Scrim đỉnh nhẹ giúp nút Back/Report nổi rõ trên mọi nền ảnh
                        IgnorePointer(
                          child: DecoratedBox(
                            decoration: BoxDecoration(
                              gradient: LinearGradient(
                                begin: Alignment.topCenter,
                                end: Alignment.center,
                                colors: [
                                  Colors.black.withValues(alpha: 0.28),
                                  Colors.transparent,
                                ],
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),

                // 2. HEADER THÔNG TIN QUÁN
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 16, 20, 10),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          res.displayName,
                          style: appFont(
                            fontSize: 22,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                        ),
                        const SizedBox(height: 10),

                        // Badges từ dữ liệu thật chuẩn hóa & gọn gàng
                        _buildRestaurantBadges(res),
                        const SizedBox(height: 14),

                        // Thông tin chi tiết: Giờ mở cửa, Điện thoại, Địa chỉ
                        _buildInfoRow(
                          Icons.access_time_rounded,
                          'Mở cửa: ${res.openingHours ?? 'Đang mở cửa'}',
                        ),
                        const SizedBox(height: 6),
                        _buildInfoRow(
                          Icons.phone_outlined,
                          res.phone ?? 'Chưa cập nhật số điện thoại',
                          onTap: res.phone != null && res.phone!.isNotEmpty ? () => _onPhoneTap(res.phone) : null,
                        ),
                        const SizedBox(height: 6),
                        _buildInfoRow(
                          Icons.location_on_outlined,
                          res.displayAddress ?? 'Hà Nội',
                          onTap: res.displayAddress != null ? () => _onAddressTap(res.displayAddress) : null,
                        ),
                        if (res.displayDescription != null && res.displayDescription!.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          Text(
                            res.displayDescription!,
                            style: appFont(
                              fontSize: 14,
                              color: kTextSecondary,
                              height: 1.4,
                            ),
                          ),
                        ],
                        const SizedBox(height: 14),
                      ],
                    ),
                  ),
                ),

                // 3. TAB BAR: Thực đơn | Đánh giá
                SliverPersistentHeader(
                  pinned: true,
                  delegate: _SliverAppBarDelegate(
                    TabBar(
                      controller: _tabController,
                      indicatorColor: kPrimary,
                      indicatorWeight: 3,
                      labelColor: kPrimary,
                      unselectedLabelColor: kTextSecondary,
                      labelStyle: appFont(fontSize: 15, fontWeight: FontWeight.w700),
                      unselectedLabelStyle: appFont(fontSize: 15, fontWeight: FontWeight.w600),
                      tabs: const [
                        Tab(text: 'Thực đơn'),
                        Tab(text: 'Đánh giá'),
                      ],
                    ),
                  ),
                ),

                // 4. NỘI DUNG THEO TAB (AnimatedDirectionalSwitcher + Shimmer + EditorialEmptyState)
                SliverToBoxAdapter(
                  child: AnimatedDirectionalSwitcher(
                    index: _tabController.index,
                    child: _tabController.index == 0
                        ? _buildMenuTabContent()
                        : Padding(
                            key: const ValueKey('detail_reviews_tab'),
                            padding: const EdgeInsets.all(20),
                            child: RestaurantReviewsSection(
                              api: widget.api,
                              restaurant: _res,
                              currentUser: _currentUser,
                              onRequireLogin: widget.onRequireLogin,
                              onRatingUpdated: (newRating, newCount) {
                                ApiService.updateRatingOverride(_res.id, newRating, newCount);
                                if (mounted) {
                                  setState(() {
                                    _res = _res.copyWith(
                                      rating: newRating ?? _res.rating,
                                      reviewsCount: newCount,
                                    );
                                  });
                                  OfflineViewedCacheService.instance
                                      .saveRestaurantDetails(_res, userId: _currentUser?.id)
                                      .ignore();
                                }
                              },
                            ),
                          ),
                  ),
                ),

                const SliverToBoxAdapter(child: SizedBox(height: 20)),
              ],
            ),
          ),

          // 5. BOTTOM ACTION BAR: [Yêu thích] & [Chỉ đường] (Classic Editorial)
          SafeArea(
            top: false,
            child: Container(
              padding: const EdgeInsets.fromLTRB(20, 10, 20, 14),
              decoration: BoxDecoration(
                color: kSurfaceWhite,
                border: const Border(top: BorderSide(color: kBorderColor)),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.04),
                    blurRadius: 10,
                    offset: const Offset(0, -3),
                  ),
                ],
              ),
              child: Row(
                children: [
                  // Nút Yêu thích
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: PressableScale(
                        scale: 0.96,
                        child: Material(
                          color: _isSaved ? const Color(0xFFFCE8E8) : kSurfaceMuted,
                          borderRadius: BorderRadius.circular(24),
                          child: InkWell(
                            key: const ValueKey('btn_detail_save'),
                            onTap: _toggleSave,
                            borderRadius: BorderRadius.circular(24),
                            child: Container(
                              decoration: BoxDecoration(
                                borderRadius: BorderRadius.circular(24),
                                border: Border.all(
                                  color: _isSaved ? const Color(0xFFE8B8B8) : kBorderStrong,
                                  width: 1.2,
                                ),
                                boxShadow: _isSaved
                                    ? [
                                        BoxShadow(
                                          color: kBadgeRed.withValues(alpha: 0.10),
                                          blurRadius: 8,
                                          offset: const Offset(0, 2),
                                        ),
                                      ]
                                    : null,
                              ),
                              alignment: Alignment.center,
                              padding: const EdgeInsets.symmetric(horizontal: 10),
                              child: FittedBox(
                                fit: BoxFit.scaleDown,
                                child: Row(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    AnimatedFavoriteHeart(
                                      isFavorite: _isSaved,
                                      size: 19,
                                      activeColor: kBadgeRed,
                                      inactiveColor: kTextSecondary,
                                      activeIcon: Icons.favorite_rounded,
                                      inactiveIcon: Icons.favorite_border_rounded,
                                    ),
                                    const SizedBox(width: 6),
                                    Text(
                                      _isSaved ? 'Đã thích' : 'Yêu thích',
                                      style: appFont(
                                        fontSize: 15,
                                        fontWeight: FontWeight.w700,
                                        color: _isSaved ? kBadgeRed : kTextDark,
                                        letterSpacing: 0,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  // Nút Chỉ đường (Gradient xanh ngọc mềm mại đồng điệu)
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: PressableScale(
                        scale: 0.96,
                        child: Material(
                          color: Colors.transparent,
                          borderRadius: BorderRadius.circular(24),
                          child: InkWell(
                            onTap: () {
                              if (_currentUser != null) {
                                widget.api.recordUserHistory(
                                  userId: _currentUser!.id,
                                  restaurantId: _res.id,
                                  actionType: 'click_route',
                                );
                              }
                              if (widget.onNavigateToMap != null) {
                                widget.onNavigateToMap!(_res.lat, _res.lon, _res);
                              } else {
                                ScaffoldMessenger.of(context).showSnackBar(
                                  SnackBar(
                                    content: Text('Chỉ đường tới ${_res.name}'),
                                    backgroundColor: kPrimaryTeal,
                                  ),
                                );
                              }
                            },
                            borderRadius: BorderRadius.circular(24),
                            child: Container(
                              decoration: BoxDecoration(
                                color: kBtnPrimaryBg,
                                borderRadius: BorderRadius.circular(24),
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
                              alignment: Alignment.center,
                              padding: const EdgeInsets.symmetric(horizontal: 10),
                              child: FittedBox(
                                fit: BoxFit.scaleDown,
                                child: Row(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    const Icon(Icons.directions_rounded, size: 19, color: Colors.white),
                                    const SizedBox(width: 6),
                                    Text(
                                      'Chỉ đường',
                                      style: appFont(
                                        fontSize: 15,
                                        fontWeight: FontWeight.w700,
                                        color: Colors.white,
                                        letterSpacing: 0,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  // ============================================================================
  // NHÓM 7: WIDGETS THÀNH PHẦN CON (SUB-WIDGETS & CARDS)
  // ============================================================================
  bool _isExcludedRecommendationBadge(String badge) {
    final lower = badge.trim().toLowerCase();
    // Bỏ huy hiệu "Hợp Bữa..." (Hợp Bữa tối, Hợp Bữa trưa, ...)
    if (lower.startsWith('hợp bữa') ||
        lower.startsWith('hợp ') ||
        lower.contains('suitable for') ||
        lower.contains('for lunch') ||
        lower.contains('for dinner') ||
        lower.contains('for breakfast')) {
      return true;
    }
    // Bỏ huy hiệu khoảng cách "Cách ... km" hoặc "Cách ... m"
    if (lower.startsWith('cách ') ||
        lower.endsWith('km') ||
        lower.endsWith('km away') ||
        lower.endsWith('m away') ||
        (lower.contains('cách') && (lower.contains('km') || lower.contains('m')))) {
      return true;
    }
    // Bỏ calo ở cấp độ quán (calo đã có ở từng món ăn trong menu)
    if (lower.contains('kcal') || lower.endsWith('cal')) {
      return true;
    }
    // Bỏ lặp lại điểm đánh giá cao (đã có ở dòng rating)
    if (lower.contains('đánh giá cao') || lower.contains('high rating')) {
      return true;
    }
    return false;
  }

  /// Dựng nội dung Tab 0 (`Thực đơn`): danh sách món ăn (hoặc skeleton/trạng thái trống)
  /// kèm mục ảnh minh chứng giấy phép/chứng chỉ ngay phía dưới (`DEC-052`, `REQ-136`).
  ///
  /// Giữ `ValueKey('detail_menu_tab')` ổn định theo tab để `AnimatedDirectionalSwitcher`
  /// không bị kích hoạt hiệu ứng trượt ngang khi danh sách món tải xong; ẩn mục chứng chỉ
  /// khi đang hiện skeleton để tránh nhảy bố cục.
  Widget _buildMenuTabContent() {
    return Column(
      key: const ValueKey('detail_menu_tab'),
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (_loading)
          _buildMenuLoadingSkeleton()
        else if (_dishes.isEmpty)
          Padding(
            key: const ValueKey('detail_menu_empty'),
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: EditorialEmptyState(
              icon: _menuOfflineNoCache ? Icons.wifi_off_rounded : Icons.restaurant_menu_rounded,
              title: _menuOfflineNoCache
                  ? 'Chưa lưu thực đơn để xem ngoại tuyến'
                  : 'Quán chưa cập nhật thực đơn món ăn',
              subtitle: _menuOfflineNoCache
                  ? 'Hãy kết nối mạng và mở lại quán để lưu thực đơn vào máy.'
                  : '',
            ),
          )
        else
          ListView.builder(
            key: const ValueKey('detail_menu_list'),
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            padding: EdgeInsets.zero,
            itemCount: _dishes.length,
            itemBuilder: (context, index) {
              final dish = _dishes[index];
              final card = _buildMenuItem(dish);
              return index < 8 ? StaggeredFadeSlide(index: index, child: card) : card;
            },
          ),
        if (!_loading)
          RestaurantLicenseProofsSection(
            key: ValueKey('license_proofs_section_${_res.id}'),
            restaurantId: _res.id,
            proofs: _res.licenseProofs,
          ),
      ],
    );
  }

  Widget _buildMenuLoadingSkeleton() {
    return Padding(
      key: const ValueKey('detail_menu_loading'),
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
      child: Column(
        children: List.generate(3, (i) {
          return Padding(
            padding: EdgeInsets.only(bottom: i < 2 ? 12 : 0),
            child: ShimmerLoadingWrapper(
              isLoading: true,
              child: Container(
                height: 86,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: kSurfaceWhite,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: kBorderColor),
                ),
                child: Row(
                  children: [
                    Container(
                      width: 66,
                      height: 66,
                      decoration: BoxDecoration(
                        color: kSurfaceMuted,
                        borderRadius: BorderRadius.circular(10),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Container(height: 14, width: 140, color: kSurfaceMuted),
                          const SizedBox(height: 8),
                          Container(height: 12, width: 90, color: kSurfaceMuted),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        }),
      ),
    );
  }

  Widget _buildSemanticBadge({
    required IconData icon,
    required String label,
    required Color color,
    required Color bgColor,
  }) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4.5),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color.withValues(alpha: 0.2), width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: color),
          const SizedBox(width: 4.5),
          Text(
            label,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
        ],
      ),
    );
  }

  /// Chuẩn hóa khóa so khớp huy hiệu để khử trùng giữa mã (`ISO_22000`) và nhãn hiển thị (`ISO 22000`).
  String _normalizeBadgeKey(String raw) {
    return raw
        .replaceAll('✨', '')
        .trim()
        .toLowerCase()
        .replaceAll(RegExp(r'[\s_\-]+'), ' ');
  }

  Widget _buildRestaurantBadges(Restaurant res) {
    final badgeWidgets = <Widget>[];
    final isVi = AppLanguage.instance.isVietnamese;

    // 1. Huy hiệu Bán chạy (Ưu tiên hiển thị đầu tiên)
    final hasBestSeller = res.recommendation?.featuredDish.bestSeller == true ||
        (res.recommendation?.badges.any((b) => b.contains('Bán chạy') || b.toLowerCase().contains('best seller')) ?? false);
    if (hasBestSeller) {
      badgeWidgets.add(_buildSemanticBadge(
        icon: Icons.local_fire_department_rounded,
        label: isVi ? 'Bán chạy' : 'Best Seller',
        color: kTerracotta,
        bgColor: const Color(0xFFFDF4F2),
      ));
    }

    // 2. Huy hiệu Quán nổi bật / Tài trợ
    if (res.isSponsor) {
      badgeWidgets.add(_buildSemanticBadge(
        icon: Icons.star_rounded,
        label: 'Nhà tài trợ',
        color: kAmberGold,
        bgColor: kAmberSoftBg,
      ));
    }

    // 3. Giấy phép & Chứng nhận an toàn thực phẩm (ATTP, HACCP, ISO 22000...)
    final existingLicenses = <String>{};
    for (final rawLicense in res.serviceLicenses) {
      final norm = _normalizeBadgeKey(rawLicense);
      if (norm.isNotEmpty) existingLicenses.add(norm);
    }
    final renderedLicenseKeys = <String>{};
    for (final badge in res.displayLicenseBadges) {
      final cleanLabel = badge.label.trim();
      if (cleanLabel.isEmpty) continue;
      final labelKey = _normalizeBadgeKey(cleanLabel);
      final codeKey = _normalizeBadgeKey(badge.code);
      if (labelKey.isNotEmpty) existingLicenses.add(labelKey);
      if (codeKey.isNotEmpty) existingLicenses.add(codeKey);
      final dedupeKey = labelKey.isNotEmpty ? labelKey : codeKey;
      if (dedupeKey.isNotEmpty && !renderedLicenseKeys.add(dedupeKey)) continue;
      badgeWidgets.add(_buildSemanticBadge(
        icon: Icons.verified_rounded,
        label: cleanLabel,
        color: kBadgeGreen,
        bgColor: kSurfaceMuted,
      ));
    }

    // 4. Các huy hiệu đề xuất khác (đã lọc bỏ trùng lặp và không phù hợp)
    if (res.recommendation?.badges != null) {
      final renderedRecBadges = <String>{};
      for (final rawBadge in res.recommendation!.badges) {
        final b = rawBadge.trim();
        final lower = b.toLowerCase();
        final normalized = _normalizeBadgeKey(b);

        if (normalized.isEmpty) continue;
        if (_isExcludedRecommendationBadge(b)) continue;
        if (lower.contains('bán chạy') || lower.contains('best seller')) continue;
        if (lower.contains('attp') && existingLicenses.any((l) => l.contains('attp'))) continue;
        if (existingLicenses.contains(normalized)) continue;
        if (!renderedRecBadges.add(normalized)) continue;

        IconData badgeIcon = Icons.auto_awesome_rounded;
        Color badgeColor = kPrimary;
        Color badgeBg = kPrimarySoft;
        String label = b;

        if (b.startsWith('✨')) {
          label = b.replaceAll('✨', '').trim();
          badgeIcon = Icons.auto_awesome_rounded;
          badgeColor = kAmberGold;
          badgeBg = kAmberSoftBg;
        }

        badgeWidgets.add(_buildSemanticBadge(
          icon: badgeIcon,
          label: label,
          color: badgeColor,
          bgColor: badgeBg,
        ));
      }
    }

    if (badgeWidgets.isEmpty) return const SizedBox.shrink();

    return Wrap(
      spacing: 8,
      runSpacing: 6,
      children: badgeWidgets,
    );
  }

  Widget _buildInfoRow(IconData icon, String text, {VoidCallback? onTap}) {
    final content = Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 2),
          child: Icon(icon, size: 16, color: onTap != null ? kPrimary : kTextSecondary),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            text,
            style: appFont(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: onTap != null ? kTextDark : kTextBody,
              height: 1.35,
            ),
            softWrap: true,
          ),
        ),
      ],
    );

    if (onTap != null) {
      return InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(8),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 2),
          child: content,
        ),
      );
    }
    return content;
  }

  Widget _buildSheetMacroRow(
    String label,
    String value,
    Color color, {
    double? ratio,
  }) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          children: [
            Container(
              width: 8,
              height: 8,
              decoration: BoxDecoration(color: color, shape: BoxShape.circle),
            ),
            const SizedBox(width: 6),
            Expanded(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: const Color(0xFF475569),
                ),
              ),
            ),
            const SizedBox(width: 6),
            Text(
              value,
              maxLines: 1,
              style: appFont(
                fontSize: 13,
                fontWeight: FontWeight.w700,
                color: const Color(0xFF0F172A),
              ),
            ),
          ],
        ),
        if (ratio != null) ...[
          const SizedBox(height: 3),
          AnimatedProgressBar(
            value: ratio,
            height: 3,
            backgroundColor: const Color(0xFFE2E8F0),
            fillColor: color,
          ),
        ],
      ],
    );
  }

  void _onDishTap(Dish dish) {
    PreferenceTracker.instance.recordDishClick(
      dish,
      api: widget.api,
      userId: _currentUser?.id,
    );
    showEditorialSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        final macro = dish.macroEstimate;
        final shares = macro == null
            ? null
            : DisplayFormat.normalizedMacroShares(
                carbsPct: macro.carbsPct,
                proteinPct: macro.proteinPct,
                fatPct: macro.fatPct,
              );
        final calLabel = DisplayFormat.caloriesDisplay(dish.calories);
        final isVi = AppLanguage.instance.isVietnamese;

        return StatefulBuilder(
          builder: (sheetCtx, setModalState) {
            final isFav = _favDishIds.contains(dish.id);
            return SafeArea(
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  maxHeight: MediaQuery.sizeOf(sheetCtx).height * 0.85,
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Padding(
                      padding: const EdgeInsets.only(top: 12, bottom: 12),
                      child: Center(
                        child: Container(
                          width: 40,
                          height: 4,
                          decoration: BoxDecoration(
                            color: const Color(0xFFCBD5E1),
                            borderRadius: BorderRadius.circular(2),
                          ),
                        ),
                      ),
                    ),
                    Flexible(
                      child: SingleChildScrollView(
                        key: const ValueKey('detail_dish_sheet_scroll'),
                        padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        EditorialImage(
                          imageUrl: dish.imageUrl,
                          width: 64,
                          height: 64,
                          borderRadius: BorderRadius.circular(14),
                          semanticLabel: dish.displayName,
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                dish.displayName,
                                softWrap: true,
                                style: appFont(
                                  fontSize: 18,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFF0F172A),
                                  height: 1.25,
                                ),
                              ),
                              const SizedBox(height: 5),
                              Wrap(
                                spacing: 8,
                                runSpacing: 4,
                                crossAxisAlignment: WrapCrossAlignment.center,
                                children: [
                                  Text(
                                    _formatCurrency(dish.price),
                                    style: appFont(
                                      fontSize: 16,
                                      fontWeight: FontWeight.w700,
                                      color: kPrimaryTeal,
                                    ),
                                  ),
                                  if (calLabel != null)
                                    Container(
                                      key: const ValueKey('detail_dish_calories_badge'),
                                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                      decoration: BoxDecoration(
                                        color: const Color(0xFFFFF7ED),
                                        borderRadius: BorderRadius.circular(8),
                                        border: Border.all(color: const Color(0xFFFED7AA)),
                                      ),
                                      child: Row(
                                        mainAxisSize: MainAxisSize.min,
                                        children: [
                                          const Icon(
                                            Icons.local_fire_department_rounded,
                                            size: 13.5,
                                            color: Color(0xFFEA580C),
                                          ),
                                          const SizedBox(width: 3),
                                          Text(
                                            calLabel,
                                            style: appFont(
                                              fontSize: 12,
                                              fontWeight: FontWeight.w700,
                                              color: const Color(0xFFC2410C),
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                ],
                              ),
                            ],
                          ),
                        ),
                        IconButton(
                          key: ValueKey('sheet_fav_dish_${dish.id}'),
                          visualDensity: VisualDensity.compact,
                          icon: AnimatedFavoriteHeart(
                            isFavorite: isFav,
                            size: 23,
                            activeColor: Colors.red,
                            inactiveColor: const Color(0xFF94A3B8),
                          ),
                          onPressed: () async {
                            await _toggleDishFavourite(dish);
                            setModalState(() {});
                          },
                        ),
                      ],
                    ),
                    if (dish.displayDescription != null && dish.displayDescription!.isNotEmpty) ...[
                      const SizedBox(height: 10),
                      Text(
                        dish.displayDescription!,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: appFont(
                          fontSize: 13,
                          color: const Color(0xFF475569),
                          height: 1.35,
                        ),
                      ),
                    ],
                    if (macro != null && shares != null) ...[
                      const SizedBox(height: 12),
                      StaggeredFadeSlide(
                        index: 0,
                        child: Container(
                          key: const ValueKey('detail_dish_macro_donut_card'),
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF8FAFC),
                            borderRadius: BorderRadius.circular(14),
                            border: Border.all(color: const Color(0xFFE2E8F0)),
                          ),
                          child: Row(
                            children: [
                              SizedBox(
                                width: 62,
                                height: 62,
                                child: PieChart(
                                  duration: AppAnimationConfig.scaled(
                                    context,
                                    const Duration(milliseconds: 350),
                                  ),
                                  PieChartData(
                                    sectionsSpace: 2,
                                    centerSpaceRadius: 16,
                                    sections: [
                                      if (shares[1] > 0.01)
                                        PieChartSectionData(
                                          value: shares[1],
                                          color: kMacroProtein,
                                          radius: 11.5,
                                          showTitle: false,
                                        ),
                                      if (shares[0] > 0.01)
                                        PieChartSectionData(
                                          value: shares[0],
                                          color: kMacroCarbs,
                                          radius: 11.5,
                                          showTitle: false,
                                        ),
                                      if (shares[2] > 0.01)
                                        PieChartSectionData(
                                          value: shares[2],
                                          color: kMacroFat,
                                          radius: 11.5,
                                          showTitle: false,
                                        ),
                                    ],
                                  ),
                                ),
                              ),
                              const SizedBox(width: 14),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    StaggeredFadeSlide(
                                      index: 0,
                                      child: _buildSheetMacroRow(
                                        isVi ? 'Đạm' : 'Protein',
                                        '${macro.proteinG}g (${macro.proteinPct}%)',
                                        kMacroProtein,
                                        ratio: macro.proteinPct / 100.0,
                                      ),
                                    ),
                                    const SizedBox(height: 4),
                                    StaggeredFadeSlide(
                                      index: 1,
                                      child: _buildSheetMacroRow(
                                        isVi ? 'Tinh bột' : 'Carbs',
                                        '${macro.carbsG}g (${macro.carbsPct}%)',
                                        kMacroCarbs,
                                        ratio: macro.carbsPct / 100.0,
                                      ),
                                    ),
                                    const SizedBox(height: 4),
                                    StaggeredFadeSlide(
                                      index: 2,
                                      child: _buildSheetMacroRow(
                                        isVi ? 'Béo' : 'Fat',
                                        '${macro.fatG}g (${macro.fatPct}%)',
                                        kMacroFat,
                                        ratio: macro.fatPct / 100.0,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                    if (dish.allergens.isNotEmpty) ...[
                      const SizedBox(height: 10),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFFFBEB),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: const Color(0xFFFDE68A)),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.warning_amber_rounded, size: 16, color: Color(0xFFD97706)),
                            const SizedBox(width: 6),
                            Expanded(
                              child: Text(
                                '${'Cảnh báo dị ứng thực phẩm'}: ${dish.allergens.map(DisplayFormat.allergyItemLabel).join(", ")}',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: appFont(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFF92400E),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                    if (dish.ingredients.isNotEmpty) ...[
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        children: dish.ingredients
                            .map((ing) => Chip(
                                  visualDensity: VisualDensity.compact,
                                  materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  label: Text(DisplayFormat.ingredientLabel(ing), style: const TextStyle(fontSize: 12)),
                                  backgroundColor: const Color(0xFFF0FDF4),
                                  side: const BorderSide(color: Color(0xFFDCFCE7)),
                                ))
                            .toList(),
                      ),
                    ],
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  Widget _buildMenuItem(Dish dish) {
    return PressableScale(
      scale: 0.98,
      child: InkWell(
        onTap: () => _onDishTap(dish),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
          decoration: const BoxDecoration(
            border: Border(bottom: BorderSide(color: Color(0xFFF1F5F9), width: 1)),
          ),
          child: Row(
            children: [
              // Ảnh món tròn bo góc
              EditorialImage(
                imageUrl: dish.imageUrl,
                width: 68,
                height: 68,
                borderRadius: BorderRadius.circular(14),
                fallbackIcon: Icons.ramen_dining_outlined,
                semanticLabel: dish.displayName,
              ),
              const SizedBox(width: 14),
              // Tên món (calo chỉ hiển thị khi bấm xem chi tiết món)
              Expanded(
                child: Text(
                  dish.displayName,
                  softWrap: true,
                  style: appFont(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: const Color(0xFF0F2423),
                    height: 1.3,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              // Giá tiền
              Text(
                _formatCurrency(dish.price),
                style: appFont(
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                  color: const Color(0xFF0F2423),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ============================================================================
// NHÓM 8: DELEGATE THANH ĐIỀU HƯỚNG TAB (SLIVER APP BAR DELEGATE)
// ============================================================================
class _SliverAppBarDelegate extends SliverPersistentHeaderDelegate {
  final TabBar tabBar;
  _SliverAppBarDelegate(this.tabBar);

  @override
  double get minExtent => tabBar.preferredSize.height;
  @override
  double get maxExtent => tabBar.preferredSize.height;

  @override
  Widget build(BuildContext context, double shrinkOffset, bool overlapsContent) {
    return Container(
      color: Colors.white,
      child: tabBar,
    );
  }

  @override
  bool shouldRebuild(_SliverAppBarDelegate oldDelegate) => false;
}
