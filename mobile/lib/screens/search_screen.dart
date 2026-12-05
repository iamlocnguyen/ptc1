import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import '../utils/contextual_badge.dart';
import '../utils/display_format.dart';
import '../utils/helpers.dart';
import '../utils/location_guard.dart';
import '../widgets/app_animations.dart';
import '../widgets/editorial/contextual_badge_pill.dart';
import '../widgets/hero_tags.dart';
import '../widgets/map/cuisine_kind.dart';
import '../widgets/search_history_block.dart';
import 'restaurant_detail_screen.dart';

class SearchScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;
  final CurrentWeather? currentWeather;
  final double? userLat;
  final double? userLon;
  final List<Restaurant>? initialRestaurants;
  final String? initialQuery;

  const SearchScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    this.onNavigateToMap,
    this.currentWeather,
    this.userLat,
    this.userLon,
    this.initialRestaurants,
    this.initialQuery,
  });

  @override
  State<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends State<SearchScreen> {
  // ============================================================================
  // NHÓM 1: CONTROLLERS & BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  late final TextEditingController _searchController;
  final FocusNode _focusNode = FocusNode();
  Timer? _debounceTimer;

  List<Restaurant> _allRestaurants = [];
  List<Restaurant> _filteredRestaurants = [];
  bool _isLoading = false;
  bool _hasLoadError = false;
  String _currentQuery = '';
  CuisineKind? _selectedCuisine;

  IconData _cuisineIcon(CuisineKind kind) {
    switch (kind) {
      case CuisineKind.noodle:
        return Icons.ramen_dining_rounded;
      case CuisineKind.rice:
        return Icons.rice_bowl_rounded;
      case CuisineKind.grill:
        return Icons.local_fire_department_rounded;
      case CuisineKind.traditional:
        return Icons.lunch_dining_rounded;
      case CuisineKind.bar:
        return Icons.set_meal_rounded;
      case CuisineKind.vegetarian:
        return Icons.eco_rounded;
      case CuisineKind.dessert:
        return Icons.icecream_rounded;
      case CuisineKind.cafe:
        return Icons.local_cafe_rounded;
      case CuisineKind.bakery:
        return Icons.bakery_dining_rounded;
      case CuisineKind.fastFood:
        return Icons.fastfood_rounded;
      case CuisineKind.general:
        return Icons.restaurant_rounded;
    }
  }

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _currentQuery = widget.initialQuery ?? '';
    _searchController = TextEditingController(text: _currentQuery);

    SearchHistoryManager.init().then((_) {
      if (mounted) setState(() {});
    });

    if (widget.initialRestaurants != null && widget.initialRestaurants!.isNotEmpty) {
      _allRestaurants = _applySearchDistances(widget.initialRestaurants!);
      if (_currentQuery.trim().isNotEmpty) {
        _applyFilter(_currentQuery);
      }
    }
    // Luôn tải danh sách đầy đủ toàn bộ quán (200 quán) để tìm kiếm không bao giờ bị sót
    _fetchRestaurants();
  }

  @override
  void didUpdateWidget(covariant SearchScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.userLat != oldWidget.userLat || widget.userLon != oldWidget.userLon) {
      setState(() {
        _allRestaurants = _applySearchDistances(_allRestaurants);
        if (_currentQuery.trim().isNotEmpty) {
          _applyFilter(_currentQuery);
        }
      });
    }
  }

  /// Tính khoảng cách mặt cầu Haversine (đơn vị km) giữa 2 tọa độ địa lý hợp lệ.
  ///
  /// Tham số:
  ///   - [lat1], [lon1]: Vĩ độ và kinh độ điểm gốc (độ thập phân).
  ///   - [lat2], [lon2]: Vĩ độ và kinh độ quán ăn (độ thập phân).
  /// Trả về:
  ///   - Khoảng cách đường chim bay tính bằng km (`>= 0`).
  static double _haversineKm(double lat1, double lon1, double lat2, double lon2) {
    const degToRad = 0.017453292519943295;
    final a = 0.5 -
        math.cos((lat2 - lat1) * degToRad) / 2 +
        math.cos(lat1 * degToRad) *
            math.cos(lat2 * degToRad) *
            (1 - math.cos((lon2 - lon1) * degToRad)) /
            2;
    return (12742.0 * math.asin(math.sqrt(a.clamp(0.0, 1.0)))).toDouble();
  }

  /// Bổ sung khoảng cách thực tế cho danh sách quán trên màn hình Tìm kiếm khi API
  /// `/restaurants` không kèm sẵn trường `distance_km`.
  ///
  /// Mục đích:
  ///   Đồng bộ hiển thị khoảng cách (`m` / `km`) trên `SearchScreen` giống `HomeScreen` thay vì
  ///   luôn hiện nhãn chung `"Gần bạn"`, nhưng không cần thay đổi chữ ký `ApiService.getRestaurants`.
  /// Tham số:
  ///   - [source]: Danh sách quán thô từ `initialRestaurants` hoặc `getRestaurants`.
  /// Trả về:
  ///   - Danh sách `Restaurant` đã gán `distanceKm` và `distanceMeters` khi tọa độ hợp lệ.
  /// Edge case / Lỗi:
  ///   - Nếu caller truyền `userLat`/`userLon` bị lỗi (`NaN`, `Infinity`, ngoài miền `[-90,90]`/`[-180,180]`,
  ///     hoặc `(0, 0)`), hàm từ chối tính toán giả tạo và giữ nguyên để UI fallback về `"Gần bạn"`.
  ///   - Bảo toàn `distanceKm` PostGIS sẵn có nếu `> 0` và hữu hạn.
  List<Restaurant> _applySearchDistances(List<Restaurant> source) {
    final uLat = widget.userLat;
    final uLon = widget.userLon;

    // Từ chối tọa độ người dùng lỗi (NaN/Infinity/ngoài miền địa lý) để không bao giờ sinh "NaNm"
    if (uLat != null || uLon != null) {
      final validUserCoords = uLat != null &&
          uLon != null &&
          uLat.isFinite &&
          uLon.isFinite &&
          uLat.abs() <= 90.0 &&
          uLon.abs() <= 180.0 &&
          !(uLat == 0.0 && uLon == 0.0);
      if (!validUserCoords) {
        return List<Restaurant>.from(source);
      }
    }

    final anchor = LocationGuard.resolveQueryAnchor(
      deviceLat: uLat,
      deviceLon: uLon,
      isVietnamese: AppLanguage.instance.isVietnamese,
    );

    return source.map((r) {
      if (r.distanceKm != null && r.distanceKm!.isFinite && r.distanceKm! > 0) {
        return r.copyWith(
          distanceMeters: r.distanceMeters ?? (r.distanceKm! * 1000.0),
        );
      }
      if (!r.latitude.isFinite ||
          !r.longitude.isFinite ||
          r.latitude.abs() > 90.0 ||
          r.longitude.abs() > 180.0 ||
          (r.latitude == 0.0 && r.longitude == 0.0)) {
        return r;
      }
      final distKm = _haversineKm(anchor.lat, anchor.lon, r.latitude, r.longitude);
      if (!distKm.isFinite || distKm <= 0) return r;
      return r.copyWith(
        distanceKm: distKm,
        distanceMeters: distKm * 1000.0,
      );
    }).toList();
  }

  @override
  void dispose() {
    _debounceTimer?.cancel();
    _searchController.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & BỘ LỌC TÌM KIẾM (FETCH & FILTER LOGIC)
  // ============================================================================
  Future<void> _fetchRestaurants() async {
    if (_allRestaurants.isEmpty) {
      setState(() {
        _isLoading = true;
        _hasLoadError = false;
      });
    }
    try {
      final list = await widget.api.getRestaurants(limit: 200);
      if (mounted) {
        setState(() {
          _allRestaurants = _applySearchDistances(list);
          _isLoading = false;
          _hasLoadError = false;
          if (_currentQuery.trim().isNotEmpty) {
            _applyFilter(_currentQuery);
          }
        });
      }
    } catch (_) {
      if (mounted && _allRestaurants.isEmpty) {
        setState(() {
          _isLoading = false;
          _hasLoadError = true;
        });
      }
    }
  }

  void _onQueryChanged(String val) {
    _debounceTimer?.cancel();
    _debounceTimer = Timer(const Duration(milliseconds: 200), () {
      if (!mounted) return;
      setState(() {
        _selectedCuisine = null;
        _currentQuery = val.trim();
        _applyFilter(_currentQuery);
      });
    });
  }

  void _applyFilter(String query) {
    final cleanQuery = query.trim();
    if (cleanQuery.isEmpty) {
      _filteredRestaurants = [];
      return;
    }

    final queryLower = cleanQuery.toLowerCase();
    final queryNorm = _normalizeText(cleanQuery);
    final queryTokens = queryNorm.split(' ').where((t) => t.isNotEmpty).toList();

    final scoredList = <MapEntry<Restaurant, int>>[];

    for (final r in _allRestaurants) {
      final rawName = r.name.toLowerCase();
      final rawDesc = (r.description ?? '').toLowerCase();
      final nameNorm = _normalizeText(r.name);
      final descNorm = _normalizeText(r.description ?? '');

      // 1. Phân biệt khớp nguyên bản có dấu (rất quan trọng để tránh "phở" nhầm với "phố")
      bool hasOriginalMatch = rawName.contains(queryLower) || rawDesc.contains(queryLower);

      int score = 0;
      if (hasOriginalMatch) {
        score += 150;
      }

      // Khớp cả cụm từ không dấu trong tên quán
      if (nameNorm.contains(queryNorm)) {
        // Loại trừ trường hợp từ khóa là "pho" nhưng tên quán là "phố" (street)
        if (queryNorm == 'pho' && rawName.contains('phố') && !rawName.contains('phở')) {
          // Bỏ qua
        } else {
          score += 100;
          if (nameNorm.startsWith(queryNorm)) score += 20;
        }
      } else if (descNorm.contains(queryNorm)) {
        if (!(queryNorm == 'pho' && rawDesc.contains('phố') && !rawDesc.contains('phở'))) {
          score += 50;
        }
      }

      // Khớp theo từng từ khóa (Tokens)
      if (queryTokens.isNotEmpty) {
        int tokenMatchesInName = 0;
        int tokenMatchesInDesc = 0;

        for (final token in queryTokens) {
          if (nameNorm.contains(token)) {
            if (!(token == 'pho' && rawName.contains('phố') && !rawName.contains('phở'))) {
              tokenMatchesInName++;
            }
          }
          if (descNorm.contains(token)) {
            tokenMatchesInDesc++;
          }
        }

        if (tokenMatchesInName == queryTokens.length) {
          score += 60;
        } else if (tokenMatchesInName > 0) {
          score += 30 * tokenMatchesInName;
        }

        if (tokenMatchesInDesc > 0) {
          score += 15 * tokenMatchesInDesc;
        }

        score += _categorySynonymScore(queryNorm, nameNorm, descNorm);
      }

      if (score > 0) {
        if (r.rating != null && r.rating! > 0) {
          score += (r.rating! * 2).toInt();
        }
        scoredList.add(MapEntry(r, score));
      }
    }

    // Sắp xếp các quán theo độ khớp giảm dần và giới hạn tối đa 50 quán
    scoredList.sort((a, b) => b.value.compareTo(a.value));
    _filteredRestaurants = scoredList.map((e) => e.key).take(50).toList();
  }

  int _categorySynonymScore(String queryNorm, String nameNorm, String descNorm) {
    const synonyms = {
      'pho bo': ['pho', 'bo'],
      'beef pho': ['pho', 'bo'],
      'sauteed beef pho': ['pho', 'bo', 'tai'],
      'bun cha': ['bun', 'cha'],
      'bun bo': ['bun', 'bo', 'hue'],
      'hue beef noodle': ['bun', 'bo', 'hue'],
      'crab noodle soup': ['bun', 'rieu', 'cua'],
      'com tam': ['com', 'tam', 'suon'],
      'com tam suon': ['com', 'tam', 'suon'],
      'broken rice': ['com', 'tam', 'suon'],
      'tra sua': ['tra sua', 'tra', 'tea', 'bubble'],
      'milk tea': ['tra sua', 'tra', 'tea', 'bubble'],
      'ca phe': ['ca phe', 'coffee', 'cafe'],
      'ca phe muoi': ['ca phe', 'coffee'],
      'salted coffee': ['ca phe', 'coffee'],
      'egg coffee': ['ca phe', 'trung', 'coffee'],
      'lau': ['lau', 'hotpot'],
      'thai hotpot': ['lau', 'thai', 'hotpot'],
      'nuong': ['nuong', 'bbq'],
      'hotpot bbq': ['lau', 'nuong', 'bbq', 'hotpot'],
      'grilled bbq': ['nuong', 'bbq', 'thit'],
      'spicy noodles': ['mi', 'cay', 'noodle'],
      'banh mi': ['banh mi', 'bread'],
      'banh mi chao': ['banh mi', 'chao', 'pate'],
      'pan banh mi': ['banh mi', 'chao', 'pate'],
      'ga ran': ['ga', 'ran', 'chicken', 'fastfood', 'lotteria', 'kfc'],
      'fried chicken': ['ga', 'ran', 'chicken', 'fastfood', 'lotteria', 'kfc'],
      'oc': ['oc', 'hai san', 'seafood'],
      'che': ['che', 'kem'],
      'lotus coconut dessert': ['che', 'sen', 'dua'],
      'avocado smoothie': ['sinh to', 'bo', 'smoothie'],
    };

    int bonus = 0;
    synonyms.forEach((key, terms) {
      if (queryNorm == key || queryNorm.contains(key)) {
        for (final t in terms) {
          if (nameNorm.contains(t) || descNorm.contains(t)) {
            bonus += 25;
            break;
          }
        }
      }
    });
    return bonus;
  }

  // ============================================================================
  // NHÓM 4: TIỆN ÍCH CHUỖI & HÌNH ẢNH (HELPERS & IMAGES)
  // ============================================================================
  String _normalizeText(String str) {
    if (str.isEmpty) return '';
    var result = str.toLowerCase();
    const withDia = 'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ';
    const withoutDia = 'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd';
    for (int i = 0; i < withDia.length; i++) {
      result = result.replaceAll(withDia[i], withoutDia[i]);
    }
    return result.replaceAll(RegExp(r'[^a-z0-9\s]'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim();
  }

  String _resolveRestaurantImageUrl(Restaurant r) {
    if (r.imageUrl != null && r.imageUrl!.isNotEmpty) {
      return r.imageUrl!;
    }
    final text = '${r.name} ${r.description ?? ''}'.toLowerCase();
    if (text.contains('phở') || text.contains('bún') || text.contains('miến') || text.contains('mì')) {
      return 'https://images.unsplash.com/photo-1582878826629-29b7ad1cdc43?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('cơm') || text.contains('xôi') || text.contains('tấm') || text.contains('niêu')) {
      return 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('lẩu') || text.contains('nướng') || text.contains('bbq') || text.contains('bò')) {
      return 'https://images.unsplash.com/photo-1547592180-85f173990554?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('trà sữa') || text.contains('cà phê') || text.contains('coffee') || text.contains('tea')) {
      return 'https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('bánh mì')) {
      return 'https://images.unsplash.com/photo-1509722747041-616f39b57569?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('ốc') || text.contains('hải sản')) {
      return 'https://images.unsplash.com/photo-1534422298391-e4f8c172dddb?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('gà')) {
      return 'https://images.unsplash.com/photo-1626645738196-c2a7c87a8f58?w=800&auto=format&fit=crop&q=80';
    }
    if (text.contains('chè') || text.contains('kem')) {
      return 'https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=800&auto=format&fit=crop&q=80';
    }
    return 'https://images.unsplash.com/photo-1562967914-608f82629710?w=800&auto=format&fit=crop&q=80';
  }

  Widget _buildSafeImage({
    required double width,
    required double height,
    BorderRadius? borderRadius,
    required Restaurant restaurant,
    String? heroTag,
  }) {
    final clipRadius = borderRadius ?? BorderRadius.circular(12);
    final url = _resolveRestaurantImageUrl(restaurant);

    final image = ClipRRect(
      borderRadius: clipRadius,
      child: Image.network(
        url,
        width: width,
        height: height,
        cacheWidth: width.isFinite ? (width * MediaQuery.devicePixelRatioOf(context)).round() : null,
        cacheHeight: height.isFinite ? (height * MediaQuery.devicePixelRatioOf(context)).round() : null,
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => Image.asset(
          'assets/images/featured_food.jpg',
          width: width,
          height: height,
          fit: BoxFit.cover,
          errorBuilder: (_, __, ___) => Container(
            width: width,
            height: height,
            color: kAmberSoftBg,
            child: const Icon(Icons.restaurant_rounded, color: kAmberGold, size: 28),
          ),
        ),
      ),
    );

    if (heroTag == null) return image;
    return Hero(
      tag: heroTag,
      transitionOnUserGestures: true,
      child: image,
    );
  }

  // ============================================================================
  // NHÓM 5: XỬ LÝ HÀNH ĐỘNG TÌM KIẾM & ĐIỀU HƯỚNG (ACTIONS & NAVIGATION)
  // ============================================================================
  void _selectSearchTerm(String term) {
    _searchController.text = term;
    _searchController.selection = TextSelection.fromPosition(
      TextPosition(offset: term.length),
    );
    _focusNode.unfocus();
    setState(() {
      _selectedCuisine = null;
      _currentQuery = term;
      _applyFilter(term);
      if (_filteredRestaurants.isNotEmpty) {
        SearchHistoryManager.add(term);
      }
    });
  }

  void _selectCuisine(CuisineKind kind) {
    _focusNode.unfocus();
    _searchController.clear();
    final matched = _allRestaurants
        .where((r) => resolveCuisineKind(r.name, r.description) == kind)
        .toList();
    matched.sort((a, b) {
      final ratingCmp = (b.rating ?? 0.0).compareTo(a.rating ?? 0.0);
      if (ratingCmp != 0) return ratingCmp;
      return b.reviewsCount.compareTo(a.reviewsCount);
    });
    setState(() {
      _currentQuery = '';
      _selectedCuisine = kind;
      _filteredRestaurants = matched.take(50).toList();
    });
  }

  void _submitSearch(String term) {
    final trimmed = term.trim();
    _focusNode.unfocus();
    setState(() {
      _selectedCuisine = null;
      _currentQuery = trimmed;
      _applyFilter(trimmed);
      if (trimmed.isNotEmpty && _filteredRestaurants.isNotEmpty) {
        SearchHistoryManager.add(trimmed);
      }
    });
  }

  void _clearSearch() {
    _searchController.clear();
    setState(() {
      _selectedCuisine = null;
      _currentQuery = '';
      _filteredRestaurants = [];
    });
    _focusNode.requestFocus();
  }

  void _openRestaurantDetail(Restaurant restaurant, {String? heroTag}) {
    SearchHistoryManager.add(restaurant.name);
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

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final hasQuery = _currentQuery.isNotEmpty || _selectedCuisine != null;

    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: Column(
          children: [
            // TOP BAR: Nút Back + Search Input Box
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: kSurfaceWhite,
                border: const Border(bottom: BorderSide(color: kBorderColor)),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.03),
                    blurRadius: 8,
                    offset: const Offset(0, 2),
                  ),
                ],
              ),
              child: Row(
                children: [
                  IconButton(
                    icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 20, color: kTextDark),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                  Expanded(
                    child: Container(
                      height: 44,
                      padding: const EdgeInsets.symmetric(horizontal: 12),
                      decoration: BoxDecoration(
                        color: kSurfaceMuted,
                        borderRadius: BorderRadius.circular(24),
                        border: Border.all(color: kBorderColor),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.search_rounded, size: 20, color: kTextSecondary),
                          const SizedBox(width: 8),
                          Expanded(
                            child: TextField(
                              controller: _searchController,
                              focusNode: _focusNode,
                              autofocus: true,
                              style: appFont(
                                fontSize: 15,
                                fontWeight: FontWeight.w600,
                                color: kTextDark,
                              ),
                              decoration: InputDecoration(
                                hintText: tr('search_place_dish'),
                                hintStyle: appFont(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w500,
                                  color: kTextMuted,
                                ),
                                border: InputBorder.none,
                                enabledBorder: InputBorder.none,
                                focusedBorder: InputBorder.none,
                                filled: false,
                                fillColor: Colors.transparent,
                                isDense: true,
                                contentPadding: const EdgeInsets.symmetric(vertical: 10),
                              ),
                              onChanged: _onQueryChanged,
                              onSubmitted: _submitSearch,
                            ),
                          ),
                          if (_searchController.text.isNotEmpty || _selectedCuisine != null)
                            PressableScale(
                              scale: 0.9,
                              child: GestureDetector(
                                onTap: _clearSearch,
                                child: Container(
                                  padding: const EdgeInsets.all(4),
                                  decoration: const BoxDecoration(
                                    color: kBorderStrong,
                                    shape: BoxShape.circle,
                                  ),
                                  child: const Icon(Icons.close_rounded, size: 14, color: kTextDark),
                                ),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  PressableScale(
                    scale: 0.94,
                    child: TextButton(
                      onPressed: () => _submitSearch(_searchController.text),
                      style: TextButton.styleFrom(
                        padding: const EdgeInsets.symmetric(horizontal: 10),
                        foregroundColor: kPrimary,
                      ),
                      child: Text(
                        tr('btn_search'),
                        style: appFont(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: kPrimary,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),

            // BODY: Lịch sử/Trending HOẶC Kết quả tìm kiếm (chuyển trạng thái mượt)
            Expanded(
              child: SmoothContentSwitcher(
                child: _isLoading
                    ? ListView.separated(
                        key: const ValueKey<String>('search_loading'),
                        padding: const EdgeInsets.all(16),
                        itemCount: 4,
                        separatorBuilder: (_, __) => const SizedBox(height: 10),
                        itemBuilder: (_, __) => ShimmerLoadingWrapper(
                          isLoading: true,
                          child: Container(
                            height: 84,
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: kSurfaceWhite,
                              borderRadius: BorderRadius.circular(14),
                              border: Border.all(color: kBorderColor),
                            ),
                            child: Row(
                              children: [
                                Container(
                                  width: 60,
                                  height: 60,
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
                      )
                    : hasQuery
                        ? KeyedSubtree(
                            key: const ValueKey<String>('search_results'),
                            child: _buildSearchResults(),
                          )
                        : KeyedSubtree(
                            key: const ValueKey<String>('search_suggestions'),
                            child: _buildDefaultSuggestions(),
                          ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 7: WIDGETS THÀNH PHẦN CON (SUGGESTIONS & RESULTS)
  // ============================================================================
  Widget _buildDefaultSuggestions() {
    final historyList = SearchHistoryManager.history;

    return SizedBox.expand(
      child: SingleChildScrollView(
        physics: const BouncingScrollPhysics(),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
        child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // 1. Lịch sử tìm kiếm gần đây
          if (historyList.isNotEmpty) ...[
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Row(
                    children: [
                      const Icon(Icons.history_rounded, size: 18, color: kTextSecondary),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          tr('search_history'),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: appFont(
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                PressableScale(
                  scale: 0.94,
                  child: InkWell(
                    onTap: () {
                      setState(() {
                        SearchHistoryManager.clear();
                      });
                    },
                    borderRadius: BorderRadius.circular(6),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
                      child: Text(
                        tr('clear_all'),
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: kBadgeRed,
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: historyList.map((item) {
                final displayItem = DisplayFormat.searchTagLabel(item);
                return PressableScale(
                  scale: 0.96,
                  child: Container(
                    decoration: BoxDecoration(
                      color: kSurfaceWhite,
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: kBorderColor),
                    ),
                    child: Material(
                      color: Colors.transparent,
                      child: InkWell(
                        onTap: () => _selectSearchTerm(displayItem),
                        borderRadius: BorderRadius.circular(20),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Flexible(
                                child: Text(
                                  displayItem,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: appFont(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w600,
                                    color: kTextBody,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 6),
                              GestureDetector(
                                onTap: () {
                                  setState(() {
                                    SearchHistoryManager.remove(item);
                                  });
                                },
                                child: const Icon(Icons.close_rounded, size: 14, color: kTextMuted),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 24),
          ],

          if (_hasLoadError && _allRestaurants.isEmpty) ...[
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: kSurfaceWhite,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: kBorderColor),
              ),
              child: Row(
                children: [
                  const Icon(Icons.wifi_off_rounded, size: 16, color: kTextSecondary),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      tr('search_load_error'),
                      style: appFont(
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: kTextSecondary,
                      ),
                    ),
                  ),
                  TextButton(
                    onPressed: _fetchRestaurants,
                    style: TextButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                      minimumSize: Size.zero,
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      foregroundColor: kPrimary,
                    ),
                    child: Text(
                      tr('search_retry'),
                      style: appFont(fontSize: 13, fontWeight: FontWeight.w700),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 18),
          ],

          // 2. Thể loại ẩm thực (lưới 2 cột gọn gàng)
          Row(
            children: [
              const Icon(Icons.grid_view_rounded, size: 18, color: kPrimary),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  tr('step_category'),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: appFont(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: kTextDark,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          GridView.builder(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            itemCount: kCuisineLegendOrder.length,
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: 2,
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              mainAxisExtent: 64,
            ),
            itemBuilder: (context, index) {
              final kind = kCuisineLegendOrder[index];
              final spec = kCuisineSpecs[kind]!;
              return PressableScale(
                child: Material(
                  color: kSurfaceWhite,
                  borderRadius: BorderRadius.circular(14),
                  child: InkWell(
                    onTap: () => _selectCuisine(kind),
                    borderRadius: BorderRadius.circular(14),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: kBorderColor),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.02),
                            blurRadius: 4,
                            offset: const Offset(0, 1),
                          ),
                        ],
                      ),
                      child: Row(
                        children: [
                          Container(
                            width: 36,
                            height: 36,
                            decoration: BoxDecoration(
                              color: spec.color.withValues(alpha: 0.12),
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: Icon(
                              _cuisineIcon(kind),
                              size: 19,
                              color: spec.color,
                            ),
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              DisplayFormat.categoryLabel(spec.label),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: appFont(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w600,
                                color: kTextDark,
                                height: 1.25,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              );
            },
          ),
        ],
      ),
      ),
    );
  }

  Widget _buildSearchResults() {
    if (_filteredRestaurants.isEmpty) {
      return Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 72,
                height: 72,
                decoration: BoxDecoration(
                  color: kSurfaceMuted,
                  shape: BoxShape.circle,
                  border: Border.all(color: kBorderColor),
                ),
                child: const Icon(Icons.search_off_rounded, size: 36, color: kTextMuted),
              ),
              const SizedBox(height: 14),
              Text(
                tr('search_no_results'),
                style: appFont(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: kTextDark,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                tr('search_try_another'),
                textAlign: TextAlign.center,
                style: appFont(
                  fontSize: 14,
                  fontWeight: FontWeight.w500,
                  color: kTextSecondary,
                ),
              ),
            ],
          ),
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
          child: _selectedCuisine != null
              ? Row(
                  children: [
                    Container(
                      width: 10,
                      height: 10,
                      decoration: BoxDecoration(
                        color: kCuisineSpecs[_selectedCuisine!]!.color,
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        '${DisplayFormat.categoryLabel(kCuisineSpecs[_selectedCuisine!]!.label)} (${_filteredRestaurants.length})',
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: const Color(0xFF0F172A),
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    TextButton.icon(
                      onPressed: _clearSearch,
                      style: TextButton.styleFrom(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                        minimumSize: Size.zero,
                        tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                        foregroundColor: const Color(0xFF64748B),
                      ),
                      icon: const Icon(Icons.close_rounded, size: 15),
                      label: Text(
                        tr('clear_all'),
                        style: appFont(fontSize: 12, fontWeight: FontWeight.w600),
                      ),
                    ),
                  ],
                )
              : Text(
            _filteredRestaurants.length == 1
                ? trArgs('search_found_one', {'n': 1})
                : trArgs('search_found_other', {'n': _filteredRestaurants.length}),
            style: appFont(
              fontSize: 14,
              fontWeight: FontWeight.w700,
              color: kTextSecondary,
            ),
          ),
        ),
        Expanded(
          child: ListView.separated(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
            physics: const BouncingScrollPhysics(),
            itemCount: _filteredRestaurants.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (context, index) {
              final restaurant = _filteredRestaurants[index];
              return StaggeredFadeSlide(
                index: index,
                child: _buildRestaurantResultCard(restaurant, index: index),
              );
            },
          ),
        ),
      ],
    );
  }

  Widget _buildRestaurantResultCard(
    Restaurant restaurant, {
    int index = 0,
    int? rank,
    VoidCallback? onTap,
  }) {
    final open = isOpenNow(restaurant.openTime, restaurant.closeTime);
    final rating = DisplayFormat.rating(restaurant.rating);
    final distanceText = DisplayFormat.distanceDisplay(
      restaurant.distanceKm,
      distanceMeters: restaurant.distanceMeters,
    );
    final heroTag = rank == null
        ? HeroTags.restaurantImage(
            restaurant.id,
            scope: HeroScopes.searchResult,
            index: index,
          )
        : null;

    return PressableScale(
      child: InkWell(
        onTap: onTap ?? () => _openRestaurantDetail(restaurant, heroTag: heroTag),
        borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
          color: kSurfaceWhite,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: kBorderColor),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.03),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildSafeImage(
              width: 82,
              height: 82,
              borderRadius: BorderRadius.circular(12),
              restaurant: restaurant,
              heroTag: heroTag,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (rank != null) ...[
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                          decoration: BoxDecoration(
                            color: rank <= 3
                                ? const Color(0xFFFEF3C7)
                                : const Color(0xFFF1F5F9),
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            '#$rank',
                            style: appFont(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: rank <= 3
                                  ? const Color(0xFF92400E)
                                  : const Color(0xFF475569),
                            ),
                          ),
                        ),
                        const SizedBox(width: 6),
                      ],
                      Expanded(
                        child: Text(
                          DisplayFormat.restaurantName(
                            restaurant.name,
                            normalizeAllCaps: true,
                          ),
                          style: appFont(
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 4),
                  if (restaurant.address != null && restaurant.address!.isNotEmpty)
                    Text(
                      restaurant.address!,
                      style: appFont(
                        fontSize: 13,
                        fontWeight: FontWeight.w500,
                        color: kTextMuted,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    runSpacing: 4,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      if (rating != null)
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.star_rounded, size: 16, color: kAmberGold),
                            const SizedBox(width: 2),
                            Text(
                              rating,
                              style: appFont(
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                              ),
                            ),
                          ],
                        ),
                      if (distanceText.isNotEmpty)
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.place_rounded, size: 14, color: kTextMuted),
                            const SizedBox(width: 2),
                            Text(
                              distanceText,
                              style: appFont(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: kTextMuted,
                              ),
                            ),
                          ],
                        ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1.5),
                        decoration: BoxDecoration(
                          color: open ? kPrimarySoft : const Color(0xFFFCE8E8),
                          borderRadius: BorderRadius.circular(6),
                        ),
                        child: Text(
                          open ? tr('status_open') : tr('status_closed'),
                          style: appFont(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: open ? kBadgeGreen : kBadgeRed,
                          ),
                        ),
                      ),
                      if (ContextualBadgeResolver.resolve(
                            BadgeSlot.searchRestaurant,
                            BadgeInput.fromRestaurant(restaurant),
                          ) !=
                          null)
                        ContextualBadgePill(
                          badge: ContextualBadgeResolver.resolve(
                            BadgeSlot.searchRestaurant,
                            BadgeInput.fromRestaurant(restaurant),
                          )!,
                          surface: BadgeSurface.inline,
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
    );
  }
}
