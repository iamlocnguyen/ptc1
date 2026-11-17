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
  double? _userLat;
  double? _userLon;
  Timer? _hintTimer;
  int _currentHintIndex = 0;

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
    _hintTimer = Timer.periodic(const Duration(seconds: 3), (_) {
      if (mounted) {
        setState(() {
          _currentHintIndex = (_currentHintIndex + 1) % _searchHints.length;
        });
      }
    });
    _loadData();
    _loadWeatherAndLocation();
  }

  @override
  void dispose() {
    _hintTimer?.cancel();
    super.dispose();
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
  Widget _buildExploreHeroCtaBanner() {
    return Container(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF0F766E), Color(0xFF14B8A6)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFF0F766E).withOpacity(0.25),
            blurRadius: 14,
            offset: const Offset(0, 5),
          ),
        ],
      ),
      child: Row(
        children: [
          Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              color: Colors.white.withOpacity(0.2),
              shape: BoxShape.circle,
            ),
            child: const Icon(Icons.casino_rounded, color: Colors.white, size: 26),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                  margin: const EdgeInsets.only(bottom: 4),
                  decoration: BoxDecoration(
                    color: Colors.white.withOpacity(0.2),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    tr('today_suggestions'),
                    style: GoogleFonts.nunito(
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                    ),
                  ),
                ),
                Text(
                  tr('home_gacha_title'),
                  style: GoogleFonts.nunito(
                    fontSize: 15.5,
                    fontWeight: FontWeight.w800,
                    color: Colors.white,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  tr('home_gacha_desc'),
                  style: GoogleFonts.nunito(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: Colors.white.withOpacity(0.9),
                  ),
                ),
              ],
            ),
          ),
          Material(
            color: Colors.white,
            borderRadius: BorderRadius.circular(14),
            child: InkWell(
              onTap: widget.onNavigateToExplore,
              borderRadius: BorderRadius.circular(14),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      tr('btn_try_now'),
                      style: GoogleFonts.nunito(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w800,
                        color: const Color(0xFF0F766E),
                      ),
                    ),
                    const SizedBox(width: 3),
                    const Icon(Icons.arrow_forward_rounded, size: 14, color: Color(0xFF0F766E)),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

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
          errorBuilder: (_, __, ___) => _buildFallbackFoodImage(width, height, clipRadius),
        ),
      );
    }
    return _buildFallbackFoodImage(width, height, clipRadius);
  }

  Widget _buildFallbackFoodImage(double width, double height, BorderRadius radius) {
    return ClipRRect(
      borderRadius: radius,
      child: Image.asset(
        'assets/images/featured_food.jpg',
        width: width,
        height: height,
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => Container(
          width: width,
          height: height,
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              colors: [Color(0xFFFED7AA), Color(0xFFFDBA74)],
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
            ),
          ),
          child: const Center(
            child: Icon(Icons.ramen_dining_rounded, color: Color(0xFFC2410C), size: 34),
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
    final weatherTemp = _currentWeather != null ? '${_currentWeather!.temperature.round()}°C' : '28°C';
    final rawWeatherDesc = _currentWeather != null && _currentWeather!.description.isNotEmpty
        ? _currentWeather!.description
        : tr('weather_cloudy');
    final weatherDesc = DisplayFormat.weatherDescription(rawWeatherDesc);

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
    final hotList = sourceRestaurants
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
                          // 1. TOP BAR: [📍 Hà Nội ▾ + Sáng nay ăn gì nhỉ? ✨] ... [🔔] [Avatar] (Screen 2 Mockup Chuẩn)
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            crossAxisAlignment: CrossAxisAlignment.center,
                            children: [
                              Expanded(
                                child: Text(
                                  DisplayFormat.greetingByTime(),
                                  style: GoogleFonts.nunito(
                                    fontSize: 20,
                                    fontWeight: FontWeight.w900,
                                    color: const Color(0xFF0F172A),
                                    height: 1.15,
                                  ),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ),
                              const SizedBox(width: 8),
                              AppNotificationBell(
                                onTap: _openNotifications,
                              ),
                              const SizedBox(width: 8),
                              AppUserAvatar(
                                currentUser: widget.currentUser,
                                onTap: widget.onNavigateToAccount,
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),

                          // 2. WEATHER CARD (Khung kính mờ mờ dần từ trái qua phải ở phần bên phải, đầu bếp hòa tuyệt đối vào cảnh nền)
                          Stack(
                            clipBehavior: Clip.none,
                            children: [
                              // 1. Khung thẻ kính mờ (Fade mờ dần từ trái qua phải ở phần bên phải theo đúng vùng đánh dấu đỏ)
                              Positioned.fill(
                                child: ShaderMask(
                                  shaderCallback: (Rect bounds) {
                                    return const LinearGradient(
                                      begin: Alignment.centerLeft,
                                      end: Alignment.centerRight,
                                      colors: [
                                        Colors.white,
                                        Colors.white,
                                        Color(0x99FFFFFF), // 60% opacity ở 60% chiều ngang
                                        Colors.transparent, // Tan biến hoàn toàn vào cảnh nền ở 95%
                                      ],
                                      stops: [0.0, 0.45, 0.68, 0.95],
                                    ).createShader(bounds);
                                  },
                                  blendMode: BlendMode.dstIn,
                                  child: ClipRRect(
                                    borderRadius: BorderRadius.circular(24),
                                    child: BackdropFilter(
                                      filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
                                      child: Container(
                                        height: 116,
                                        decoration: BoxDecoration(
                                          borderRadius: BorderRadius.circular(24),
                                          gradient: LinearGradient(
                                            colors: [
                                              Colors.white.withOpacity(0.68),
                                              Colors.white.withOpacity(0.38),
                                            ],
                                            begin: Alignment.topLeft,
                                            end: Alignment.bottomRight,
                                          ),
                                          border: Border.all(
                                            color: Colors.white.withOpacity(0.75),
                                            width: 1.2,
                                          ),
                                          boxShadow: [
                                            BoxShadow(
                                              color: const Color(0xFF38BDF8).withOpacity(0.18),
                                              blurRadius: 24,
                                              offset: const Offset(0, 8),
                                            ),
                                            BoxShadow(
                                              color: const Color(0xFF0F3B4C).withOpacity(0.05),
                                              blurRadius: 10,
                                              offset: const Offset(0, 2),
                                            ),
                                          ],
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                              ),

                              // 2. Nội dung chữ & Icon thời tiết bên trái (giữ nguyên vị trí, sắc nét 100%)
                              Container(
                                height: 116,
                                padding: const EdgeInsets.fromLTRB(14, 8, 105, 8),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Row(
                                      children: [
                                        WeatherSunCloudArt(width: 46, height: 42, condition: rawWeatherDesc),
                                        const SizedBox(width: 8),
                                        Flexible(
                                          child: FittedBox(
                                            fit: BoxFit.scaleDown,
                                            alignment: Alignment.centerLeft,
                                            child: Text(
                                              weatherTemp,
                                              style: GoogleFonts.nunito(
                                                fontSize: 36,
                                                fontWeight: FontWeight.w900,
                                                color: const Color(0xFF0F172A),
                                                height: 1.05,
                                              ),
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 6),
                                    Padding(
                                      padding: const EdgeInsets.only(left: 4),
                                      child: Text(
                                        _capitalize(weatherDesc),
                                        style: GoogleFonts.nunito(
                                          fontSize: 16,
                                          fontWeight: FontWeight.w800,
                                          color: const Color(0xFF334155),
                                        ),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                    ),
                                  ],
                                ),
                              ),

                              // 3. Quầng sáng (Glow) phía sau nhân vật
                              Positioned(
                                top: -25,
                                right: -20,
                                child: IgnorePointer(
                                  child: ImageFiltered(
                                    imageFilter: ImageFilter.blur(sigmaX: 12, sigmaY: 12),
                                    child: Container(
                                      width: 220,
                                      height: 220,
                                      decoration: BoxDecoration(
                                        shape: BoxShape.circle,
                                        gradient: RadialGradient(
                                          center: const Alignment(0.0, 0.2),
                                          radius: 0.5,
                                          colors: [
                                            Colors.white.withOpacity(0.90),
                                            Colors.white.withOpacity(0.50),
                                            Colors.white.withOpacity(0.0),
                                          ],
                                          stops: const [0.0, 0.45, 1.0],
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                              ),

                              // 4. Drop shadow mềm của nhân vật (xanh đậm 25%, offset Y 9px, blur 15px)
                              Positioned(
                                top: 12,
                                right: 4,
                                child: IgnorePointer(
                                  child: ImageFiltered(
                                    imageFilter: ImageFilter.blur(sigmaX: 12, sigmaY: 12),
                                    child: ColorFiltered(
                                      colorFilter: ColorFilter.mode(
                                        const Color(0xFF1E3A5F).withOpacity(0.25),
                                        BlendMode.srcIn,
                                      ),
                                      child: Image.asset(
                                        'assets/images/anime_chef.png',
                                        width: 104,
                                        height: 104,
                                        fit: BoxFit.contain,
                                        errorBuilder: (_, __, ___) => const SizedBox.shrink(),
                                      ),
                                    ),
                                  ),
                                ),
                              ),

                              // 5. Nhân vật đầu bếp Anime (Mũ nhô lên 12px, lùi vào trong 18px)
                              Positioned(
                                top: 6,
                                right: 4,
                                child: Image.asset(
                                  'assets/images/anime_chef.png',
                                  width: 104,
                                  height: 104,
                                  fit: BoxFit.contain,
                                  errorBuilder: (_, __, ___) => const AnimeChefArt(width: 100, height: 100),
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

              // 4. HERO CTA BANNER: Bí ý tưởng? Bấm để AI chốt đơn
              SliverToBoxAdapter(
                child: _buildExploreHeroCtaBanner(),
              ),

              const SliverToBoxAdapter(
                child: SizedBox(height: 10),
              ),

              // 5. NỘI DUNG CHÍNH (QUÁN NỔI BẬT & QUÁN GẦN BẠN NHẤT)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                                            // 6. QUÁN NỔI BẬT [Hot] + [Xem thêm >]
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Row(
                            children: [
                              Text(
                                tr('hot_places'),
                                style: GoogleFonts.nunito(
                                  fontSize: 19,
                                  fontWeight: FontWeight.w800,
                                  color: const Color(0xFF0F172A),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                decoration: BoxDecoration(
                                  color: kBadgeRed,
                                  borderRadius: BorderRadius.circular(8),
                                ),
                                child: Text(
                          tr('badge_hot'),
                          style: GoogleFonts.nunito(
                            fontSize: 11,
                            fontWeight: FontWeight.w800,
                            color: Colors.white,
                          ),
                        ),
                      ),
                    ],
                  ),
                  GestureDetector(
                    onTap: widget.onNavigateToExplore,
                    child: Row(
                      children: [
                        Text(
                          tr('see_more'),
                          style: GoogleFonts.nunito(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: kPrimaryTeal,
                          ),
                        ),
                        const Icon(Icons.chevron_right, size: 18, color: kPrimaryTeal),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // Horizontal Cards: Danh sách Quán Nổi Bật Hot Thực Tế (Screen 2 Mockup)
              SizedBox(
                height: 205,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: hotList.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 12),
                  itemBuilder: (context, idx) {
                    final card = _buildHotCard(hotList[idx]);
                    if (showSkeleton) {
                      return card
                          .animate()
                          .shimmer(duration: 1200.ms, color: Colors.white.withOpacity(0.6));
                    }
                    return card
                        .animate(delay: (idx * 50).ms)
                        .fadeIn(duration: 250.ms)
                        .slideX(begin: 0.08, end: 0, curve: Curves.easeOutCubic);
                  },
                ),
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
                                        const Icon(Icons.star_rounded, color: kStarYellow, size: 16),
                                        const SizedBox(width: 3),
                                        Text(
                                          DisplayFormat.ratingOrNew(r.rating),
                                          style: GoogleFonts.nunito(
                                            fontSize: 13.5,
                                            fontWeight: FontWeight.w700,
                                            color: const Color(0xFF334155),
                                          ),
                                        ),
                                        const SizedBox(width: 6),
                                        Expanded(
                                          child: Text(
                                            '• ${r.openTime ?? "08:00"} - ${r.closeTime ?? "22:00"}',
                                            style: GoogleFonts.nunito(
                                              fontSize: 11.5,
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
