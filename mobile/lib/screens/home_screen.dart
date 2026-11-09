import 'dart:math' as math;
import 'dart:ui';
import 'explore_screen.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../widgets/restaurant_menu_widget.dart';
import '../widgets/search_history_block.dart';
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
  final FocusNode _searchFocusNode = FocusNode();
  bool _showSearchHistory = false;
  bool _isStickyScrolled = false;
  List<Restaurant> _restaurants = [];
  static final List<Category> _defaultCategories = [
    Category(id: 1, name: 'Phở, Bún & Món nước', displayOrder: 1, isActive: true),
    Category(id: 2, name: 'Cơm & Xôi', displayOrder: 2, isActive: true),
    Category(id: 3, name: 'Bánh mì', displayOrder: 3, isActive: true),
    Category(id: 4, name: 'Lẩu & Nướng', displayOrder: 4, isActive: true),
    Category(id: 5, name: 'Cà phê & Thức uống giải khát', displayOrder: 5, isActive: true),
    Category(id: 6, name: 'Đồ ăn vặt', displayOrder: 6, isActive: true),
    Category(id: 7, name: 'Ốc & Quán lai rai', displayOrder: 7, isActive: true),
    Category(id: 8, name: 'Bánh truyền thống & Món cuốn', displayOrder: 8, isActive: true),
    Category(id: 9, name: 'Chè & Tráng miệng', displayOrder: 9, isActive: true),
    Category(id: 10, name: 'Ẩm thực Chay & Thực dưỡng', displayOrder: 10, isActive: true),
  ];

  List<Category> _categories = _defaultCategories;
  ContextualRecommendation? _contextualRec;
  bool _isListExpanded = false;
  static const int _previewLimit = 3;
  bool _loading = false;
  String _selectedCity = 'Hà Nội';
  CurrentWeather? _currentWeather;
  double? _userLat;
  double? _userLon;
  String? _selectedCategory;

  @override
  void initState() {
    super.initState();
    _searchFocusNode.addListener(() {
      if (mounted) setState(() => _showSearchHistory = _searchFocusNode.hasFocus);
    });
    _loadData();
    _loadWeatherAndLocation();
  }

  @override
  void dispose() {
    _searchFocusNode.dispose();
    super.dispose();
  }

  Future<void> _loadData() async {
    setState(() => _loading = true);
    try {
      final listFuture = widget.api.getRestaurants(limit: 50);
      final catFuture = widget.api.getAllCategories();
      final list = await listFuture;
      List<Category> cats = [];
      try {
        cats = await catFuture;
      } catch (_) {}

      ContextualRecommendation? rec;
      try {
        rec = await widget.api.getContextualRecommendations(
          lat: _userLat ?? 21.0046,
          lon: _userLon ?? 105.9387,
          userId: widget.currentUser?.id,
          temp: _currentWeather?.temperature,
        );
      } catch (_) {}

      if (mounted) {
        setState(() {
          _restaurants = list;
          if (cats.isNotEmpty) {
            _categories = cats;
          }
          _contextualRec = rec;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  String _getCategoryDisplayName(String name) {
    final lower = name.toLowerCase().trim();
    if (lower.contains('phở') || lower.contains('bún')) {
      return tr('cat_noodles_short');
    }
    if (lower.contains('cơm') || lower.contains('xôi')) {
      return tr('cat_rice');
    }
    if (lower.contains('bánh mì') || lower.contains('bánh mỳ')) {
      return tr('cat_banhmi');
    }
    if (lower.contains('lẩu') || lower.contains('nướng')) {
      return tr('cat_bbq');
    }
    if (lower.contains('cà phê') || lower.contains('trà') || lower.contains('uống')) {
      return tr('cat_coffee_short');
    }
    if (lower.contains('vặt') || lower.contains('fast')) {
      return tr('cat_snacks');
    }
    if (lower.contains('ốc') || lower.contains('lai rai') || lower.contains('sản')) {
      return tr('cat_seafood_short');
    }
    if (lower.contains('bánh truyền thống') || lower.contains('cuốn')) {
      return tr('cat_traditional');
    }
    if (lower.contains('chè') || lower.contains('tráng miệng')) {
      return tr('cat_desserts');
    }
    if (lower.contains('chay') || lower.contains('thực dưỡng')) {
      return tr('cat_vegetarian_short');
    }
    if (lower.contains('việt')) return tr('cat_vietnamese');
    if (lower.contains('âu')) return tr('cat_western');
    if (lower.contains('hàn')) return tr('cat_korean');
    return name;
  }

  IconData _getCategoryIcon(String name) {
    final lower = name.toLowerCase();
    if (lower.contains('phở') || lower.contains('bún') || lower.contains('nước')) {
      return Icons.ramen_dining_rounded;
    }
    if (lower.contains('cơm') || lower.contains('xôi')) {
      return Icons.rice_bowl_rounded;
    }
    if (lower.contains('bánh mì') || lower.contains('bánh mỳ')) {
      return Icons.bakery_dining_rounded;
    }
    if (lower.contains('bánh truyền thống') || lower.contains('cuốn')) {
      return Icons.lunch_dining_rounded;
    }
    if (lower.contains('lẩu') || lower.contains('nướng')) {
      return Icons.outdoor_grill_rounded;
    }
    if (lower.contains('ốc') || lower.contains('rai') || lower.contains('sản')) {
      return Icons.sports_bar_rounded;
    }
    if (lower.contains('vặt') || lower.contains('fast')) {
      return Icons.fastfood_rounded;
    }
    if (lower.contains('chè') || lower.contains('tráng miệng')) {
      return Icons.icecream_rounded;
    }
    if (lower.contains('cà phê') || lower.contains('uống') || lower.contains('trà')) {
      return Icons.local_cafe_rounded;
    }
    if (lower.contains('chay') || lower.contains('thực dưỡng')) {
      return Icons.eco_rounded;
    }
    return Icons.restaurant_rounded;
  }

  Color _getCategoryColor(int index) {
    const colors = [
      Color(0xFFD97706),
      Color(0xFFEA580C),
      Color(0xFFCA8A04),
      Color(0xFF0F766E),
      Color(0xFFDD6B20),
      Color(0xFF0284C7),
      Color(0xFF7C3AED),
      Color(0xFFDB2777),
      Color(0xFF059669),
      Color(0xFF4F46E5),
    ];
    return colors[index % colors.length];
  }

  Color _getCategoryBgColor(int index) {
    const bgColors = [
      Color(0xFFFEF3C7),
      Color(0xFFFFEDD5),
      Color(0xFFFEF9C3),
      Color(0xFFE6F4F1),
      Color(0xFFFEEAD8),
      Color(0xFFE0F2FE),
      Color(0xFFF3E8FF),
      Color(0xFFFCE7F3),
      Color(0xFFD1FAE5),
      Color(0xFFEEF2FF),
    ];
    return bgColors[index % bgColors.length];
  }

  Future<void> _loadWeatherAndLocation() async {
    try {
      final loc = await LocationService.getDeviceLocation();
      if (loc != null && mounted) {
        setState(() {
          _userLat = loc['lat'];
          _userLon = loc['lon'];
        });
      }
    } catch (_) {}

    try {
      final w = await widget.api.getCurrentWeather(
        lat: _userLat ?? 21.0285,
        lon: _userLon ?? 105.8542,
      );
      if (mounted) {
        setState(() => _currentWeather = w);
      }
    } catch (_) {}
  }

  void _openRestaurantDetail(Restaurant restaurant) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => Stack(
        children: [
          GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => Navigator.of(ctx).pop(),
            child: const SizedBox.expand(),
          ),
          DraggableScrollableSheet(
            initialChildSize: 0.92,
            minChildSize: 0.5,
            maxChildSize: 0.95,
            builder: (_, scrollCtrl) => Container(
              decoration: const BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
              ),
              child: RestaurantMenuWidget(
                api: widget.api,
                restaurant: restaurant,
                scrollController: scrollCtrl,
                currentUser: widget.currentUser,
                onRequireLogin: widget.onRequireLogin,
                onNavigateToMap: widget.onNavigateToMap,
              ),
            ),
          ),
        ],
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
              height: 92,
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
                      fontSize: 13.5,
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
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF475569),
                          ),
                        ),
                      ] else ...[
                        Text(
                          tr('badge_new'),
                          style: GoogleFonts.nunito(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF0F766E),
                          ),
                        ),
                      ],
                      if (restaurant.distanceKm != null || restaurant.distanceMeters != null) ...[
                        const SizedBox(width: 4),
                        Text(
                          '• ${DisplayFormat.distanceDisplay(restaurant.distanceKm, distanceMeters: restaurant.distanceMeters)}',
                          style: GoogleFonts.nunito(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: const Color(0xFF64748B),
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
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final weatherTemp = _currentWeather != null ? '${_currentWeather!.temperature.round()}°C' : '28°C';
    final weatherDesc = _currentWeather != null && _currentWeather!.description.isNotEmpty
        ? _currentWeather!.description
        : tr('weather_cloudy');

    final displayList = widget.currentUser == null
        ? _restaurants.where((r) => r.isSponsor).toList()
        : _restaurants;
    final heroRestaurant = _contextualRec?.heroRestaurant ?? (displayList.isNotEmpty ? displayList.first : null);
    final hotList = displayList
        .where((r) => r.id != heroRestaurant?.id && (r.isSponsor || (r.rating != null && r.rating! >= 4.5)))
        .toList();
    if (hotList.isEmpty && displayList.length > 1) {
      hotList.addAll(displayList.where((r) => r.id != heroRestaurant?.id).take(4));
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
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  GestureDetector(
                                    onTap: _showCityPicker,
                                    child: Container(
                                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                                      decoration: BoxDecoration(
                                        color: Colors.white.withOpacity(0.90),
                                        borderRadius: BorderRadius.circular(16),
                                        border: Border.all(color: Colors.white, width: 1.2),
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
                                          Text(
                                            _selectedCity,
                                            style: GoogleFonts.nunito(
                                              fontSize: 13,
                                              fontWeight: FontWeight.w800,
                                              color: const Color(0xFF1E293B),
                                            ),
                                          ),
                                          const SizedBox(width: 3),
                                          const Icon(Icons.keyboard_arrow_down_rounded, color: Color(0xFF64748B), size: 16),
                                        ],
                                      ),
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    DisplayFormat.greetingByTime(),
                                    style: GoogleFonts.nunito(
                                      fontSize: 18,
                                      fontWeight: FontWeight.w900,
                                      color: const Color(0xFF0F172A),
                                      height: 1.15,
                                    ),
                                  ),
                                ],
                              ),
                              AppHeaderActions(
                                currentUser: widget.currentUser,
                                onNotificationTap: () {},
                                onAvatarTap: widget.onNavigateToAccount,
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
                                        WeatherSunCloudArt(width: 46, height: 42, condition: weatherDesc),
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
                                    const SizedBox(height: 3),
                                    Padding(
                                      padding: const EdgeInsets.only(left: 4),
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            _capitalize(weatherDesc),
                                            style: GoogleFonts.nunito(
                                              fontSize: 14.5,
                                              fontWeight: FontWeight.w700,
                                              color: const Color(0xFF334155),
                                            ),
                                          ),
                                          const SizedBox(height: 2),
                                          Text(
                                            _contextualRec?.context.weatherDesc.isNotEmpty == true
                                                ? '${tr('weather_suitable_prefix')} ${_contextualRec!.context.weatherDesc}'
                                                : tr('weather_suitable_default'),
                                            style: GoogleFonts.nunito(
                                              fontSize: 11.5,
                                              fontWeight: FontWeight.w600,
                                              color: const Color(0xFF475569),
                                            ),
                                            maxLines: 2,
                                            overflow: TextOverflow.ellipsis,
                                          ),
                                        ],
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

              // 3. STICKY SEARCH BAR: Dính ở top khi cuộn, cao ~44px, viền đơn không viền kép, shadow nhẹ khi cuộn
              SliverPersistentHeader(
                pinned: true,
                delegate: _HomeStickySearchBarDelegate(
                  isScrolled: _isStickyScrolled,
                  showSearchHistory: _showSearchHistory && SearchHistoryManager.history.isNotEmpty,
                  searchBar: Container(
                    height: 44,
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(25),
                      border: Border.all(color: const Color(0xFFE2EBE9)),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withOpacity(0.04),
                          blurRadius: 12,
                          offset: const Offset(0, 3),
                        ),
                      ],
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.search_rounded, color: Color(0xFF64748B), size: 22),
                        const SizedBox(width: 10),
                        Expanded(
                          child: TextField(
                            focusNode: _searchFocusNode,
                            style: GoogleFonts.nunito(
                              fontSize: 14.5,
                              color: const Color(0xFF1E293B),
                              fontWeight: FontWeight.w600,
                            ),
                            decoration: InputDecoration(
                              hintText: tr('search_place_dish'),
                              hintStyle: GoogleFonts.nunito(
                                fontSize: 14.5,
                                color: const Color(0xFF94A3B8),
                                fontWeight: FontWeight.w500,
                              ),
                              border: InputBorder.none,
                              enabledBorder: InputBorder.none,
                              focusedBorder: InputBorder.none,
                              disabledBorder: InputBorder.none,
                              errorBorder: InputBorder.none,
                              filled: false,
                              fillColor: Colors.transparent,
                              isDense: true,
                              contentPadding: const EdgeInsets.symmetric(vertical: 12),
                            ),
                            onSubmitted: (val) {
                              if (val.trim().isNotEmpty) {
                                SearchHistoryManager.add(val);
                              }
                              widget.onNavigateToExplore?.call();
                            },
                          ),
                        ),
                        if (_searchFocusNode.hasFocus)
                          IconButton(
                            icon: const Icon(Icons.close_rounded, size: 18, color: Color(0xFF94A3B8)),
                            onPressed: () => _searchFocusNode.unfocus(),
                          ),
                      ],
                    ),
                  ),
                  searchHistoryBlock: (_showSearchHistory && SearchHistoryManager.history.isNotEmpty)
                      ? SearchHistoryBlock(
                          onSelectQuery: (q) {
                            _searchFocusNode.unfocus();
                            widget.onNavigateToExplore?.call();
                          },
                          onClear: () {
                            setState(() {
                              SearchHistoryManager.clear();
                            });
                          },
                        )
                      : null,
                ),
              ),

              // Khoảng cách giữa thanh tìm kiếm và hàng chip danh mục
              const SliverToBoxAdapter(
                child: SizedBox(height: 10),
              ),

              // 4. HÀNG CHIP NHANH: Nút "Danh mục" mở Bottom Sheet + 3-4 Chip phổ biến nhất
              SliverToBoxAdapter(
                child: SizedBox(
                  height: 38,
                  child: ScrollConfiguration(
                    behavior: ScrollConfiguration.of(context).copyWith(scrollbars: false),
                    child: SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      physics: const BouncingScrollPhysics(),
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      child: Row(
                        children: [
                          // Chip cố định 1: "Danh mục" (Icon layout-grid + text, nền primary, chữ trắng)
                          Material(
                            color: kPrimary,
                            borderRadius: BorderRadius.circular(20),
                            child: InkWell(
                              onTap: _openCategoryBottomSheet,
                              borderRadius: BorderRadius.circular(20),
                              child: Container(
                                height: 38,
                                padding: const EdgeInsets.symmetric(horizontal: 14),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Icon(Icons.grid_view_rounded, size: 16, color: Colors.white),
                                    const SizedBox(width: 6),
                                    Text(
                                      tr('category_chip'),
                                      style: GoogleFonts.nunito(
                                        fontSize: 13.5,
                                        fontWeight: FontWeight.w800,
                                        color: Colors.white,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),

                          // 3-4 Chip category phổ biến nhất
                          ..._getPopularCategories().map((cat) {
                            final label = _getCategoryShortLabel(cat.name);
                            return Padding(
                              padding: const EdgeInsets.only(right: 8),
                              child: Material(
                                color: Colors.white,
                                borderRadius: BorderRadius.circular(20),
                                child: InkWell(
                                  onTap: () => _onSelectCategory(cat.name),
                                  borderRadius: BorderRadius.circular(20),
                                  child: Container(
                                    height: 38,
                                    padding: const EdgeInsets.symmetric(horizontal: 14),
                                    decoration: BoxDecoration(
                                      borderRadius: BorderRadius.circular(20),
                                      border: Border.all(color: const Color(0xFFE2E8F0)),
                                    ),
                                    alignment: Alignment.center,
                                    child: Text(
                                      label,
                                      maxLines: 1,
                                      softWrap: false,
                                      style: GoogleFonts.nunito(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w700,
                                        color: const Color(0xFF334155),
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            );
                          }),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
              const SliverToBoxAdapter(
                child: SizedBox(height: 18),
              ),
              // 5. GỢI Ý HÔM NAY + NỘI DUNG TIẾP THEO
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      // Gợi ý hôm nay + [Xem tất cả >]
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            tr('today_suggestions'),
                            style: GoogleFonts.nunito(
                              fontSize: 19,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF0F172A),
                            ),
                          ),
                          GestureDetector(
                            onTap: widget.onNavigateToExplore,
                            child: Row(
                              children: [
                                Text(
                                  tr('see_all'),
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

                      // Featured Card: Món gợi ý hôm nay (Pixel-Perfect Screen 2 Mockup)
                      if (heroRestaurant != null)
                        Builder(
                          builder: (context) {
                            final dishName = heroRestaurant.recommendation?.featuredDish.name ?? tr('featured_dish');
                            final distance = DisplayFormat.distanceDisplay(heroRestaurant.distanceKm, distanceMeters: heroRestaurant.distanceMeters);

                            return GestureDetector(
                              onTap: () => _openRestaurantDetail(heroRestaurant),
                              child: Container(
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(20),
                                  border: Border.all(color: const Color(0xFFE2EBE9)),
                                  boxShadow: [
                                    BoxShadow(
                                      color: Colors.black.withOpacity(0.04),
                                      blurRadius: 14,
                                      offset: const Offset(0, 4),
                                    ),
                                  ],
                                ),
                                padding: const EdgeInsets.all(12),
                                child: Row(
                                  children: [
                                    _buildSafeImage(
                                      width: 90,
                                      height: 90,
                                      borderRadius: BorderRadius.circular(16),
                                      imageUrl: heroRestaurant.imageUrl,
                                    ),
                                    const SizedBox(width: 14),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        mainAxisAlignment: MainAxisAlignment.center,
                                        children: [
                                          Text(
                                            dishName,
                                            style: GoogleFonts.nunito(
                                              fontSize: 17,
                                              fontWeight: FontWeight.w900,
                                              color: const Color(0xFF0F172A),
                                            ),
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                          ),
                                           const SizedBox(height: 2),
                                           Text(
                                             heroRestaurant.name,
                                             style: GoogleFonts.nunito(
                                               fontSize: 12,
                                               fontWeight: FontWeight.w600,
                                               color: const Color(0xFF64748B),
                                             ),
                                             maxLines: 1,
                                             overflow: TextOverflow.ellipsis,
                                           ),
                                           const SizedBox(height: 4),
                                          Row(
                                            children: [
                                              const Icon(Icons.star_rounded, color: kStarYellow, size: 16),
                                              const SizedBox(width: 4),
                                              Text(
                                                DisplayFormat.rating(heroRestaurant.rating) ?? tr('badge_new'),
                                                style: GoogleFonts.nunito(
                                                  fontSize: 12.5,
                                                  fontWeight: FontWeight.w700,
                                                  color: const Color(0xFF475569),
                                                ),
                                              ),
                                            ],
                                          ),
                                          const SizedBox(height: 4),
                                          Row(
                                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                            children: [
                                              Row(
                                                children: [
                                                  const Icon(Icons.location_on_rounded, color: Color(0xFF0284C7), size: 14),
                                                  const SizedBox(width: 3),
                                                  Text(
                                                    distance,
                                                    style: GoogleFonts.nunito(
                                                      fontSize: 12,
                                                      fontWeight: FontWeight.w600,
                                                      color: const Color(0xFF64748B),
                                                    ),
                                                  ),
                                                ],
                                              ),
                                              GestureDetector(
                                                onTap: () => _openRestaurantDetail(heroRestaurant),
                                                child: Container(
                                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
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
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                      
                            const SizedBox(height: 24),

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
                height: 160,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: hotList.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 12),
                  itemBuilder: (context, idx) => _buildHotCard(hotList[idx]),
                ),
              ),
              const SizedBox(height: 24),

              // 7. TOÀN BỘ QUÁN ĂN (Hiển thị số lượng gọn gàng + Xem thêm / Thu gọn)
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    tr('explore_restaurants'),
                    style: GoogleFonts.nunito(
                      fontSize: 18,
                      fontWeight: FontWeight.w800,
                      color: kTextDark,
                    ),
                  ),
                  if (displayList.length > _previewLimit)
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
                padding: const EdgeInsets.symmetric(horizontal: 20),
                sliver: SliverList(
                  delegate: SliverChildBuilderDelegate(
                    (context, index) {
                      final r = displayList[index];
                      return Container(
                        margin: const EdgeInsets.only(bottom: 12),
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: const Color(0xFFE2EBE9)),
                          boxShadow: [
                            BoxShadow(
                              color: Colors.black.withAlpha(5),
                              blurRadius: 8,
                              offset: const Offset(0, 2),
                            ),
                          ],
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
                                      r.address ?? 'Hà Nội',
                                      style: GoogleFonts.nunito(
                                        fontSize: 12,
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
                                            fontSize: 12.5,
                                            fontWeight: FontWeight.w700,
                                            color: const Color(0xFF334155),
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        Text(
                                          '• ${r.openTime ?? "08:00"} - ${r.closeTime ?? "22:00"}',
                                          style: GoogleFonts.nunito(
                                            fontSize: 11.5,
                                            color: const Color(0xFF64748B),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ],
                                ),
                              ),
                              IconButton(
                                icon: const Icon(Icons.favorite_border_rounded, color: kPrimaryTeal),
                                onPressed: () => _openRestaurantDetail(r),
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                    childCount: _isListExpanded
                        ? displayList.length
                        : math.min(_previewLimit, displayList.length),
                  ),
                ),
              ),
              if (displayList.length > _previewLimit)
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
                              _isListExpanded ? tr('collapse_list') : '${tr('see_more')} (${displayList.length - _previewLimit} ${tr('other_restaurants')})',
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
  void _onSelectCategory(String categoryName) {
    final filterCat = (categoryName == 'Tất cả' || categoryName == tr('cat_all')) ? null : categoryName;
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ExploreScreen(
          api: widget.api,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
          initialCategory: filterCat,
          onNavigateToMap: widget.onNavigateToMap,
          onNavigateToAccount: widget.onNavigateToAccount,
        ),
      ),
    );
  }

  // Rút gọn tên danh mục dài thành nhãn 1 dòng <= 12 ký tự (đa ngôn ngữ)
  String _getCategoryShortLabel(String name) {
    final lower = name.toLowerCase().trim();
    if (lower.contains('phở') || lower.contains('bún')) {
      return tr('cat_noodles_short');
    }
    if (lower.contains('cơm') || lower.contains('xôi')) {
      return tr('cat_rice');
    }
    if (lower.contains('bánh mì') || lower.contains('bánh mỳ')) {
      return tr('cat_banhmi');
    }
    if (lower.contains('cà phê') || lower.contains('trà') || lower.contains('uống')) {
      return tr('cat_coffee_short');
    }
    if (lower.contains('lẩu') || lower.contains('nướng')) {
      return tr('cat_bbq');
    }
    if (lower.contains('vặt') || lower.contains('fast')) {
      return tr('cat_snacks');
    }
    if (lower.contains('ốc') || lower.contains('lai rai') || lower.contains('sản')) {
      return tr('cat_seafood_short');
    }
    if (lower.contains('bánh truyền thống') || lower.contains('cuốn')) {
      return tr('cat_rolls');
    }
    if (lower.contains('chè') || lower.contains('tráng miệng')) {
      return tr('cat_dessert_short');
    }
    if (lower.contains('chay') || lower.contains('thực dưỡng')) {
      return tr('cat_veg_short');
    }
    if (lower.contains('việt')) return tr('cat_vietnamese');
    if (lower.contains('âu')) return tr('cat_western');
    if (lower.contains('hàn')) return tr('cat_korean');
    if (name.length > 12) {
      return '${name.substring(0, 11)}…';
    }
    return name;
  }

  // Nguồn dữ liệu 3-4 category phổ biến nhất: đếm số lượng quán ăn có trong hệ thống hoặc dùng top mặc định
  List<Category> _getPopularCategories() {
    final cats = _categories.isNotEmpty ? _categories : _defaultCategories;
    if (cats.length <= 4) {
      return cats;
    }
    if (_restaurants.isNotEmpty) {
      final counts = <int, int>{};
      for (final cat in cats) {
        final nameLower = cat.name.toLowerCase();
        final keywords = nameLower.split(RegExp(r'[,&/]')).map((e) => e.trim()).where((e) => e.isNotEmpty).toList();
        final count = _restaurants.where((r) {
          if (r.categoryId == cat.id) return true;
          final rName = r.name.toLowerCase();
          final rDesc = r.description?.toLowerCase() ?? '';
          return keywords.any((kw) => rName.contains(kw) || rDesc.contains(kw));
        }).length;
        counts[cat.id] = count;
      }
      final sorted = List<Category>.from(cats);
      sorted.sort((a, b) => (counts[b.id] ?? 0).compareTo(counts[a.id] ?? 0));
      final top = sorted.where((c) => (counts[c.id] ?? 0) > 0).take(4).toList();
      if (top.length >= 3) return top;
    }
    return cats.take(4).toList();
  }

  // Bottom Sheet "Danh mục món"
  void _openCategoryBottomSheet() {
    final cats = _categories.isNotEmpty ? _categories : _defaultCategories;
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return Container(
          constraints: BoxConstraints(
            maxHeight: MediaQuery.of(context).size.height * 0.60,
          ),
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: SafeArea(
            top: false,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                // Drag handle
                Center(
                  child: Container(
                    width: 38,
                    height: 4,
                    margin: const EdgeInsets.only(top: 10, bottom: 6),
                    decoration: BoxDecoration(
                      color: const Color(0xFFCBD5E1),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),

                // Tiêu đề "Danh mục món" + Nút X đóng
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 4, 12, 10),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        tr('category_menu_title'),
                        style: GoogleFonts.nunito(
                          fontSize: 17.5,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF1E293B),
                        ),
                      ),
                      IconButton(
                        icon: const Icon(Icons.close_rounded, size: 22, color: Color(0xFF64748B)),
                        constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
                        onPressed: () => Navigator.pop(ctx),
                      ),
                    ],
                  ),
                ),
                const Divider(height: 1, color: Color(0xFFF1F5F9)),

                // Lưới 3 cột: Ô đầu tiên là "Tất cả", sau đó là các category
                Flexible(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
                    child: GridView.count(
                      crossAxisCount: 3,
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      mainAxisSpacing: 16,
                      crossAxisSpacing: 12,
                      childAspectRatio: 0.95,
                      children: [
                        // Ô đầu tiên: "Tất cả"
                        _buildCategoryGridItem(
                          ctx: ctx,
                          label: tr('cat_all'),
                          icon: Icons.restaurant_menu_rounded,
                          onTap: () {
                            Navigator.pop(ctx);
                            _onSelectCategory('Tất cả');
                          },
                        ),

                        // Các category từ hệ thống
                        ...cats.map((c) {
                          return _buildCategoryGridItem(
                            ctx: ctx,
                            label: _getCategoryShortLabel(c.name),
                            icon: _getCategoryIcon(c.name),
                            onTap: () {
                              Navigator.pop(ctx);
                              _onSelectCategory(c.name);
                            },
                          );
                        }),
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
  }

  Widget _buildCategoryGridItem({
    required BuildContext ctx,
    required String label,
    required IconData icon,
    required VoidCallback onTap,
  }) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: Container(
          constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: const BoxDecoration(
                  color: kPrimarySoft,
                  shape: BoxShape.circle,
                ),
                child: Icon(icon, size: 22, color: kPrimary),
              ),
              const SizedBox(height: 6),
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                textAlign: TextAlign.center,
                style: GoogleFonts.nunito(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: const Color(0xFF1E293B),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showCityPicker() {
    showModalBottomSheet(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        final cities = ['Hà Nội', 'TP. Hồ Chí Minh', 'Đà Nẵng', 'Hải Phòng', 'Cần Thơ'];
        return SafeArea(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Padding(
                padding: const EdgeInsets.all(16.0),
                child: Text(
                  tr('select_city'),
                  style: GoogleFonts.nunito(fontSize: 18, fontWeight: FontWeight.w800),
                ),
              ),
              ...cities.map(
                (c) => ListTile(
                  title: Text(c, style: GoogleFonts.nunito(fontWeight: FontWeight.w600)),
                  trailing: _selectedCity == c ? const Icon(Icons.check, color: kPrimaryTeal) : null,
                  onTap: () {
                    setState(() => _selectedCity = c);
                    Navigator.pop(ctx);
                  },
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}


class _HomeStickySearchBarDelegate extends SliverPersistentHeaderDelegate {
  final Widget searchBar;
  final Widget? searchHistoryBlock;
  final bool isScrolled;
  final bool showSearchHistory;

  const _HomeStickySearchBarDelegate({
    required this.searchBar,
    this.searchHistoryBlock,
    required this.isScrolled,
    required this.showSearchHistory,
  });

  @override
  double get minExtent => showSearchHistory ? 210.0 : 56.0;

  @override
  double get maxExtent => showSearchHistory ? 210.0 : 56.0;

  @override
  Widget build(BuildContext context, double shrinkOffset, bool overlapsContent) {
    final hasShadow = isScrolled || overlapsContent || shrinkOffset > 0;
    return Container(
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
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          searchBar,
          if (showSearchHistory && searchHistoryBlock != null) ...[
            const SizedBox(height: 6),
            Flexible(
              child: SingleChildScrollView(
                physics: const NeverScrollableScrollPhysics(),
                child: searchHistoryBlock!,
              ),
            ),
          ],
        ],
      ),
    );
  }

  @override
  bool shouldRebuild(covariant _HomeStickySearchBarDelegate oldDelegate) {
    return oldDelegate.isScrolled != isScrolled ||
        oldDelegate.showSearchHistory != showSearchHistory ||
        oldDelegate.searchBar != searchBar ||
        oldDelegate.searchHistoryBlock != searchHistoryBlock;
  }
}
