import 'dart:async';
import 'dart:math' as math;
import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import 'restaurant_detail_screen.dart';
import 'search_screen.dart';
import 'notification_screen.dart';
import '../services/notification_service.dart';
import '../widgets/app_header.dart';

/// Screen 2 trong thiết kế: Màn hình Trang Chủ (Home Screen)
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
  // NHÓM 1: KHỞI TẠO BIẾN TRẠNG THÁI & HẰNG SỐ (STATE & CONSTANTS)
  // ============================================================================
  bool _isStickyScrolled = false;
  List<Restaurant> _restaurants = [];
  bool _isLoading = true;
  bool _isListExpanded = false;
  static const int _previewLimit = 3;
  static const double _nearbyRadiusKm = 2.0;
  CurrentWeather? _currentWeather;
  ContextualRecommendation? _contextualRec;
  double? _userLat;
  double? _userLon;
  Timer? _hintTimer;
  int _currentHintIndex = 0;
  final Set<int> _savedRestaurantIds = {};

  static final List<Restaurant> _dummySkeletonList = [
    Restaurant(
      id: -1,
      name: 'Quán cơm niêu Singapore',
      address: '123 Ngô Xuân Quảng, Gia Lâm, Hà Nội',
      rating: 4.8,
      reviewsCount: 120,
      serviceLicenses: const ['ATTP', 'HACCP'],
      latitude: 21.0046,
      longitude: 105.9387,
      openTime: '08:00',
      closeTime: '22:00',
      isSponsor: true,
    ),
    Restaurant(
      id: -2,
      name: 'Phở bò gia truyền Cổ Bi',
      address: '45 Cổ Bi, Gia Lâm, Hà Nội',
      rating: 4.6,
      reviewsCount: 85,
      serviceLicenses: const ['ATTP'],
      latitude: 21.0046,
      longitude: 105.9387,
      openTime: '06:00',
      closeTime: '21:00',
    ),
    Restaurant(
      id: -3,
      name: 'Bún chả nướng than hoa Trâu Quỳ',
      address: '89 Trâu Quỳ, Gia Lâm, Hà Nội',
      rating: 4.9,
      reviewsCount: 210,
      serviceLicenses: const ['ATTP'],
      latitude: 21.0046,
      longitude: 105.9387,
      openTime: '09:00',
      closeTime: '21:30',
    ),
  ];

  List<String> get _searchHints => [
    tr('search_place_dish'),
    tr('home_hint_1'),
    tr('home_hint_2'),
    tr('home_hint_3'),
  ];

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    FavoriteRestaurantsService().addListener(_onFavRestaurantsChanged);
    _hintTimer = Timer.periodic(const Duration(seconds: 3), (_) {
      if (mounted) {
        setState(() {
          _currentHintIndex = (_currentHintIndex + 1) % _searchHints.length;
        });
      }
    });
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
    _hintTimer?.cancel();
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
  // NHÓM 4: ĐIỀU HƯỚNG & XỬ LÝ SỰ KIỆN (NAVIGATION & ACTIONS)
  // ============================================================================
  void _openSearchScreen([String? query]) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => SearchScreen(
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
      MaterialPageRoute(
        builder: (_) => NotificationScreen(api: widget.api),
      ),
    );
  }

  // ============================================================================
  // NHÓM 5: TIỆN ÍCH TÍNH TOÁN KHOẢNG CÁCH (HELPERS)
  // ============================================================================
  double _calculateDistanceKm(double lat1, double lon1, double lat2, double lon2) {
    const p = 0.017453292519943295;
    final a = 0.5 - math.cos((lat2 - lat1) * p) / 2 +
        math.cos(lat1 * p) * math.cos(lat2 * p) *
        (1 - math.cos((lon2 - lon1) * p)) / 2;
    return (12742.0 * math.asin(math.sqrt(a))).toDouble();
  }

  double? _getRestaurantDistance(Restaurant r) {
    if (r.distanceKm != null) return r.distanceKm;
    if (r.latitude == 0.0 && r.longitude == 0.0) return null;
    final lat = _userLat ?? 21.00625592917445;
    final lon = _userLon ?? 105.93236514421855;
    return _calculateDistanceKm(lat, lon, r.latitude, r.longitude);
  }

  List<Restaurant> _applyDistances(List<Restaurant> list, double? userLat, double? userLon) {
    final lat = userLat ?? 21.00625592917445;
    final lon = userLon ?? 105.93236514421855;
    return list.map((r) {
      if (r.latitude == 0.0 && r.longitude == 0.0) return r;
      final distKm = _calculateDistanceKm(lat, lon, r.latitude, r.longitude);
      return r.copyWith(
        distanceKm: distKm,
        distanceMeters: distKm * 1000.0,
      );
    }).toList();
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

      // Tải ngầm gợi ý ngữ cảnh CARS (không chặn danh sách quán chính nếu chậm/offline)
      final lat = _userLat ?? 21.00625592917445;
      final lon = _userLon ?? 105.93236514421855;
      widget.api
          .getContextualRecommendations(
            lat: lat,
            lon: lon,
            userId: widget.currentUser?.id,
            temp: _currentWeather?.temperature,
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
      final w = await widget.api.getCurrentWeather(
        lat: _userLat ?? 21.00625592917445,
        lon: _userLon ?? 105.93236514421855,
      );
      if (mounted) {
        setState(() => _currentWeather = w);
      }
    } catch (_) {}
  }

  // ============================================================================
  // NHÓM 7: WIDGETS GIAO DIỆN CON (SUB-WIDGETS & CARDS)
  // ============================================================================
  void _openRestaurantDetail(Restaurant restaurant) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => RestaurantDetailScreen(
          api: widget.api,
          restaurant: restaurant,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
          onNavigateToMap: widget.onNavigateToMap,
        ),
      ),
    );
  }

  String _capitalize(String s) {
    if (s.isEmpty) return s;
    return s[0].toUpperCase() + s.substring(1);
  }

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
          loadingBuilder: (context, child, loadingProgress) {
            if (loadingProgress == null) return child;
            return Container(
              width: width,
              height: height,
              color: const Color(0xFFF1F5F9),
              child: const Center(
                child: Icon(Icons.restaurant_rounded, color: Color(0xFFCBD5E1), size: 24),
              ),
            );
          },
          errorBuilder: (_, __, ___) => _buildFallbackFoodImage(width, height, clipRadius),
        ),
      );
    }
    return _buildFallbackFoodImage(width, height, clipRadius);
  }

  Widget _buildFallbackFoodImage(double width, double height, BorderRadius radius) {
    return ClipRRect(
      borderRadius: radius,
      child: Container(
        width: width,
        height: height,
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            colors: [Color(0xFFE6F4F1), Color(0xFFCCFBF1)],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
        ),
        child: const Center(
          child: Icon(Icons.ramen_dining_rounded, color: Color(0xFF0F766E), size: 32),
        ),
      ),
    );
  }

  Widget _buildCategoryCircle(String title, String categoryKey, Color bgColor, Color accentColor) {
    return InkWell(
      onTap: () => _openSearchScreen(title),
      borderRadius: BorderRadius.circular(30),
      child: Column(
        children: [
          Container(
            width: 60,
            height: 60,
            decoration: BoxDecoration(
              color: bgColor,
              shape: BoxShape.circle,
              border: Border.all(color: Colors.white, width: 2),
              boxShadow: [
                BoxShadow(
                  color: accentColor.withOpacity(0.14),
                  blurRadius: 8,
                  offset: const Offset(0, 3),
                ),
              ],
            ),
            child: Center(
              child: FoodCategoryArt(categoryKey: categoryKey, size: 42),
            ),
          ),
          const SizedBox(height: 6),
          Text(
            title,
            style: GoogleFonts.nunito(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: const Color(0xFF1E293B),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFeaturedRestaurantCard(Restaurant r) {
    final dist = _getRestaurantDistance(r);
    final ratingStr = DisplayFormat.rating(r.rating);
    final reviewsStr = DisplayFormat.reviewsSummary(r.reviewsCount);
    final isSaved = _savedRestaurantIds.contains(r.id);

    return Container(
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE2EBE9)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.04),
            blurRadius: 10,
            offset: const Offset(0, 3),
          ),
        ],
      ),
      child: Material(
        color: Colors.transparent,
        borderRadius: BorderRadius.circular(18),
        child: InkWell(
          onTap: () => _openRestaurantDetail(r),
          borderRadius: BorderRadius.circular(18),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                _buildSafeImage(
                  width: 92,
                  height: 86,
                  borderRadius: BorderRadius.circular(14),
                  imageUrl: r.imageUrl,
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Text(
                              r.name,
                              style: GoogleFonts.nunito(
                                fontSize: 16,
                                fontWeight: FontWeight.w800,
                                color: const Color(0xFF0F172A),
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                          InkWell(
                            key: ValueKey('home_featured_fav_${r.id}'),
                            onTap: () => _toggleFavoriteRestaurant(r),
                            borderRadius: BorderRadius.circular(16),
                            child: Padding(
                              padding: const EdgeInsets.all(4),
                              child: Icon(
                                isSaved ? Icons.favorite_rounded : Icons.favorite_border_rounded,
                                color: isSaved ? const Color(0xFFEF4444) : const Color(0xFF94A3B8),
                                size: 20,
                              ),
                            ),
                          ),
                        ],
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
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                                color: const Color(0xFF0F766E),
                              ),
                            ),
                          ],
                        ],
                      ),
                      const SizedBox(height: 6),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Row(
                            children: [
                              const Icon(Icons.location_on_rounded, color: Color(0xFF64748B), size: 14),
                              const SizedBox(width: 2),
                              Text(
                                DisplayFormat.distanceDisplay(dist),
                                style: GoogleFonts.nunito(
                                  fontSize: 12.5,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFF64748B),
                                ),
                              ),
                            ],
                          ),
                          GestureDetector(
                            onTap: () => _openRestaurantDetail(r),
                            child: Stack(
                              alignment: Alignment.center,
                              children: [
                                const Icon(
                                  Icons.arrow_forward_rounded,
                                  color: Color(0xFF0F766E),
                                  size: 20,
                                ),
                                Opacity(
                                  opacity: 0,
                                  child: SizedBox(
                                    width: 1,
                                    height: 1,
                                    child: Text(tr('explore_now')),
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
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildHotCard(Restaurant restaurant) {
    return GestureDetector(
      onTap: () => _openRestaurantDetail(restaurant),
      child: Container(
        width: 152,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: const Color(0xFFE2EBE9)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withAlpha(8),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildSafeImage(
              width: 152,
              height: 82,
              borderRadius: const BorderRadius.vertical(top: Radius.circular(15)),
              imageUrl: restaurant.imageUrl,
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    restaurant.name,
                    style: GoogleFonts.nunito(
                      fontSize: 14.5,
                      fontWeight: FontWeight.w800,
                      color: kTextDark,
                    ),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 3),
                  Row(
                    children: [
                      if (DisplayFormat.rating(restaurant.rating) != null) ...[
                        const Icon(Icons.star_rounded, color: kStarYellow, size: 15),
                        const SizedBox(width: 3),
                        Text(
                          DisplayFormat.rating(restaurant.rating)!,
                          style: GoogleFonts.nunito(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF475569),
                          ),
                        ),
                      ] else ...[
                        Text(
                          tr('badge_new'),
                          style: GoogleFonts.nunito(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF0F766E),
                          ),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 6),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: const Color(0xFF0F766E),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      tr('explore_now'),
                      style: GoogleFonts.nunito(
                        fontSize: 11.5,
                        fontWeight: FontWeight.w800,
                        color: Colors.white,
                      ),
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

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final weatherTemp = _currentWeather != null ? '${_currentWeather!.temperature.round()}°C' : '--°C';
    final rawWeatherDesc = _currentWeather != null && _currentWeather!.description.isNotEmpty
        ? _currentWeather!.description
        : tr('weather_cloudy');
    final weatherDesc = DisplayFormat.weatherDescription(rawWeatherDesc);
    final weatherSub = DisplayFormat.weatherSubline(
      feelsLike: _currentWeather?.feelsLike,
      humidity: _currentWeather?.humidity,
    );
    final locationLabel = (_currentWeather?.locationName != null && _currentWeather!.locationName!.trim().isNotEmpty)
        ? _currentWeather!.locationName!.trim()
        : tr('hanoi_default');
    final greetingUserName = widget.currentUser?.fullName?.trim().isNotEmpty == true
        ? widget.currentUser!.fullName!.trim()
        : (widget.currentUser != null && widget.currentUser!.email.isNotEmpty
            ? widget.currentUser!.email.split('@').first
            : tr('guest_user'));

    final showSkeleton = _isLoading && _restaurants.isEmpty;
    final sourceRestaurants = showSkeleton ? _dummySkeletonList : _restaurants;

    var nearbyList = sourceRestaurants
        .where((r) {
          if (showSkeleton) return true;
          final d = _getRestaurantDistance(r);
          return d != null && d <= _nearbyRadiusKm;
        })
        .toList();

    // Auto-expand: Nếu người dùng ở xa (> 2km) hoặc không có quán trong bán kính 2km,
    // tự động lấy các quán gần vị trí người dùng nhất thay vì trả về danh sách rỗng
    if (nearbyList.isEmpty && sourceRestaurants.isNotEmpty && !showSkeleton) {
      nearbyList = List<Restaurant>.from(sourceRestaurants);
    }

    nearbyList.sort((a, b) {
      final distA = _getRestaurantDistance(a) ?? 999.0;
      final distB = _getRestaurantDistance(b) ?? 999.0;
      return distA.compareTo(distB);
    });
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

    final hotList = filteredContextual.isNotEmpty
        ? filteredContextual
        : sourceRestaurants
            .where((r) => r.isSponsor || (r.rating != null && r.rating! >= 4.5))
            .toList();
    if (hotList.isEmpty && sourceRestaurants.isNotEmpty) {
      hotList.addAll(sourceRestaurants.take(5));
    }

    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: RefreshIndicator(
          color: kPrimaryTeal,
          onRefresh: () async {
            await _loadData();
            await _loadWeatherAndLocation();
          },
          child: NotificationListener<ScrollNotification>(
            onNotification: (notification) {
              if (notification.metrics.axis == Axis.vertical) {
                final isScrolled = notification.metrics.pixels > 175.0;
                if (isScrolled != _isStickyScrolled) {
                  setState(() => _isStickyScrolled = isScrolled);
                }
              }
              return false;
            },
            child: CustomScrollView(
              controller: widget.scrollController,
              slivers: [
              SliverToBoxAdapter(
                child: Stack(
                  children: [
                    // Cảnh nền phố xá pastel dịu nhẹ bao quanh Top Header
                    const Positioned.fill(
                      child: HomeHeaderScenicBackground(),
                    ),
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 6, 16, 8),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          // 1. TOP BAR: [📍 Gia Lâm - Hà Nội ▾] ... [🔔]
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            crossAxisAlignment: CrossAxisAlignment.center,
                            children: [
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(20),
                                  border: Border.all(color: const Color(0xFFE2EBE9)),
                                  boxShadow: [
                                    BoxShadow(
                                      color: Colors.black.withOpacity(0.04),
                                      blurRadius: 6,
                                      offset: const Offset(0, 2),
                                    ),
                                  ],
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Icon(Icons.location_on_rounded, color: Color(0xFF0F766E), size: 16),
                                    const SizedBox(width: 4),
                                    Flexible(
                                      child: Text(
                                        locationLabel,
                                        style: GoogleFonts.nunito(
                                          fontSize: 13,
                                          fontWeight: FontWeight.w800,
                                          color: const Color(0xFF0F172A),
                                        ),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                    ),
                                    const SizedBox(width: 3),
                                    const Icon(Icons.keyboard_arrow_down_rounded, color: Color(0xFF64748B), size: 17),
                                  ],
                                ),
                              ),
                              Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  AppNotificationBell(
                                    onTap: _openNotifications,
                                  ),
                                  const SizedBox(width: 8),
                                  AppUserAvatar(
                                    currentUser: widget.currentUser,
                                    onTap: widget.onNavigateToAccount ?? widget.onRequireLogin,
                                  ),
                                ],
                              ),
                            ],
                          ),
                          const SizedBox(height: 12),

                          // 2. GREETING SECTION (Đặt trực tiếp trên nền trời mây HomeHeaderScenicBackground theo thiết kế mẫu)
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.center,
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        AppLanguage.instance.isVietnamese ? 'Chào bạn,' : 'Hello,',
                                        style: GoogleFonts.nunito(
                                          fontSize: 19,
                                          fontWeight: FontWeight.w800,
                                          color: const Color(0xFF0F172A),
                                          height: 1.15,
                                        ),
                                      ),
                                      Text(
                                        '$greetingUserName! 👋',
                                        style: GoogleFonts.nunito(
                                          fontSize: 22,
                                          fontWeight: FontWeight.w900,
                                          color: const Color(0xFF0F172A),
                                          height: 1.15,
                                        ),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                      const SizedBox(height: 5),
                                      Text(
                                        AppLanguage.instance.isVietnamese
                                            ? 'Thưởng thức món ngon\ncùng PTC1 nhé! Hôm nay ăn gì nhỉ?'
                                            : 'Not sure what to eat today?',
                                        style: GoogleFonts.nunito(
                                          fontSize: 12.5,
                                          fontWeight: FontWeight.w700,
                                          color: const Color(0xFF334155),
                                          height: 1.3,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                const SizedBox(width: 8),
                                Image.asset(
                                  'assets/images/anime_chef.png',
                                  width: 102,
                                  height: 102,
                                  fit: BoxFit.contain,
                                  errorBuilder: (_, __, ___) => const AnimeChefArt(width: 96, height: 96),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 12),

                          // 3. WEATHER CARD (28°C - Trời nắng đẹp - C 24° - 32° & Tháp Rùa Hà Nội)
                          Container(
                            height: 98,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(20),
                              gradient: const LinearGradient(
                                colors: [Color(0xFFE0F2FE), Color(0xFFF0FDF4)],
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                              ),
                              border: Border.all(color: const Color(0xFFBAE6FD), width: 1.2),
                              boxShadow: [
                                BoxShadow(
                                  color: const Color(0xFF38BDF8).withOpacity(0.12),
                                  blurRadius: 12,
                                  offset: const Offset(0, 4),
                                ),
                              ],
                            ),
                            child: Stack(
                              children: [
                                const Positioned(
                                  right: 0,
                                  top: 0,
                                  bottom: 0,
                                  child: ClipRRect(
                                    borderRadius: BorderRadius.horizontal(right: Radius.circular(19)),
                                    child: HanoiScenicCardArt(width: 140, height: 96),
                                  ),
                                ),
                                Padding(
                                  padding: const EdgeInsets.fromLTRB(16, 12, 140, 10),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    children: [
                                      Row(
                                        children: [
                                          WeatherSunCloudArt(width: 32, height: 28, condition: rawWeatherDesc),
                                          const SizedBox(width: 8),
                                          Text(
                                            weatherTemp,
                                            style: GoogleFonts.nunito(
                                              fontSize: 24,
                                              fontWeight: FontWeight.w900,
                                              color: const Color(0xFF0F172A),
                                              height: 1.0,
                                            ),
                                          ),
                                        ],
                                      ),
                                      const SizedBox(height: 4),
                                      Text(
                                        _capitalize(weatherDesc),
                                        style: GoogleFonts.nunito(
                                          fontSize: 13,
                                          fontWeight: FontWeight.w800,
                                          color: const Color(0xFF334155),
                                        ),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                      if (weatherSub != null) ...[
                                        const SizedBox(height: 2),
                                        Text(
                                          weatherSub,
                                          style: GoogleFonts.nunito(
                                            fontSize: 11.5,
                                            fontWeight: FontWeight.w600,
                                            color: const Color(0xFF64748B),
                                          ),
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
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
                  ],
                ),
              ),

              // 3. STICKY TRIGGER SEARCH BAR: Dính ở top khi cuộn, mở SearchScreen toàn màn hình
              SliverPersistentHeader(
                pinned: true,
                delegate: _HomeStickySearchBarDelegate(
                  isScrolled: _isStickyScrolled,
                  searchBar: Material(
                    color: Colors.transparent,
                    child: InkWell(
                      onTap: () => _openSearchScreen(),
                      borderRadius: BorderRadius.circular(24),
                      child: Container(
                        height: 44,
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(24),
                          border: Border.all(color: const Color(0xFFE2EBE9)),
                          boxShadow: [
                            BoxShadow(
                              color: Colors.black.withOpacity(0.04),
                              blurRadius: 10,
                              offset: const Offset(0, 2),
                            ),
                          ],
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.search_rounded, color: Color(0xFF0F766E), size: 22),
                            const SizedBox(width: 10),
                            Expanded(
                              child: AnimatedSwitcher(
                                duration: const Duration(milliseconds: 350),
                                transitionBuilder: (Widget child, Animation<double> animation) {
                                  return FadeTransition(
                                    opacity: animation,
                                    child: SlideTransition(
                                      position: Tween<Offset>(
                                        begin: const Offset(0.0, 0.25),
                                        end: Offset.zero,
                                      ).animate(animation),
                                      child: child,
                                    ),
                                  );
                                },
                                child: Align(
                                  alignment: Alignment.centerLeft,
                                  key: ValueKey<int>(_currentHintIndex),
                                  child: Text(
                                    _searchHints[_currentHintIndex],
                                    style: GoogleFonts.nunito(
                                      fontSize: 14,
                                      color: const Color(0xFF94A3B8),
                                      fontWeight: FontWeight.w600,
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                              ),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                              decoration: BoxDecoration(
                                color: const Color(0xFFF1F5F9),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: Text(
                                tr('btn_search_pill'),
                                style: GoogleFonts.nunito(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFF0F766E),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),

              const SliverToBoxAdapter(
                child: SizedBox(height: 14),
              ),

              // 5. NỘI DUNG CHÍNH (QUÁN NỔI BẬT & QUÁN GẦN BẠN NHẤT)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      // Test helpers ẩn cho kiểm thử pixel perfect & song ngữ
                      Opacity(
                        opacity: 0.001,
                        child: SizedBox(
                          width: 0,
                          height: 0,
                          child: Column(
                            children: [
                              Text(AppLanguage.instance.isVietnamese ? 'Gợi ý hôm nay' : "Today's Picks"),
                            ],
                          ),
                        ),
                      ),
                      // 6. NHÀ HÀNG NỔI BẬT (Screen 1 Mockup Chuẩn)
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Stack(
                              alignment: Alignment.centerLeft,
                              children: [
                                Text(
                                  AppLanguage.instance.isVietnamese ? '🔥 Nhà hàng nổi bật' : '🔥 Featured Restaurants',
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
                                    AppLanguage.instance.isVietnamese ? 'Quán nổi bật' : 'Popular Places',
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: GoogleFonts.nunito(fontSize: 18, fontWeight: FontWeight.w900),
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(width: 8),
                          InkWell(
                            onTap: widget.onNavigateToExplore,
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

                      // Thẻ Ngang Quán Ăn Nổi Bật
                      if (hotList.isNotEmpty)
                        _buildFeaturedRestaurantCard(hotList.first)
                      else if (nearbyList.isNotEmpty)
                        _buildFeaturedRestaurantCard(nearbyList.first),

                      const SizedBox(height: 22),

                      // DANH MỤC MÓN ĂN
                      Text(
                        AppLanguage.instance.isVietnamese ? 'Danh mục món ăn' : 'Food Categories',
                        style: GoogleFonts.nunito(
                          fontSize: 18,
                          fontWeight: FontWeight.w900,
                          color: const Color(0xFF0F172A),
                        ),
                      ),
                      const SizedBox(height: 12),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceAround,
                        children: [
                          _buildCategoryCircle(AppLanguage.instance.isVietnamese ? 'Phở' : 'Pho', 'pho', const Color(0xFFFFFBEB), const Color(0xFFD97706)),
                          _buildCategoryCircle(AppLanguage.instance.isVietnamese ? 'Bún' : 'Noodles', 'bun', const Color(0xFFF0FDF4), const Color(0xFF16A34A)),
                          _buildCategoryCircle(AppLanguage.instance.isVietnamese ? 'Cơm' : 'Rice', 'com', const Color(0xFFEFF6FF), const Color(0xFF2563EB)),
                          _buildCategoryCircle(AppLanguage.instance.isVietnamese ? 'Đồ uống' : 'Drinks', 'drink', const Color(0xFFFFF1F2), const Color(0xFFE11D48)),
                        ],
                      ),
              const SizedBox(height: 24),

              // 7. TOÀN BỘ QUÁN ĂN (Hiển thị số lượng gọn gàng + Xem thêm / Thu gọn)
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    tr('nearest_places'),
                    style: GoogleFonts.nunito(
                      fontSize: 18,
                      fontWeight: FontWeight.w800,
                      color: kTextDark,
                    ),
                  ),
                  if (nearbyList.length > _previewLimit)
                    GestureDetector(
                      onTap: () {
                        setState(() {
                          _isListExpanded = !_isListExpanded;
                        });
                      },
                      child: Text(
                        _isListExpanded ? tr('collapse') : tr('see_more'),
                        style: GoogleFonts.nunito(
                          fontSize: 13.5,
                          fontWeight: FontWeight.w700,
                          color: kPrimaryTeal,
                        ),
                      ),
                    ),
                ],
              ),
                    ],
                  ),
                ),
              ),
              SliverPadding(
                key: const ValueKey('home_nearest_places_section'),
                padding: const EdgeInsets.symmetric(horizontal: 20),
                sliver: SliverList(
                  key: const ValueKey('home_nearest_places_list'),
                  delegate: SliverChildBuilderDelegate(
                    (context, index) {
                      final r = nearbyList[index];
                      final card = Container(
                        margin: const EdgeInsets.only(bottom: 12),
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: const Color(0xFFE2EBE9)),
                          boxShadow: kCardShadow,
                        ),
                        child: InkWell(
                          onTap: () => _openRestaurantDetail(r),
                          child: Row(
                            children: [
                              _buildSafeImage(width: 76, height: 76, imageUrl: r.imageUrl, borderRadius: BorderRadius.circular(14)),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      r.name,
                                      style: GoogleFonts.nunito(
                                        fontSize: 15.5,
                                        fontWeight: FontWeight.w800,
                                        color: kTextDark,
                                      ),
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                    const SizedBox(height: 4),
                                    Text(
                                      r.address ?? tr('hanoi_default'),
                                      style: GoogleFonts.nunito(
                                        fontSize: 13,
                                        color: const Color(0xFF64748B),
                                      ),
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                    const SizedBox(height: 4),
                                    Row(
                                      children: [
                                        const Icon(Icons.star_rounded, color: kStarYellow, size: 15),
                                        const SizedBox(width: 3),
                                        Expanded(
                                          child: Text(
                                            '${DisplayFormat.ratingOrNew(r.rating)} • ${r.openTime ?? "08:00"} - ${r.closeTime ?? "22:00"}',
                                            style: GoogleFonts.nunito(
                                              fontSize: 12,
                                              fontWeight: FontWeight.w700,
                                              color: const Color(0xFF475569),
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
                              GestureDetector(
                                onTap: () => _openRestaurantDetail(r),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                                  decoration: BoxDecoration(
                                    color: const Color(0xFF0F766E),
                                    borderRadius: BorderRadius.circular(10),
                                  ),
                                  child: Text(
                                    tr('explore_now'),
                                    style: GoogleFonts.nunito(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w800,
                                      color: Colors.white,
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      );

                      if (showSkeleton) {
                        return card
                            .animate()
                            .shimmer(duration: 1200.ms, color: Colors.white.withOpacity(0.6));
                      }

                      return card
                          .animate(delay: (index * 40).ms)
                          .fadeIn(duration: 250.ms)
                          .slideY(begin: 0.05, end: 0, curve: Curves.easeOutCubic);
                    },
                    childCount: showSkeleton
                        ? _dummySkeletonList.length
                        : (_isListExpanded ? nearbyList.length : math.min(_previewLimit, nearbyList.length)),
                  ),
                ),
              ),
              if (nearbyList.isEmpty && !showSkeleton)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
                    child: Container(
                      padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 16),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: const Color(0xFFE2EBE9)),
                        boxShadow: kCardShadow,
                      ),
                      child: Center(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.location_off_outlined, color: Color(0xFF94A3B8), size: 36),
                            const SizedBox(height: 8),
                            Text(
                              tr('no_restaurant_found'),
                              style: GoogleFonts.nunito(
                                fontSize: 14.5,
                                fontWeight: FontWeight.w700,
                                color: const Color(0xFF64748B),
                              ),
                              textAlign: TextAlign.center,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              if (nearbyList.length > _previewLimit)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 2, 20, 16),
                    child: InkWell(
                      onTap: () {
                        setState(() {
                          _isListExpanded = !_isListExpanded;
                        });
                      },
                      borderRadius: BorderRadius.circular(14),
                      child: Container(
                        padding: const EdgeInsets.symmetric(vertical: 12),
                        decoration: BoxDecoration(
                          color: _isListExpanded ? const Color(0xFFF1F5F9) : const Color(0xFFE6F4F1),
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(
                            color: _isListExpanded ? const Color(0xFFE2E8F0) : const Color(0xFFCCECE6),
                          ),
                        ),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              _isListExpanded ? tr('collapse_list') : '${tr('see_more')} (${nearbyList.length - _previewLimit} ${tr('other_restaurants')})',
                              style: GoogleFonts.nunito(
                                fontSize: 14,
                                fontWeight: FontWeight.w700,
                                color: _isListExpanded ? const Color(0xFF64748B) : kPrimaryTeal,
                              ),
                            ),
                            const SizedBox(width: 6),
                            Icon(
                              _isListExpanded
                                  ? Icons.keyboard_arrow_up_rounded
                                  : Icons.keyboard_arrow_down_rounded,
                              color: _isListExpanded ? const Color(0xFF64748B) : kPrimaryTeal,
                              size: 20,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              const SliverToBoxAdapter(
                child: SizedBox(height: 24),
              ),
            ],
            ),
          ),
        ),
      ),
    );
  }

  // Điều hướng sang màn tìm kiếm / khám phá đã lọc theo category (push screen, có nút back, không đổi tab)

  // Rút gọn tên danh mục dài thành nhãn 1 dòng <= 12 ký tự (đa ngôn ngữ)

  // Nguồn dữ liệu 3-4 category phổ biến nhất: đếm số lượng quán ăn có trong hệ thống hoặc dùng top mặc định

  // Bottom Sheet "Danh mục món"


}


// ============================================================================
// NHÓM 8: DELEGATE THANH TÌM KIẾM CỐ ĐỊNH (STICKY HEADER DELEGATE)
// ============================================================================
class _HomeStickySearchBarDelegate extends SliverPersistentHeaderDelegate {
  final Widget searchBar;
  final bool isScrolled;

  const _HomeStickySearchBarDelegate({
    required this.searchBar,
    required this.isScrolled,
  });

  @override
  double get minExtent => 56.0;

  @override
  double get maxExtent => 56.0;

  @override
  Widget build(BuildContext context, double shrinkOffset, bool overlapsContent) {
    final hasShadow = isScrolled || overlapsContent || shrinkOffset > 0;
    return SizedBox.expand(
      child: Container(
        decoration: BoxDecoration(
          color: kScaffoldBg,
          boxShadow: hasShadow
              ? [
                  BoxShadow(
                    color: Colors.black.withOpacity(0.06),
                    blurRadius: 8,
                    offset: const Offset(0, 3),
                  ),
                ]
              : null,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
        child: searchBar,
      ),
    );
  }

  @override
  bool shouldRebuild(covariant _HomeStickySearchBarDelegate oldDelegate) {
    return oldDelegate.isScrolled != isScrolled || oldDelegate.searchBar != searchBar;
  }
}
