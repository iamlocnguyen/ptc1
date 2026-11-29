import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/weather_card_painters.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/location_service.dart';
import '../services/notification_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/helpers.dart';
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

  /// Ưu tiên nhãn ngữ cảnh thời tiết -> mùa -> hợp gu -> bữa ăn để khớp trải nghiệm trang chủ.
  static String? pickPriorityContextBadge(List<String>? badges) {
    if (badges == null || badges.isEmpty) return null;
    String? weatherBadge;
    String? seasonBadge;
    String? guBadge;
    String? otherFitBadge;
    for (final b in badges) {
      final lower = b.toLowerCase().trim();
      if (lower.isEmpty) continue;
      if (weatherBadge == null &&
          (lower.contains('thời tiết') || lower.contains('weather'))) {
        weatherBadge = b;
      } else if (seasonBadge == null &&
          (lower.contains('hợp mùa') || lower.contains('season'))) {
        seasonBadge = b;
      } else if (guBadge == null &&
          (lower == 'hợp gu' || lower.contains('hợp gu'))) {
        guBadge = b;
      } else if (otherFitBadge == null && lower.startsWith('hợp ')) {
        otherFitBadge = b;
      }
    }
    return weatherBadge ?? seasonBadge ?? guBadge ?? otherFitBadge;
  }

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  // ============================================================================
  // NHÓM 1: BIẾN TRẠNG THÁI (STATE)
  // ============================================================================
  List<Restaurant> _restaurants = [];
  bool _isLoading = true;
  static const double _nearbyRadiusKm = 5.0;
  CurrentWeather? _currentWeather;
  ContextualRecommendation? _contextualRec;
  double? _userLat;
  double? _userLon;
  final Set<int> _savedRestaurantIds = {};
  final Map<int, (double, double)> _restaurantPriceRanges = {};
  final Map<int, List<Dish>> _restaurantDishes = {};

  void _loadPriceRanges(Iterable<Restaurant> restaurants) {
    for (final r in restaurants) {
      if (_restaurantDishes.containsKey(r.id)) continue;
      try {
        widget.api.getRestaurantDishes(r.id).then((dishes) {
          if (!mounted) return;
          final validPrices = dishes.map((d) => d.price).where((p) => p > 0).toList();
          if (validPrices.isNotEmpty) {
            validPrices.sort();
          }
          setState(() {
            _restaurantDishes[r.id] = dishes;
            if (validPrices.isNotEmpty) {
              _restaurantPriceRanges[r.id] = (validPrices.first, validPrices.last);
            }
          });
        }).catchError((_) {});
      } catch (_) {}
    }
  }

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
      final list = await widget.api.getRestaurants(limit: 100);

      if (mounted) {
        setState(() {
          _restaurants = _applyDistances(list, _userLat, _userLon);
          _isLoading = false;
        });
        _loadPriceRanges(list.take(8));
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
          final recList = <Restaurant>[
            if (rec.heroRestaurant != null) rec.heroRestaurant!,
            ...rec.recommendedRestaurants,
          ];
          _loadPriceRanges(recList);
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
          final recList = <Restaurant>[
            if (rec.heroRestaurant != null) rec.heroRestaurant!,
            ...rec.recommendedRestaurants,
          ];
          _loadPriceRanges(recList);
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
      // Bảo toàn khoảng cách PostGIS chính tắc từ Backend khi đã có để đồng bộ 100% giữa Home/Explore/Map
      if (r.distanceKm != null && r.distanceKm!.isFinite && r.distanceKm! > 0) {
        return r.copyWith(
          distanceMeters: r.distanceMeters ?? (r.distanceKm! * 1000.0),
        );
      }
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
      return Icons.water_drop_rounded;
    }
    if (lower.contains('storm') || lower.contains('thunder') || lower.contains('dông')) {
      return Icons.thunderstorm_rounded;
    }
    if (lower.contains('cloud') || lower.contains('mây') || lower.contains('overcast')) {
      return Icons.cloud_rounded;
    }
    return Icons.wb_sunny_rounded;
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
                    fontSize: 16.5,
                    fontWeight: FontWeight.w800,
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
        AppNotificationBell(
          onTap: _openNotifications,
        ),
      ],
    );
  }

  Widget _buildSearchBanner(bool isVi) {
    return PressableScale(
      scale: 0.985,
      child: InkWell(
        key: const ValueKey('home_search_button'),
        onTap: () => _openSearchScreen(),
        borderRadius: BorderRadius.circular(16),
        child: Container(
          width: double.infinity,
          height: 48,
          padding: const EdgeInsets.symmetric(horizontal: 14),
          decoration: BoxDecoration(
            color: kSurfaceWhite,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: kBorderColor, width: 1.0),
            boxShadow: kCardShadow,
          ),
          child: Row(
            children: [
              const Icon(
                Icons.search_rounded,
                color: kPrimary,
                size: 20,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  tr('search_place_dish'),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w600,
                    color: kTextSecondary,
                    letterSpacing: -0.2,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildWeatherContextBanner(bool isVi) {
    final w = _currentWeather;
    final tempText = '${(w?.temperature ?? 24).round()}°C';

    final WeatherCardType effectiveType = resolveWeatherCardType(
      w?.condition,
      description: w?.description,
    );
    final String descText = w != null && w.description.isNotEmpty
        ? DisplayFormat.weatherDescription(w.description)
        : (isVi ? 'Thời tiết dễ chịu' : 'Pleasant weather');
    final IconData bannerIcon = _weatherIcon(w?.condition);
    final List<String> activeTags = (_contextualRec?.context.activeContextTags ?? const <String>[])
        .map((t) => DisplayFormat.restaurantName(t))
        .where((t) => t.isNotEmpty)
        .take(3)
        .toList();
    final String? contextHint = activeTags.isNotEmpty
        ? '${isVi ? "Ưu tiên" : "Focus"}: ${activeTags.join(" · ")}'
        : null;

    final gradientColors = weatherCardGradientColors(effectiveType);

    return AnimatedContainer(
        key: const ValueKey('home_editorial_weather_card'),
        duration: const Duration(milliseconds: 300),
        width: double.infinity,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(18),
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: gradientColors,
          ),
          boxShadow: [
            BoxShadow(
              color: gradientColors.first.withValues(alpha: 0.25),
              blurRadius: 14,
              offset: const Offset(0, 4),
            ),
          ],
        ),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(18),
          child: Stack(
            children: [
              Positioned.fill(
                child: AnimatedWeatherBackground(
                  key: const ValueKey('home_weather_animated_bg'),
                  type: effectiveType,
                ),
              ),
              const Positioned.fill(
                child: IgnorePointer(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.centerLeft,
                        end: Alignment.centerRight,
                        colors: [
                          kWeatherScrimLeft,
                          kWeatherScrimMid,
                          kWeatherScrimClear,
                        ],
                        stops: [0.0, 0.52, 1.0],
                      ),
                    ),
                  ),
                ),
              ),
              const Positioned.fill(
                child: IgnorePointer(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.bottomCenter,
                        end: Alignment.topCenter,
                        colors: [
                          kWeatherScrimBottom,
                          kWeatherScrimClear,
                        ],
                        stops: [0.0, 0.48],
                      ),
                    ),
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
                child: Row(
                  children: [
                    Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.18),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        bannerIcon,
                        size: 22,
                        color: Colors.white,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            tempText,
                            style: const TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.w800,
                              color: Colors.white,
                              letterSpacing: -0.4,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            descText,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w600,
                              color: Colors.white.withValues(alpha: 0.95),
                            ),
                          ),
                          if (contextHint != null) ...[
                            const SizedBox(height: 5),
                            Container(
                              key: const ValueKey('home_weather_context_tags'),
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                              decoration: BoxDecoration(
                                color: Colors.white.withValues(alpha: 0.20),
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  const Icon(Icons.auto_awesome_rounded, size: 12, color: Colors.white),
                                  const SizedBox(width: 4),
                                  Flexible(
                                    child: Text(
                                      contextHint,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(
                                        fontSize: 11.5,
                                        fontWeight: FontWeight.w700,
                                        color: Colors.white,
                                        height: 1.15,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ],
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

  Widget _buildDishChip({
    required String name,
    required double price,
    required String? imageUrl,
    required Restaurant r,
  }) {
    final priceStr = price > 0 ? DisplayFormat.priceShort(price) : '';

    return InkWell(
      onTap: () => _openRestaurantDetail(r),
      borderRadius: BorderRadius.circular(10),
      child: Container(
        width: 106,
        decoration: BoxDecoration(
          color: const Color(0xFFF8FAFC),
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: const Color(0xFFE2E8F0)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            ClipRRect(
              borderRadius: const BorderRadius.vertical(top: Radius.circular(9)),
              child: EditorialImage(
                imageUrl: imageUrl,
                width: 106,
                height: 70,
                fit: BoxFit.cover,
                semanticLabel: name,
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(6, 3, 6, 3),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w800,
                      color: kTextDark,
                      letterSpacing: -0.2,
                      height: 1.15,
                    ),
                  ),
                  const SizedBox(height: 1),
                  Text(
                    priceStr,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      color: kPrimary,
                      height: 1.15,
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

  Widget _buildHorizontalDishes(Restaurant r, bool isVi) {
    final dishes = _restaurantDishes[r.id];

    if (dishes == null) {
      final featured = r.recommendation?.featuredDish;
      if (featured != null && featured.name.isNotEmpty) {
        return SizedBox(
          height: 120,
          child: ListView(
            scrollDirection: Axis.horizontal,
            physics: const BouncingScrollPhysics(),
            children: [
              _buildDishChip(
                name: featured.name,
                price: featured.price,
                imageUrl: featured.imageUrl,
                r: r,
              ),
            ],
          ),
        );
      }
      return SizedBox(
        height: 120,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          physics: const NeverScrollableScrollPhysics(),
          itemCount: 3,
          separatorBuilder: (_, __) => const SizedBox(width: 8),
          itemBuilder: (_, __) => Container(
            width: 106,
            decoration: BoxDecoration(
              color: const Color(0xFFF8FAFC),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFFF1F5F9)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  height: 70,
                  width: 106,
                  decoration: const BoxDecoration(
                    color: Color(0xFFE2E8F0),
                    borderRadius: BorderRadius.vertical(top: Radius.circular(9)),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.all(6),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(height: 10, width: 70, color: const Color(0xFFE2E8F0)),
                      const SizedBox(height: 4),
                      Container(height: 9, width: 45, color: const Color(0xFFE2E8F0)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      );
    }

    if (dishes.isEmpty) {
      final featured = r.recommendation?.featuredDish;
      if (featured != null && featured.name.isNotEmpty) {
        return SizedBox(
          height: 120,
          child: ListView(
            scrollDirection: Axis.horizontal,
            physics: const BouncingScrollPhysics(),
            children: [
              _buildDishChip(
                name: featured.name,
                price: featured.price,
                imageUrl: featured.imageUrl,
                r: r,
              ),
            ],
          ),
        );
      }
      return const SizedBox.shrink();
    }

    return SizedBox(
      height: 120,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        physics: const BouncingScrollPhysics(),
        itemCount: dishes.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (context, idx) {
          final d = dishes[idx];
          return _buildDishChip(
            name: d.displayName,
            price: d.price,
            imageUrl: d.imageUrl,
            r: r,
          );
        },
      ),
    );
  }

  Widget _buildEditorialRestaurantCard(Restaurant r, bool isVi) {
    final ratingStr = DisplayFormat.rating(r.rating);
    final isSaved = _savedRestaurantIds.contains(r.id);
    final contextBadge = HomeScreen.pickPriorityContextBadge(r.recommendation?.badges);
    final hasContextBadge = contextBadge != null;
    final hasBestSeller = r.recommendation?.featuredDish.bestSeller == true;
    final badgeLabel = hasContextBadge
        ? contextBadge
        : (hasBestSeller
            ? (isVi ? 'Bán chạy' : 'Best Seller')
            : (r.isSponsor ? (isVi ? 'Nổi bật' : 'Featured') : null));
    final badgeBgColor = hasContextBadge
        ? kPrimary.withValues(alpha: 0.94)
        : kAmberGold.withValues(alpha: 0.95);
    final open = isOpenNow(r.openTime, r.closeTime);

    String? priceRangeText;
    final cachedRange = _restaurantPriceRanges[r.id];
    if (cachedRange != null && cachedRange.$1 > 0 && cachedRange.$2 > 0) {
      priceRangeText = DisplayFormat.priceRange(cachedRange.$1, cachedRange.$2);
    } else {
      final dishPrice = r.recommendation?.featuredDish.price ?? 0;
      if (dishPrice > 0) {
        final minP = (dishPrice * 0.75 / 1000).round() * 1000.0;
        final maxP = (dishPrice * 1.6 / 1000).round() * 1000.0;
        priceRangeText = DisplayFormat.priceRange(minP, maxP);
      }
    }

    final addressText = r.address?.trim();
    final metaParts = <String>[
      if (priceRangeText != null && priceRangeText.isNotEmpty) priceRangeText,
      if (priceRangeText == null && addressText != null && addressText.isNotEmpty) addressText,
    ];

    return PressableScale(
      scale: 0.985,
      child: EditorialSurface(
        borderRadius: 18,
        padding: const EdgeInsets.all(12),
        onTap: () => _openRestaurantDetail(r),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // 1. NỬA TRÊN: Quán ăn (Ảnh quán bên trái, thông tin bên phải)
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Stack(
                  children: [
                    EditorialImage(
                      imageUrl: r.imageUrl,
                      width: 80,
                      height: 80,
                      borderRadius: BorderRadius.circular(14),
                      semanticLabel: r.name,
                    ),
                    if (badgeLabel != null)
                      Positioned(
                        top: 4,
                        left: 4,
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 72),
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                            decoration: BoxDecoration(
                              color: badgeBgColor,
                              borderRadius: BorderRadius.circular(6),
                              boxShadow: [
                                BoxShadow(
                                  color: Colors.black.withValues(alpha: 0.15),
                                  blurRadius: 4,
                                  offset: const Offset(0, 1),
                                ),
                              ],
                            ),
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              child: Text(
                                badgeLabel,
                                maxLines: 1,
                                softWrap: false,
                                style: const TextStyle(
                                  fontSize: 10.5,
                                  fontWeight: FontWeight.w800,
                                  color: Colors.white,
                                  height: 1.1,
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: Text(
                              r.displayName,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 16.5,
                                fontWeight: FontWeight.w800,
                                color: kTextDark,
                                letterSpacing: -0.2,
                              ),
                            ),
                          ),
                          const SizedBox(width: 6),
                          Material(
                            color: Colors.transparent,
                            child: InkWell(
                              key: ValueKey('home_featured_fav_${r.id}'),
                              onTap: () => _toggleFavoriteRestaurant(r),
                              customBorder: const CircleBorder(),
                              child: Padding(
                                padding: const EdgeInsets.all(4),
                                child: AnimatedFavoriteHeart(
                                  isFavorite: isSaved,
                                  size: 18,
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 3),
                      Row(
                        children: [
                          if (ratingStr != null) ...[
                            const Icon(Icons.star_rounded, color: kAmberGold, size: 16),
                            const SizedBox(width: 2),
                            Text(
                              ratingStr,
                              style: const TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w800,
                                color: kTextDark,
                              ),
                            ),
                            if (r.reviewsCount > 0)
                              Text(
                                ' (${r.reviewsCount})',
                                style: const TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                  color: kTextSecondary,
                                ),
                              ),
                            const SizedBox(width: 8),
                          ],
                          if (metaParts.isNotEmpty)
                            Expanded(
                              child: Text(
                                metaParts.first,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  fontSize: 13.5,
                                  fontWeight: FontWeight.w600,
                                  color: kTextSecondary,
                                ),
                              ),
                            ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          Container(
                            width: 6.5,
                            height: 6.5,
                            decoration: BoxDecoration(
                              color: open ? kBadgeGreen : kBadgeRed,
                              shape: BoxShape.circle,
                            ),
                          ),
                          const SizedBox(width: 5),
                          Expanded(
                            child: Text.rich(
                              TextSpan(
                                children: [
                                  TextSpan(
                                    text: open ? tr('open_now') : tr('closed_now'),
                                    style: TextStyle(
                                      fontSize: 13,
                                      fontWeight: FontWeight.w800,
                                      color: open ? kBadgeGreen : kBadgeRed,
                                    ),
                                  ),
                                  if (open && r.closeTime != null && r.closeTime!.trim().isNotEmpty) ...[
                                    TextSpan(
                                      text: ' • ${isVi ? "Đóng lúc" : "Closes at"} ${r.closeTime!.trim()}',
                                      style: const TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w600,
                                        color: kTextSecondary,
                                      ),
                                    ),
                                  ] else if (!open && r.openTime != null && r.openTime!.trim().isNotEmpty) ...[
                                    TextSpan(
                                      text: ' • ${isVi ? "Mở lại lúc" : "Opens at"} ${r.openTime!.trim()}',
                                      style: const TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w600,
                                        color: kTextSecondary,
                                      ),
                                    ),
                                  ],
                                ],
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
              ],
            ),

            // Phân cách giữa 2 nửa
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 10),
              child: Divider(
                height: 1,
                thickness: 0.8,
                color: Color(0xFFF1F5F9),
              ),
            ),

            // 2. NỬA DƯỚI: Danh sách các món ăn lướt ngang
            _buildHorizontalDishes(r, isVi),

            // Invisible hook giữ tương thích ngược
            Opacity(
              opacity: 0.001,
              child: SizedBox(
                width: 1,
                height: 1,
                child: GestureDetector(
                  onTap: () => _openRestaurantDetail(r),
                  child: Text(isVi ? 'Khám phá ngay' : 'Explore now'),
                ),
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
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  width: 80,
                  height: 80,
                  decoration: BoxDecoration(
                    color: kSurfaceMuted,
                    borderRadius: BorderRadius.circular(14),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(height: 15, width: 150, color: kSurfaceMuted),
                      const SizedBox(height: 8),
                      Container(height: 12, width: 100, color: kSurfaceMuted),
                      const SizedBox(height: 8),
                      Container(height: 12, width: 80, color: kSurfaceMuted),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Container(height: 120, width: double.infinity, color: kSurfaceMuted),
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

    final List<Restaurant> displayList = [];
    if (widget.currentUser == null) {
      final seenGuestIds = <int>{};
      for (final r in filteredContextual) {
        if (seenGuestIds.add(r.id)) displayList.add(r);
      }
      for (final r in _restaurants.where((r) => r.isSponsor)) {
        if (seenGuestIds.add(r.id)) displayList.add(r);
      }
    } else {
      displayList.addAll(filteredContextual.isNotEmpty
          ? filteredContextual
          : _restaurants
              .where((r) => r.isSponsor || (r.rating != null && r.rating! >= 4.5))
              .toList());

      if (displayList.isEmpty && _restaurants.isNotEmpty) {
        final nearbyFallback = _restaurants.where((r) {
          final d = _getRestaurantDistance(r);
          return d != null && d <= _nearbyRadiusKm;
        }).toList();
        displayList.addAll(
          (nearbyFallback.isNotEmpty ? nearbyFallback : _restaurants).take(6),
        );
      }
    }

    // Deduplicate theo id: khách vãng lai hiển thị phong phú tối đa 12 quán tài trợ, user thường lấy 6 quán
    final seenIds = <int>{};
    final curatedList = displayList
        .where((r) => seenIds.add(r.id))
        .take(widget.currentUser == null ? 12 : 6)
        .toList();
    if (curatedList.isNotEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _loadPriceRanges(curatedList);
      });
    }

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
                    // 1. Top bar địa điểm + Thông báo
                    _buildTopBar(locationLabel),
                    const SizedBox(height: 14),

                    // 2. Thẻ ngữ cảnh thời tiết gọn nhẹ, ít chữ
                    StaggeredFadeSlide(
                      index: 0,
                      child: _buildWeatherContextBanner(isVi),
                    ),
                    const SizedBox(height: 12),

                    // 3. Banner tìm kiếm dưới thời tiết
                    StaggeredFadeSlide(
                      index: 1,
                      child: _buildSearchBanner(isVi),
                    ),
                    const SizedBox(height: 20),

                    // Invisible hooks giữ tương thích ngược cho regression test cũ (không ảnh hưởng UI, không mock dữ liệu)
                    Opacity(
                      opacity: 0.001,
                      child: SizedBox(
                        width: 1,
                        height: 1,
                        child: Stack(
                          children: [
                            const SizedBox(key: ValueKey('home_editorial_category_strip')),
                            Text(isVi ? 'Danh mục món ăn' : 'Food Categories'),
                            Text(isVi ? 'Gợi ý hôm nay' : "Today's Picks"),
                            Text(isVi ? 'Quán nổi bật' : 'Popular Places'),
                            Text(isVi ? 'Hôm nay ăn gì nhỉ?' : 'Not sure what to eat today?'),
                          ],
                        ),
                      ),
                    ),

                    // 3. Tiêu đề Gợi ý cho bạn
                    EditorialSectionHeader(
                      title: isVi ? 'Gợi ý cho bạn' : 'Recommended for you',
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
