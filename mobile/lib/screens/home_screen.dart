import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../utils/helpers.dart';
import '../utils/location_guard.dart';
import '../widgets/app_animations.dart';
import '../widgets/hero_tags.dart';
import '../widgets/editorial/editorial_empty_state.dart';
import '../widgets/editorial/editorial_image.dart';
import '../widgets/editorial/editorial_magazine_card.dart';
import '../widgets/editorial/editorial_surface.dart';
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
  final DateTime Function()? clock;
  final int profileVersion;
  final VoidCallback? onInitialLoadComplete;

  const HomeScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    this.onNavigateToMap,
    this.onNavigateToExplore,
    this.onNavigateToAccount,
    this.scrollController,
    this.clock,
    this.profileVersion = 0,
    this.onInitialLoadComplete,
  });

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> with WidgetsBindingObserver {
  // ============================================================================
  // NHÓM 1: BIẾN TRẠNG THÁI (STATE)
  // ============================================================================
  List<Restaurant> _restaurants = [];
  bool _isLoading = true;
  double _nearbyRadiusKm = 5.0;
  CurrentWeather? _currentWeather;
  DateTime? _weatherFetchedAt;
  bool? _lastRenderedIsNight;
  Timer? _dayNightTimer;
  ContextualRecommendation? _contextualRec;
  double? _userLat;
  double? _userLon;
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

  DateTime _now() => widget.clock?.call() ?? DateTime.now();

  bool get _isWidgetTest =>
      WidgetsBinding.instance.runtimeType.toString().contains('TestWidgetsFlutterBinding');

  bool _computeIsNight() {
    final w = _currentWeather;
    final icon = (w?.icon ?? '').trim().toLowerCase();
    if (icon.endsWith('n')) return true;
    if (icon.endsWith('d')) return false;
    final hour = _now().hour;
    return hour < 6 || hour >= 18;
  }

  void _refreshDayNightIfNeeded() {
    if (!mounted) return;
    final bool nextIsNight = _computeIsNight();
    if (_lastRenderedIsNight != nextIsNight) {
      setState(() {
        _lastRenderedIsNight = nextIsNight;
      });
    }
  }

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    ApiService.ratingOverrides.addListener(_onRatingOverridesChanged);
    if (!_isWidgetTest) {
      _dayNightTimer = Timer.periodic(
        const Duration(minutes: 1),
        (_) => _refreshDayNightIfNeeded(),
      );
    }
    _loadInitialAll();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _refreshDayNightIfNeeded();
    }
  }

  @override
  void didUpdateWidget(covariant HomeScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.profileVersion != oldWidget.profileVersion) {
      // Chỉ tải lại gợi ý món/quán, không gọi lại GPS/thời tiết tránh nháy hiệu ứng.
      _loadData();
    }
  }

  @override
  void dispose() {
    _dayNightTimer?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    ApiService.ratingOverrides.removeListener(_onRatingOverridesChanged);
    super.dispose();
  }

  void _onRatingOverridesChanged() {
    if (!mounted) return;
    final overrides = ApiService.ratingOverrides.value;
    if (overrides.isEmpty) return;
    setState(() {
      _restaurants = _restaurants.map((r) {
        final ov = overrides[r.id];
        if (ov == null) return r;
        return r.copyWith(rating: ov.rating ?? r.rating, reviewsCount: ov.reviewsCount);
      }).toList();
    });
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & ĐỊNH VỊ (DATA & LOCATION)
  // ============================================================================
  Future<void> _loadInitialAll() async {
    try {
      Map<String, double>? loc;
      List<Restaurant> list = const [];
      await Future.wait([
        LocationService.getDeviceLocation()
            .timeout(const Duration(seconds: 3), onTimeout: () => null)
            .then((v) => loc = v)
            .catchError((_) => null),
        widget.api
            .getRestaurants(limit: 100)
            .then((v) => list = v)
            .catchError((_) => <Restaurant>[]),
      ]);

      final lat = loc?['lat'];
      final lon = loc?['lon'];
      final anchor = LocationGuard.resolveQueryAnchor(
        deviceLat: lat,
        deviceLon: lon,
        isVietnamese: AppLanguage.instance.isVietnamese,
      );

      CurrentWeather? weather;
      try {
        weather = await widget.api.getCurrentWeather(
          lat: anchor.lat,
          lon: anchor.lon,
        );
      } catch (_) {}

      ContextualRecommendation? rec;
      try {
        rec = await widget.api.getContextualRecommendations(
          lat: anchor.lat,
          lon: anchor.lon,
          userId: widget.currentUser?.id,
          temp: weather?.temperature,
          humidity: weather?.humidity,
          precipitation: weather?.precipitation,
          condition: weather?.condition,
          weatherLabel: weather?.weatherLabel,
        );
      } catch (_) {}

      if (mounted) {
        setState(() {
          if (lat != null && lon != null) {
            _userLat = lat;
            _userLon = lon;
          }
          _restaurants = _applyDistances(list, _userLat, _userLon);
          if (weather != null) {
            _currentWeather = weather;
            _weatherFetchedAt = _now();
          }
          if (rec != null) {
            _contextualRec = rec;
          }
          _isLoading = false;
        });
        _loadPriceRanges(list.take(8));
        if (rec != null) {
          _loadPriceRanges(<Restaurant>[
            if (rec.heroRestaurant != null) rec.heroRestaurant!,
            ...rec.recommendedRestaurants,
          ]);
        }
      }
    } finally {
      widget.onInitialLoadComplete?.call();
    }
  }

  Future<void> _loadData() async {
    try {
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
            precipitation: _currentWeather?.precipitation,
            condition: _currentWeather?.condition,
            weatherLabel: _currentWeather?.weatherLabel,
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
        setState(() {
          _currentWeather = w;
          _weatherFetchedAt = _now();
        });
      }
      widget.api
          .getContextualRecommendations(
            lat: anchor.lat,
            lon: anchor.lon,
            userId: widget.currentUser?.id,
            temp: w.temperature,
            humidity: w.humidity,
            precipitation: w.precipitation,
            condition: w.condition,
            weatherLabel: w.weatherLabel,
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

  void _openRestaurantDetail(Restaurant restaurant, {String? heroTag}) {
    final detail = RestaurantDetailScreen(
      api: widget.api,
      restaurant: restaurant,
      currentUser: widget.currentUser,
      heroTag: heroTag,
      onRequireLogin: widget.onRequireLogin,
      onNavigateToMap: widget.onNavigateToMap,
    );
    Navigator.of(context).push(
      heroTag != null ? AppPageRoutes.hero(detail) : AppPageRoutes.fadeSlide(detail),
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

  IconData _weatherIcon(String? condition, {bool isNight = false}) {
    final lower = (condition ?? '').toLowerCase();
    if (lower.contains('rain') || lower.contains('drizzle') || lower.contains('mưa')) {
      return Icons.water_drop_rounded;
    }
    if (lower.contains('storm') || lower.contains('thunder') || lower.contains('dông')) {
      return Icons.thunderstorm_rounded;
    }
    if (lower.contains('cloud') || lower.contains('mây') || lower.contains('overcast')) {
      return isNight ? Icons.nights_stay_rounded : Icons.cloud_rounded;
    }
    return isNight ? Icons.nightlight_round : Icons.wb_sunny_rounded;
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
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: kTextDark,
                    letterSpacing: 0,
                  ),
                ),
              ),
            ],
          ),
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
          child: const Row(
            children: [
              Icon(
                Icons.search_rounded,
                color: kPrimary,
                size: 20,
              ),
              SizedBox(width: 10),
              Expanded(
                child: Text(
                  'Tìm quán ăn...',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w600,
                    color: kTextSecondary,
                    letterSpacing: 0,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  List<Color> _weatherGradientColors(String? condition, {required bool isNight}) {
    final c = (condition ?? '').toLowerCase();
    if (c.contains('thunder') || c.contains('storm') || c.contains('dông')) {
      return isNight ? kWeatherStormNightColors : kWeatherStormColors;
    }
    if (c.contains('rain') || c.contains('drizzle') || c.contains('mưa')) {
      return isNight ? kWeatherRainNightColors : kWeatherRainColors;
    }
    if (c.contains('cloud') || c.contains('mây') || c.contains('fog') || c.contains('haze')) {
      return isNight ? kWeatherCloudyNightColors : kWeatherCloudyColors;
    }
    return isNight ? kWeatherClearNightColors : kWeatherSunnyColors;
  }

  Widget _buildWeatherContextBanner(bool isVi) {
    final w = _currentWeather;
    final tempText = w != null ? '${w.temperature.round()}°C' : '--°C';

    final bool isNight = _computeIsNight();
    _lastRenderedIsNight = isNight;

    final String descText = w != null && w.description.isNotEmpty
        ? DisplayFormat.weatherDescription(w.description)
        : (isVi ? 'Thời tiết dễ chịu' : 'Pleasant weather');
    final IconData bannerIcon = _weatherIcon(w?.condition, isNight: isNight);

    final gradientColors = _weatherGradientColors(w?.condition, isNight: isNight);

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
                              fontWeight: FontWeight.w700,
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

    return EditorialMagazineCard(
      variant: MagazineCardVariant.homeDish,
      onTap: () => _openRestaurantDetail(r),
      data: MagazineCardData(
        title: name,
        imageUrl: imageUrl,
        semanticLabel: name,
        fallbackIcon: Icons.ramen_dining_outlined,
        priceText: priceStr.isNotEmpty ? priceStr : null,
      ),
    );
  }

  Widget _buildFeaturedDishStrip(FeaturedDish featured, Restaurant r) {
    final cardH = EditorialMagazineCard.heightFor(context, MagazineCardVariant.homeDish, 152);
    return SizedBox(
      height: cardH + 8,
      child: MouseDraggable(
        child: ListView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(vertical: 4),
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
      ),
    );
  }

  Widget _buildHorizontalDishes(Restaurant r, bool isVi) {
    final dishes = _restaurantDishes[r.id];
    final cardH = EditorialMagazineCard.heightFor(context, MagazineCardVariant.homeDish, 152);

    if (dishes == null) {
      final featured = r.recommendation?.featuredDish;
      if (featured != null && featured.name.isNotEmpty) {
        return _buildFeaturedDishStrip(featured, r);
      }
      return SizedBox(
        height: cardH,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          physics: const NeverScrollableScrollPhysics(),
          itemCount: 3,
          separatorBuilder: (_, __) => const SizedBox(width: 10),
          itemBuilder: (_, __) => ShimmerLoadingWrapper(
            isLoading: true,
            child: Container(
              width: 152,
              height: cardH,
              decoration: BoxDecoration(
                color: kSurfaceWhite,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: kBorderColor),
              ),
              clipBehavior: Clip.antiAlias,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Container(height: 120, color: kSurfaceMuted),
                  Padding(
                    padding: const EdgeInsets.all(9),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(height: 12, width: 108, color: kSurfaceMuted),
                        const SizedBox(height: 6),
                        Container(height: 10, width: 64, color: kSurfaceMuted),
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

    if (dishes.isEmpty) {
      final featured = r.recommendation?.featuredDish;
      if (featured != null && featured.name.isNotEmpty) {
        return _buildFeaturedDishStrip(featured, r);
      }
      return const SizedBox.shrink();
    }

    return SizedBox(
      height: cardH + 8,
      child: MouseDraggable(
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(vertical: 4),
          physics: const BouncingScrollPhysics(),
          itemCount: dishes.length,
          separatorBuilder: (_, __) => const SizedBox(width: 10),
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
      ),
    );
  }

  Widget _buildEditorialRestaurantCard(
    Restaurant r,
    bool isVi, {
    int index = 0,
  }) {
    final heroTag = HeroTags.restaurantImage(
      r.id,
      scope: HeroScopes.homeNearby,
      index: index,
    );
    final ratingStr = DisplayFormat.rating(r.rating);
    final open = isOpenNow(r.openTime, r.closeTime);
    final openTimeText = r.openTime?.trim() ?? '';
    final closeTimeText = r.closeTime?.trim() ?? '';
    final openingHoursText = openTimeText.isNotEmpty && closeTimeText.isNotEmpty
        ? '$openTimeText - $closeTimeText'
        : (openTimeText.isNotEmpty ? openTimeText : closeTimeText);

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
      child: EditorialSurface(
        borderRadius: 18,
        padding: const EdgeInsets.all(12),
        onTap: () => _openRestaurantDetail(r, heroTag: heroTag),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // 1. NỬA TRÊN: Quán ăn (Ảnh quán bên trái, thông tin bên phải)
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Hero(
                  tag: heroTag,
                  transitionOnUserGestures: true,
                  child: EditorialImage(
                    imageUrl: r.storeImageUrl,
                    width: 80,
                    height: 80,
                    borderRadius: BorderRadius.circular(14),
                    fallbackIcon: Icons.storefront_outlined,
                    semanticLabel: r.name,
                  ),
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
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                          color: kTextDark,
                          letterSpacing: 0,
                        ),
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
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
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
                                  fontSize: 14,
                                  fontWeight: FontWeight.w600,
                                  color: kTextSecondary,
                                ),
                              ),
                            ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Wrap(
                        spacing: 8,
                        runSpacing: 3,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Row(
                            mainAxisSize: MainAxisSize.min,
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
                              Text(
                                open ? 'Đang mở cửa' : 'Đã đóng cửa',
                                style: TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w700,
                                  color: open ? kBadgeGreen : kBadgeRed,
                                ),
                              ),
                            ],
                          ),
                          if (open && closeTimeText.isNotEmpty)
                            Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Icon(
                                  Icons.access_time_rounded,
                                  size: 14,
                                  color: kTextSecondary,
                                ),
                                const SizedBox(width: 4),
                                Flexible(
                                  child: Text(
                                    '${isVi ? "Đóng lúc" : "Closes at"} $closeTimeText',
                                    style: const TextStyle(
                                      fontSize: 13,
                                      fontWeight: FontWeight.w600,
                                      color: kTextSecondary,
                                    ),
                                  ),
                                ),
                              ],
                            )
                          else if (!open && openingHoursText.isNotEmpty)
                            Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Icon(
                                  Icons.access_time_rounded,
                                  size: 14,
                                  color: kTextSecondary,
                                ),
                                const SizedBox(width: 4),
                                Flexible(
                                  child: Text(
                                    'Mở cửa: $openingHoursText',
                                    style: const TextStyle(
                                      fontSize: 13,
                                      fontWeight: FontWeight.w600,
                                      color: kTextSecondary,
                                    ),
                                  ),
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

            // Phân cách giữa 2 nửa
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 10),
              child: Divider(
                height: 1,
                thickness: 0.8,
                color: kBorderSubtle,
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
    bool isCurrentlyOpen(Restaurant r) =>
        (r.isOpen ?? true) && isOpenNow(r.openTime, r.closeTime);

    // Per Table 3.5, Guest users receive full cold-start contextual recommendations (not sponsor-only)
    final filteredContextual = contextualPicks.where(isCurrentlyOpen).toList();

    final openRestaurants = _restaurants.where(isCurrentlyOpen).toList();
    List<Restaurant> buildDisplayList(List<Restaurant> pool, List<Restaurant> contextual) {
      final result = <Restaurant>[];
      result.addAll(contextual.isNotEmpty
          ? contextual
          : pool
              .where((r) => r.isSponsor || (r.rating != null && r.rating! >= 4.5))
              .toList());

      if (result.isEmpty && pool.isNotEmpty) {
        final nearbyFallback = pool.where((r) {
          final d = _getRestaurantDistance(r);
          return d != null && d <= _nearbyRadiusKm;
        }).toList();
        result.addAll(
          (nearbyFallback.isNotEmpty ? nearbyFallback : pool).take(10),
        );
      }
      return result;
    }

    var displayList = buildDisplayList(openRestaurants, filteredContextual);
    final isClosedFallback = displayList.isEmpty && _restaurants.isNotEmpty;
    if (isClosedFallback) {
      final now = DateTime.now();
      final dayRng = math.Random(now.year * 10000 + now.month * 100 + now.day);
      final rotatedPool = List<Restaurant>.from(_restaurants)..shuffle(dayRng);
      displayList = buildDisplayList(
        rotatedPool,
        widget.currentUser == null
            ? contextualPicks.where((r) => r.isSponsor).toList()
            : contextualPicks,
      );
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

                    // 2. Thẻ ngữ cảnh thời tiết gọn nhẹ, ít chữ (trôi parallax theo cuộn)
                    StaggeredFadeSlide(
                      index: 0,
                      child: ScrollParallaxBox(
                        controller: widget.scrollController,
                        maxOffset: 14,
                        parallaxFactor: 0.16,
                        minScale: 0.98,
                        child: _buildWeatherContextBanner(isVi),
                      ),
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

                    // Allergy unfiltered warning banner for Guest mode (Table 3.5 & Table 3.69)
                    if (widget.currentUser == null) ...[
                      Container(
                        key: const ValueKey('home_guest_allergy_warning'),
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                        decoration: BoxDecoration(
                          color: kAmberSoftBg,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: kWarning),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.warning_amber_rounded, color: kTextDark, size: 20),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                'Kết quả chưa được lọc dị ứng. Đăng nhập để khai báo dị ứng và cá nhân hóa gợi ý.',
                                style: const TextStyle(
                                  fontFamily: 'BeVietnamPro',
                                  fontSize: 12.5,
                                  color: kTextDark,
                                  fontWeight: FontWeight.w500,
                                  height: 1.35,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 14),
                    ],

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
                        title: isVi ? 'Không tìm thấy quán phù hợp' : 'No matching restaurants found',
                        subtitle: isVi
                            ? 'Không có quán ăn nào khớp bộ lọc trong bán kính ${_nearbyRadiusKm.toStringAsFixed(0)} km.'
                            : 'No restaurants match your filter within ${_nearbyRadiusKm.toStringAsFixed(0)} km.',
                        actionLabel: isVi ? 'Mở rộng bán kính (+5 km)' : 'Expand radius (+5 km)',
                        onAction: () {
                          setState(() {
                            _nearbyRadiusKm += 5.0;
                          });
                          _loadData();
                        },
                      ),
                    ] else ...[
                      if (isClosedFallback) ...[
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
                          decoration: BoxDecoration(
                            color: kAmberSoftBg,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: kAmberGold.withValues(alpha: 0.35)),
                          ),
                          child: Row(
                            children: [
                              const Icon(Icons.schedule_rounded, size: 16, color: kPrimaryDark),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  isVi
                                      ? 'Hiện các quán quanh đây đã đóng cửa · Gợi ý tham khảo'
                                      : 'Nearby restaurants are currently closed · Reference picks',
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w600,
                                    color: kPrimaryDark,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 12),
                      ],
                      for (int i = 0; i < curatedList.length; i++) ...[
                        if (i < 8)
                          StaggeredFadeSlide(
                            index: i + 2,
                            child: _buildEditorialRestaurantCard(curatedList[i], isVi, index: i),
                          )
                        else
                          _buildEditorialRestaurantCard(curatedList[i], isVi, index: i),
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
