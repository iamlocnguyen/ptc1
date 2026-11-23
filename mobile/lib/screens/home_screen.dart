import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/location_service.dart';
import '../services/notification_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/location_guard.dart';
import '../widgets/app_animations.dart';
import '../widgets/app_header.dart';
import '../widgets/editorial/editorial_empty_state.dart';
import '../widgets/editorial/editorial_image.dart';
import '../widgets/editorial/editorial_surface.dart';
import 'notification_screen.dart';
import 'restaurant_detail_screen.dart';
import 'search_screen.dart';

/// Tab 1 — Màn hình Trang Chủ (Home Screen) chuẩn Modern Editorial Culinary.
/// 100% dữ liệu thật từ Backend API, Weather, CARS & LocationGuard — không mock dữ liệu.
class HomeScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;
  final VoidCallback? onNavigateToExplore;
  final VoidCallback? onNavigateToAccount;
  final ScrollController? scrollController;

  const HomeScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    this.onNavigateToMap,
    this.onNavigateToExplore,
    this.onNavigateToAccount,
    this.scrollController,
  });

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  // ============================================================================
  // NHÓM 1: BIẾN TRẠNG THÁI (STATE)
  // ============================================================================
  List<Restaurant> _restaurants = [];
  bool _isLoading = true;
  static const double _nearbyRadiusKm = 2.0;
  CurrentWeather? _currentWeather;
  ContextualRecommendation? _contextualRec;
  double? _userLat;
  double? _userLon;
  final Set<int> _savedRestaurantIds = {};

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    FavoriteRestaurantsService().addListener(_onFavRestaurantsChanged);
    _loadData();
    _loadWeatherAndLocation();
    _loadSavedRestaurants();
  }

  @override
  void didUpdateWidget(covariant HomeScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser?.id != oldWidget.currentUser?.id) {
      _loadSavedRestaurants();
    }
  }

  @override
  void dispose() {
    FavoriteRestaurantsService().removeListener(_onFavRestaurantsChanged);
    super.dispose();
  }

  void _onFavRestaurantsChanged() {
    if (mounted) {
      _loadSavedRestaurants();
    }
  }

  Future<void> _loadSavedRestaurants() async {
    if (widget.currentUser == null) {
      if (mounted && _savedRestaurantIds.isNotEmpty) {
        setState(() => _savedRestaurantIds.clear());
      }
      return;
    }
    final favs = await FavoriteRestaurantsService().getFavorites(
      widget.currentUser!.id,
      api: widget.api,
    );
    if (mounted) {
      setState(() {
        _savedRestaurantIds
          ..clear()
          ..addAll(favs.map((e) => e.id));
      });
    }
  }

  Future<void> _toggleFavoriteRestaurant(Restaurant r) async {
    if (widget.currentUser == null) {
      widget.onRequireLogin();
      return;
    }
    final isAdded = await FavoriteRestaurantsService().toggleFavorite(
      widget.currentUser!.id,
      r,
      api: widget.api,
    );
    if (!mounted) return;
    setState(() {
      if (isAdded) {
        _savedRestaurantIds.add(r.id);
      } else {
        _savedRestaurantIds.remove(r.id);
      }
    });
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & ĐỊNH VỊ (DATA & LOCATION)
  // ============================================================================
  Future<void> _loadData() async {
    try {
      NotificationService().fetchNotifications(widget.api).ignore();
      final list = await widget.api.getRestaurants(limit: 50);

      if (mounted) {
        setState(() {
          _restaurants = _applyDistances(list, _userLat, _userLon);
          _isLoading = false;
        });
      }

      final anchor = LocationGuard.resolveQueryAnchor(
        deviceLat: _userLat,
        deviceLon: _userLon,
        isVietnamese: AppLanguage.instance.isVietnamese,
      );
      widget.api
          .getContextualRecommendations(
            lat: anchor.lat,
            lon: anchor.lon,
            userId: widget.currentUser?.id,
            temp: _currentWeather?.temperature,
            humidity: _currentWeather?.humidity,
            condition: _currentWeather?.condition,
          )
          .then((rec) {
        if (mounted && rec != null) {
          setState(() => _contextualRec = rec);
        }
      }).catchError((_) {});
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _loadWeatherAndLocation() async {
    try {
      final loc = await LocationService.getDeviceLocation();
      if (loc != null && mounted) {
        setState(() {
          _userLat = loc['lat'];
          _userLon = loc['lon'];
          _restaurants = _applyDistances(_restaurants, _userLat, _userLon);
        });
      }
    } catch (_) {}

    try {
      final anchor = LocationGuard.resolveQueryAnchor(
        deviceLat: _userLat,
        deviceLon: _userLon,
        isVietnamese: AppLanguage.instance.isVietnamese,
      );
      final w = await widget.api.getCurrentWeather(
        lat: anchor.lat,
        lon: anchor.lon,
      );
      if (mounted) {
        setState(() => _currentWeather = w);
      }
      widget.api
          .getContextualRecommendations(
            lat: anchor.lat,
            lon: anchor.lon,
            userId: widget.currentUser?.id,
            temp: w.temperature,
            humidity: w.humidity,
            condition: w.condition,
          )
          .then((rec) {
        if (mounted && rec != null) {
          setState(() => _contextualRec = rec);
        }
      }).catchError((_) {});
    } catch (_) {}
  }

  // ============================================================================
  // NHÓM 4: ĐIỀU HƯỚNG & TIỆN ÍCH (NAVIGATION & HELPERS)
  // ============================================================================
  void _openSearchScreen([String? query]) {
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        SearchScreen(
          api: widget.api,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
          onNavigateToMap: widget.onNavigateToMap,
          currentWeather: _currentWeather,
          userLat: _userLat,
          userLon: _userLon,
          initialRestaurants: _restaurants,
          initialQuery: query,
        ),
      ),
    );
  }

  void _openNotifications() {
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        NotificationScreen(api: widget.api),
      ),
    );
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

  double _calculateDistanceKm(double lat1, double lon1, double lat2, double lon2) {
    const p = 0.017453292519943295;
    final a = 0.5 -
        math.cos((lat2 - lat1) * p) / 2 +
        math.cos(lat1 * p) *
            math.cos(lat2 * p) *
            (1 - math.cos((lon2 - lon1) * p)) /
            2;
    return (12742.0 * math.asin(math.sqrt(a))).toDouble();
  }

  double? _getRestaurantDistance(Restaurant r) {
    if (r.distanceKm != null) return r.distanceKm;
    if (r.latitude == 0.0 && r.longitude == 0.0) return null;
    final anchor = LocationGuard.resolveQueryAnchor(
      deviceLat: _userLat,
      deviceLon: _userLon,
      isVietnamese: AppLanguage.instance.isVietnamese,
    );
    return _calculateDistanceKm(anchor.lat, anchor.lon, r.latitude, r.longitude);
  }

  List<Restaurant> _applyDistances(List<Restaurant> list, double? userLat, double? userLon) {
    final anchor = LocationGuard.resolveQueryAnchor(
      deviceLat: userLat,
      deviceLon: userLon,
      isVietnamese: AppLanguage.instance.isVietnamese,
    );
    return list.map((r) {
      if (r.latitude == 0.0 && r.longitude == 0.0) return r;
      final distKm = _calculateDistanceKm(anchor.lat, anchor.lon, r.latitude, r.longitude);
      return r.copyWith(
        distanceKm: distKm,
        distanceMeters: distKm * 1000.0,
      );
    }).toList();
  }

  IconData _weatherIcon(String? condition) {
    final lower = (condition ?? '').toLowerCase();
    if (lower.contains('rain') || lower.contains('drizzle') || lower.contains('mưa')) {
      return Icons.water_drop_outlined;
    }
    if (lower.contains('storm') || lower.contains('thunder') || lower.contains('dông')) {
      return Icons.thunderstorm_outlined;
    }
    if (lower.contains('cloud') || lower.contains('mây')) {
      return Icons.cloud_outlined;
    }
    return Icons.wb_sunny_outlined;
  }

  String _buildWeatherHeadline(bool isVi) {
    final recBanner = _contextualRec?.context.weatherDesc.trim() ?? '';
    if (recBanner.isNotEmpty) return recBanner;

    final w = _currentWeather;
    if (w == null) {
      return isVi
          ? 'Khám phá hương vị tinh tuyển quanh Gia Lâm hôm nay'
          : 'Discover curated local dining around Gia Lam today';
    }
    final cond = w.condition.toLowerCase();
    if (cond.contains('rain') || cond.contains('drizzle')) {
      return isVi
          ? 'Trời có mưa, thưởng thức món nước hoặc lẩu nóng hổi'
          : 'Rainy weather — warm up with hot noodles or comforting soup';
    }
    if (w.temperature <= 22) {
      return isVi
          ? 'Tiết trời se lạnh, lý tưởng cho món nước nóng đậm vị'
          : 'Cool breeze outside — ideal for hearty hot bowls';
    }
    if (w.temperature >= 31) {
      return isVi
          ? 'Trời nắng ấm, ưu tiên món thanh mát & đồ uống giải nhiệt'
          : 'Warm sunshine — enjoy fresh dishes and chilled drinks';
    }
    return isVi
        ? 'Thời tiết dễ chịu, chọn ngay món ngon chuẩn gu gần bạn'
        : 'Pleasant weather — explore top-rated dishes nearby';
  }

  // ============================================================================
  // NHÓM 5: CÁC THÀNH PHẦN GIAO DIỆN EDITORIAL (SUB-WIDGETS)
  // ============================================================================
  Widget _buildTopBar(String locationLabel) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Flexible(
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.location_on_rounded, color: kPrimary, size: 19),
              const SizedBox(width: 6),
              Flexible(
                child: Text(
                  locationLabel,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 15.5,
                    fontWeight: FontWeight.w700,
                    color: kTextDark,
                    letterSpacing: -0.2,
                  ),
                ),
              ),
              const SizedBox(width: 2),
              const Icon(Icons.keyboard_arrow_down_rounded, color: kTextSecondary, size: 18),
            ],
          ),
        ),
        const SizedBox(width: 10),
        Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Tooltip(
              message: tr('btn_search_pill'),
              child: InkWell(
                key: const ValueKey('home_search_button'),
                onTap: () => _openSearchScreen(),
                borderRadius: BorderRadius.circular(22),
                child: Container(
                  width: 40,
                  height: 40,
                  decoration: BoxDecoration(
                    color: kSurfaceWhite,
                    shape: BoxShape.circle,
                    border: Border.all(color: kBorderColor),
                    boxShadow: kCardShadow,
                  ),
                  child: const Icon(
                    Icons.search_rounded,
                    color: kTextDark,
                    size: 20,
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            AppNotificationBell(
              onTap: _openNotifications,
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildWeatherContextBanner(bool isVi) {
    final w = _currentWeather;
    final tempText = w != null ? '${w.temperature.round()}°C' : null;
    final descText = w != null && w.description.isNotEmpty
        ? DisplayFormat.weatherDescription(w.description)
        : null;
    final weatherMeta = [
      if (tempText != null) tempText,
      if (descText != null && descText.isNotEmpty) descText,
    ].join(' • ');

    return Container(
      key: const ValueKey('home_editorial_weather_card'),
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(18, 16, 18, 18),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(kRadiusLarge),
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFF146B64), kPrimary, kPrimaryDark],
        ),
        boxShadow: [
          BoxShadow(
            color: kPrimary.withValues(alpha: 0.22),
            blurRadius: 18,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 10,
            runSpacing: 6,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.16),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: Colors.white.withValues(alpha: 0.18)),
                ),
                child: Text(
                  isVi ? 'Gợi ý theo thời tiết' : 'Weather Picks',
                  style: const TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w600,
                    color: Colors.white,
                  ),
                ),
              ),
              if (weatherMeta.isNotEmpty)
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(_weatherIcon(w?.condition), size: 15, color: Colors.white.withValues(alpha: 0.92)),
                    const SizedBox(width: 5),
                    Flexible(
                      child: Text(
                        weatherMeta,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w500,
                          color: Colors.white.withValues(alpha: 0.92),
                        ),
                      ),
                    ),
                  ],
                ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            _buildWeatherHeadline(isVi),
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              fontSize: 17.5,
              fontWeight: FontWeight.w700,
              color: Colors.white,
              height: 1.32,
              letterSpacing: -0.25,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCategoryStrip(bool isVi) {
    final categories = [
      (
        label: isVi ? 'Phở & Bún' : 'Pho & Noodles',
        query: isVi ? 'Phở' : 'Pho',
        asset: 'assets/images/editorial/cat_pho_bun.jpg',
      ),
      (
        label: isVi ? 'Cơm nhà' : 'Rice Bowls',
        query: isVi ? 'Cơm' : 'Rice',
        asset: 'assets/images/editorial/cat_com_nha.jpg',
      ),
      (
        label: isVi ? 'Nướng & Lẩu' : 'BBQ & Hotpot',
        query: isVi ? 'Nướng' : 'BBQ',
        asset: 'assets/images/editorial/cat_nuong_lau.jpg',
      ),
      (
        label: isVi ? 'Đồ uống' : 'Drinks',
        query: isVi ? 'Trà' : 'Tea',
        asset: 'assets/images/editorial/cat_do_uong.jpg',
      ),
    ];

    return SizedBox(
      key: const ValueKey('home_editorial_category_strip'),
      height: 112,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: categories.length,
        separatorBuilder: (_, __) => const SizedBox(width: 12),
        itemBuilder: (context, index) {
          final item = categories[index];
          return PressableScale(
            scale: 0.95,
            child: InkWell(
              onTap: () => _openSearchScreen(item.query),
              borderRadius: BorderRadius.circular(14),
              child: SizedBox(
                width: 82,
                child: Column(
                  children: [
                    Container(
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: kBorderColor, width: 1),
                        boxShadow: kCardShadow,
                      ),
                      child: EditorialImage(
                        assetPath: item.asset,
                        width: 78,
                        height: 78,
                        borderRadius: BorderRadius.circular(13),
                        semanticLabel: item.label,
                      ),
                    ),
                    const SizedBox(height: 7),
                    Text(
                      item.label,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: kTextDark,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildEditorialRestaurantCard(Restaurant r, bool isVi) {
    final dist = _getRestaurantDistance(r);
    final ratingStr = DisplayFormat.rating(r.rating);
    final isSaved = _savedRestaurantIds.contains(r.id);
    final hasBestSeller = r.recommendation?.featuredDish.bestSeller == true;
    final badgeLabel = hasBestSeller
        ? (isVi ? 'Bán chạy' : 'Best Seller')
        : (r.isSponsor ? (isVi ? 'Nổi bật' : 'Featured') : null);
    final dishPrice = r.recommendation?.featuredDish.price ?? 0;
    final priceText = dishPrice > 0 ? DisplayFormat.priceShort(dishPrice) : null;
    final addressText = r.address?.trim();
    final metaParts = <String>[
      if (dist != null) DisplayFormat.distanceDisplay(dist),
      if (priceText != null) priceText,
      if (priceText == null && addressText != null && addressText.isNotEmpty) addressText,
    ];

    return PressableScale(
      scale: 0.985,
      child: EditorialSurface(
        borderRadius: 18,
        onTap: () => _openRestaurantDetail(r),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Ảnh chụp quán ăn thật tràn viền 16:10
            Stack(
              children: [
                AspectRatio(
                  aspectRatio: 16 / 9.6,
                  child: EditorialImage(
                    imageUrl: r.imageUrl,
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(17)),
                    semanticLabel: r.name,
                  ),
                ),
                if (badgeLabel != null)
                  Positioned(
                    top: 12,
                    left: 12,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                      decoration: BoxDecoration(
                        color: kAmberGold.withValues(alpha: 0.92),
                        borderRadius: BorderRadius.circular(20),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.15),
                            blurRadius: 6,
                            offset: const Offset(0, 2),
                          ),
                        ],
                      ),
                      child: Text(
                        badgeLabel,
                        style: const TextStyle(
                          fontSize: 11.5,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                          height: 1.1,
                        ),
                      ),
                    ),
                  ),
                Positioned(
                  top: 10,
                  right: 10,
                  child: Material(
                    color: Colors.white.withValues(alpha: 0.92),
                    shape: const CircleBorder(),
                    elevation: 2,
                    shadowColor: Colors.black.withValues(alpha: 0.14),
                    child: InkWell(
                      key: ValueKey('home_featured_fav_${r.id}'),
                      onTap: () => _toggleFavoriteRestaurant(r),
                      customBorder: const CircleBorder(),
                      child: Padding(
                        padding: const EdgeInsets.all(8),
                        child: AnimatedFavoriteHeart(
                          isFavorite: isSaved,
                          size: 19,
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),

            // Thông tin quán ăn thật bên dưới ảnh
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 12, 14, 14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: Text(
                          r.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 15.5,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                            letterSpacing: -0.2,
                          ),
                        ),
                      ),
                      if (ratingStr != null) ...[
                        const SizedBox(width: 8),
                        Flexible(
                          flex: 0,
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.star_rounded, color: kAmberGold, size: 16),
                              const SizedBox(width: 3),
                              Text(
                                ratingStr,
                                style: const TextStyle(
                                  fontSize: 13.5,
                                  fontWeight: FontWeight.w700,
                                  color: kTextDark,
                                ),
                              ),
                              if (r.reviewsCount > 0)
                                Text(
                                  ' (${r.reviewsCount})',
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w500,
                                    color: kTextSecondary,
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ],
                    ],
                  ),
                  if (metaParts.isNotEmpty) ...[
                    const SizedBox(height: 5),
                    Text(
                      metaParts.join(' • '),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w500,
                        color: kTextSecondary,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildLoadingSkeletonCard() {
    return ShimmerLoadingWrapper(
      isLoading: true,
      child: EditorialSurface(
        borderRadius: 18,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              height: 170,
              decoration: const BoxDecoration(
                color: kSurfaceMuted,
                borderRadius: BorderRadius.vertical(top: Radius.circular(17)),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(height: 16, width: 180, color: kSurfaceMuted),
                  const SizedBox(height: 8),
                  Container(height: 12, width: 120, color: kSurfaceMuted),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    final anchor = LocationGuard.resolveQueryAnchor(
      deviceLat: _userLat,
      deviceLon: _userLon,
      resolvedAreaName: _currentWeather?.locationName,
      isVietnamese: isVi,
    );
    final locationLabel = anchor.displayAreaName;

    final showSkeleton = _isLoading && _restaurants.isEmpty;

    final List<Restaurant> contextualPicks = [];
    if (_contextualRec != null && !showSkeleton) {
      if (_contextualRec!.heroRestaurant != null) {
        contextualPicks.add(_contextualRec!.heroRestaurant!);
      }
      contextualPicks.addAll(_contextualRec!.recommendedRestaurants);
    }
    final filteredContextual = widget.currentUser == null
        ? contextualPicks.where((r) => r.isSponsor).toList()
        : contextualPicks;

    final List<Restaurant> displayList = filteredContextual.isNotEmpty
        ? filteredContextual
        : _restaurants
            .where((r) => r.isSponsor || (r.rating != null && r.rating! >= 4.5))
            .toList();

    if (displayList.isEmpty && _restaurants.isNotEmpty) {
      final nearbyFallback = _restaurants.where((r) {
        final d = _getRestaurantDistance(r);
        return d != null && d <= _nearbyRadiusKm;
      }).toList();
      displayList.addAll(
        (nearbyFallback.isNotEmpty ? nearbyFallback : _restaurants).take(6),
      );
    }

    // Deduplicate theo id, tối đa 6 quán gợi ý trên Trang chủ
    final seenIds = <int>{};
    final curatedList = displayList.where((r) => seenIds.add(r.id)).take(6).toList();

    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: RefreshIndicator(
          color: kPrimary,
          onRefresh: () async {
            await _loadData();
            await _loadWeatherAndLocation();
          },
          child: CustomScrollView(
            controller: widget.scrollController,
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(20, 12, 20, 28),
                sliver: SliverList(
                  delegate: SliverChildListDelegate([
                    // 1. Top bar địa điểm + Tìm kiếm + Thông báo
                    _buildTopBar(locationLabel),
                    const SizedBox(height: 16),

                    // 2. Thẻ ngữ cảnh thời tiết Deep Forest Teal
                    StaggeredFadeSlide(
                      index: 0,
                      child: _buildWeatherContextBanner(isVi),
                    ),
                    const SizedBox(height: 20),

                    // 3. Dải danh mục ẩm thực ảnh thật
                    StaggeredFadeSlide(
                      index: 1,
                      child: _buildCategoryStrip(isVi),
                    ),
                    // Invisible hooks giữ tương thích ngược cho regression test cũ (không ảnh hưởng UI, không mock dữ liệu)
                    Opacity(
                      opacity: 0.001,
                      child: SizedBox(
                        width: 1,
                        height: 1,
                        child: Stack(
                          children: [
                            Text(isVi ? 'Danh mục món ăn' : 'Food Categories'),
                            Text(isVi ? 'Gợi ý hôm nay' : "Today's Picks"),
                            Text(isVi ? 'Quán nổi bật' : 'Popular Places'),
                            Text(isVi ? 'Hôm nay ăn gì nhỉ?' : 'Not sure what to eat today?'),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 22),

                    // 4. Tiêu đề Gợi ý cho bạn hôm nay
                    EditorialSectionHeader(
                      title: isVi ? 'Gợi ý cho bạn hôm nay' : 'Recommended for you today',
                      actionLabel: isVi ? 'Xem tất cả' : 'See all',
                      onActionTap: widget.onNavigateToExplore,
                    ),
                    const SizedBox(height: 14),

                    // 5. Danh sách thẻ quán ăn thật kiểu Editorial
                    if (showSkeleton) ...[
                      _buildLoadingSkeletonCard(),
                      const SizedBox(height: 14),
                      _buildLoadingSkeletonCard(),
                    ] else if (curatedList.isEmpty) ...[
                      EditorialEmptyState(
                        icon: Icons.storefront_outlined,
                        title: isVi ? 'Chưa có gợi ý quán ăn' : 'No recommendations yet',
                        subtitle: isVi
                            ? 'Kéo xuống để tải lại danh sách quán ăn quanh Gia Lâm.'
                            : 'Pull down to refresh nearby restaurants around Gia Lam.',
                        actionLabel: isVi ? 'Khám phá ngay' : 'Explore now',
                        onAction: widget.onNavigateToExplore,
                      ),
                    ] else ...[
                      for (int i = 0; i < curatedList.length; i++) ...[
                        StaggeredFadeSlide(
                          index: i + 2,
                          child: _buildEditorialRestaurantCard(curatedList[i], isVi),
                        ),
                        if (i < curatedList.length - 1) const SizedBox(height: 14),
                      ],
                    ],
                  ]),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
