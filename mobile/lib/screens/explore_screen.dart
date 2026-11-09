import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import 'restaurant_detail_screen.dart';
import '../widgets/search_history_block.dart';

/// Screen 5 trong thiết kế: Màn hình Khám Phá Quán Ăn (Explore Screen)
/// Header: Khám phá quán ăn, Chips (Tất cả, Gần tôi, Ưu đãi, Đánh giá cao)
/// Banner: Ưu đãi đặc biệt Giảm đến 30%, Danh sách quán ăn
class ExploreScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final String? initialCategory;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;
  final VoidCallback? onNavigateToAccount;
  final ScrollController? scrollController;

  const ExploreScreen({
    super.key,
    required this.api,
    this.currentUser,
    required this.onRequireLogin,
    this.initialCategory,
    this.onNavigateToMap,
    this.onNavigateToAccount,
    this.scrollController,
  });

  @override
  State<ExploreScreen> createState() => _ExploreScreenState();
}

class _ExploreScreenState extends State<ExploreScreen> {
  final FocusNode _searchFocusNode = FocusNode();
  bool _showSearchHistory = false;
  List<Restaurant> _restaurants = [];
  bool _loading = false;
  String _searchQuery = '';
  final TextEditingController _searchController = TextEditingController();

  int _selectedFilterIndex = 0;
  List<String> get _filterChips => [
    tr('cat_all'),
    tr('filter_near_me'),
    tr('filter_deals'),
    tr('filter_top_rated'),
  ];

  @override
  void initState() {
    super.initState();
    if (widget.initialCategory != null &&
        widget.initialCategory!.isNotEmpty &&
        widget.initialCategory != 'Tất cả' &&
        widget.initialCategory != tr('cat_all')) {
      _searchController.text = widget.initialCategory!;
      _searchQuery = widget.initialCategory!;
    }
    _loadData();
  }

  @override
  void didUpdateWidget(ExploreScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser != oldWidget.currentUser) {
      _loadData();
    }
  }

  @override
  void dispose() {
    _searchFocusNode.dispose();
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadData() async {
    setState(() => _loading = true);
    try {
      final list = await widget.api.getRestaurants(limit: 50);
      if (mounted) {
        setState(() {
          _restaurants = list;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _restaurants = [];
          _loading = false;
        });
      }
    }
  }

  void _openDetail(Restaurant res) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => RestaurantDetailScreen(
          api: widget.api,
          restaurant: res,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
          onNavigateToMap: widget.onNavigateToMap,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    // REQ-016: Khách vãng lai chỉ hiển thị quán is_sponsor = true
    final displayList = widget.currentUser == null
        ? _restaurants.where((r) => r.isSponsor).toList()
        : _restaurants;

    final filteredList = displayList.where((r) {
      if (_searchQuery.trim().isNotEmpty) {
        final q = _searchQuery.toLowerCase();
        final keywords = q.split(RegExp(r'[,&/]')).map((e) => e.trim()).where((e) => e.isNotEmpty).toList();
        final match = keywords.any((kw) =>
            r.name.toLowerCase().contains(kw) ||
            (r.address?.toLowerCase().contains(kw) ?? false) ||
            (r.description?.toLowerCase().contains(kw) ?? false));
        if (!match) return false;
      }
      if (_selectedFilterIndex == 1) {
        // Gần tôi: khoảng cách < 3km hoặc rating cao
        return (r.distanceKm != null && r.distanceKm! <= 3.0) || r.isSponsor;
      } else if (_selectedFilterIndex == 2) {
        // Ưu đãi: quán có tag giảm giá hoặc isSponsor
        return r.isSponsor || (r.specialDiets.any((d) => d.toLowerCase().contains('giảm')));
      } else if (_selectedFilterIndex == 3) {
        // Đánh giá cao: rating >= 4.6
        return (r.rating ?? 0) >= 4.6;
      }
      return true;
    }).toList();

    return Scaffold(
      backgroundColor: const Color(0xFFF7FAF9),
      body: SafeArea(
        child: RefreshIndicator(
          color: kPrimaryTeal,
          onRefresh: _loadData,
          child: CustomScrollView(
            controller: widget.scrollController,
            slivers: [
              // 1. TOP HEADER (Screen 5: Back + Title "Khám phá quán ăn" + Filter icon)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
                  child: Row(
                    children: [
                      GestureDetector(
                        onTap: () => Navigator.of(context).maybePop(),
                        child: Container(
                          width: 36,
                          height: 36,
                          decoration: BoxDecoration(
                            color: Colors.white,
                            shape: BoxShape.circle,
                            border: Border.all(color: const Color(0xFFE2EBE9)),
                          ),
                          child: const Icon(Icons.arrow_back_ios_new_rounded, size: 16, color: Color(0xFF1E293B)),
                        ),
                      ),
                      Expanded(
                        child: Center(
                          child: Text(
                            tr('explore_places'),
                            style: TextStyle(
                              fontFamily: 'Nunito',
                              fontSize: 18,
                              fontWeight: FontWeight.w800,
                              color: Color(0xFF0F2423),
                            ),
                          ),
                        ),
                      ),
                      Container(
                        width: 36,
                        height: 36,
                        decoration: BoxDecoration(
                          color: Colors.white,
                          shape: BoxShape.circle,
                          border: Border.all(color: const Color(0xFFE2EBE9)),
                        ),
                        child: const Icon(Icons.swap_horiz_rounded, size: 18, color: Color(0xFF0F766E)),
                      ),
                    ],
                  ),
                ),
              ),

              // 2. SEARCH BAR: "Tìm quán, món ăn..." + Lịch sử tìm kiếm
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        height: 48,
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(24),
                          border: Border.all(color: const Color(0xFFE2EBE9)),
                          boxShadow: [
                            BoxShadow(
                              color: Colors.black.withOpacity(0.03),
                              blurRadius: 8,
                              offset: const Offset(0, 2),
                            ),
                          ],
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.search_rounded, color: Color(0xFF64748B), size: 20),
                            const SizedBox(width: 8),
                            Expanded(
                              child: TextField(
                                controller: _searchController,
                                focusNode: _searchFocusNode,
                                onChanged: (val) => setState(() => _searchQuery = val),
                                onSubmitted: (val) {
                                  if (val.trim().isNotEmpty) {
                                    SearchHistoryManager.add(val);
                                  }
                                },
                                style: GoogleFonts.nunito(fontSize: 14, color: const Color(0xFF0F2423)),
                                decoration: InputDecoration(
                                  hintText: tr('search_place_hint'),
                                  border: InputBorder.none,
                                  enabledBorder: InputBorder.none,
                                  focusedBorder: InputBorder.none,
                                  isDense: true,
                                  contentPadding: EdgeInsets.zero,
                                ),
                              ),
                            ),
                            if (_searchQuery.isNotEmpty)
                              GestureDetector(
                                onTap: () {
                                  _searchController.clear();
                                  setState(() => _searchQuery = '');
                                },
                                child: const Icon(Icons.close_rounded, size: 18, color: Color(0xFF64748B)),
                              ),
                          ],
                        ),
                      ),
                      if (_showSearchHistory && SearchHistoryManager.history.isNotEmpty)
                        SearchHistoryBlock(
                          onSelectQuery: (q) {
                            _searchController.text = q;
                            setState(() => _searchQuery = q);
                            _searchFocusNode.unfocus();
                          },
                          onClear: () {
                            setState(() {
                              SearchHistoryManager.clear();
                            });
                          },
                        ),
                    ],
                  ),
                ),
              ),

              // 3. FILTER CHIPS: [Tất cả] [Gần tôi] [Ưu đãi] [Đánh giá cao]
              SliverToBoxAdapter(
                child: SizedBox(
                  height: 44,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
                    itemCount: _filterChips.length,
                    separatorBuilder: (_, __) => const SizedBox(width: 8),
                    itemBuilder: (context, idx) {
                      final isSelected = _selectedFilterIndex == idx;
                      return GestureDetector(
                        onTap: () => setState(() => _selectedFilterIndex = idx),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 200),
                          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                          decoration: BoxDecoration(
                            color: isSelected ? kPrimaryTeal : Colors.white,
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(
                              color: isSelected ? kPrimaryTeal : const Color(0xFFE2EBE9),
                              width: 1.2,
                            ),
                          ),
                          child: Center(
                            child: Text(
                              _filterChips[idx],
                              style: GoogleFonts.nunito(
                                fontSize: 13,
                                fontWeight: isSelected ? FontWeight.w800 : FontWeight.w600,
                                color: isSelected ? Colors.white : const Color(0xFF475569),
                              ),
                            ),
                          ),
                        ),
                      );
                    },
                  ),
                ),
              ),
              const SliverToBoxAdapter(child: SizedBox(height: 8)),

              // 4. PROMO BANNER: "Ưu đãi đặc biệt Giảm đến 30%" + [Săn ngay ➔]
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                  child: Container(
                    height: 120,
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [Color(0xFF0F766E), Color(0xFF0284C7)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                      borderRadius: BorderRadius.circular(20),
                      boxShadow: [
                        BoxShadow(
                          color: const Color(0xFF0F766E).withOpacity(0.25),
                          blurRadius: 12,
                          offset: const Offset(0, 4),
                        ),
                      ],
                    ),
                    child: Stack(
                      children: [
                        // Nội dung chữ bên trái
                        Padding(
                          padding: const EdgeInsets.fromLTRB(18, 16, 120, 16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Text(
                                tr('special_deal'),
                                style: GoogleFonts.nunito(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w700,
                                  color: const Color(0xFFCCFBF1),
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                tr('discount_up_to_30'),
                                style: GoogleFonts.nunito(
                                  fontSize: 22,
                                  fontWeight: FontWeight.w900,
                                  color: Colors.white,
                                  height: 1.1,
                                ),
                              ),
                              const SizedBox(height: 8),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(16),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Text(
                                      tr('claim_now'),
                                      style: GoogleFonts.nunito(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w800,
                                        color: const Color(0xFF0F766E),
                                      ),
                                    ),
                                    const SizedBox(width: 4),
                                    const Icon(Icons.arrow_forward_rounded, size: 14, color: Color(0xFF0F766E)),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                        // Ảnh bát mì thơm lừng bên phải
                        Positioned(
                          right: 12,
                          bottom: 10,
                          top: 10,
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(16),
                            child: Image.network(
                              'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=300',
                              width: 100,
                              height: 100,
                              fit: BoxFit.cover,
                              errorBuilder: (_, __, ___) => Image.asset(
                                'assets/images/featured_food.jpg',
                                width: 100,
                                height: 100,
                                fit: BoxFit.cover,
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              const SliverToBoxAdapter(child: SizedBox(height: 10)),

              // Tiêu đề danh sách tương thích unit test
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        tr('explore_restaurants'),
                        style: GoogleFonts.nunito(
                          fontSize: 17,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF0F2423),
                        ),
                      ),
                      Text(
                        '${filteredList.length} ${tr('restaurants_count')}',
                        style: GoogleFonts.nunito(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w600,
                          color: const Color(0xFF64748B),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // 5. DANH SÁCH QUÁN ĂN (Screen 5 Mockup)
              _loading
                  ? const SliverToBoxAdapter(
                      child: Center(
                        child: Padding(
                          padding: EdgeInsets.all(32),
                          child: CircularProgressIndicator(),
                        ),
                      ),
                    )
                  : filteredList.isEmpty
                      ? SliverToBoxAdapter(
                          child: Padding(
                            padding: const EdgeInsets.all(32),
                            child: Center(
                              child: Text(
                                tr('no_restaurant_found'),
                                style: GoogleFonts.nunito(color: const Color(0xFF64748B)),
                              ),
                            ),
                          ),
                        )
                      : SliverList(
                          delegate: SliverChildBuilderDelegate(
                            (context, index) {
                              if (index >= filteredList.length) return null;
                              final res = filteredList[index];
                              return _buildRestaurantCard(res, index);
                            },
                            childCount: filteredList.length,
                          ),
                        ),

              const SliverToBoxAdapter(child: SizedBox(height: 24)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildRestaurantCard(Restaurant res, [int index = 0]) {
    final rating = DisplayFormat.rating(res.rating);
    final distance = DisplayFormat.distanceDisplay(res.distanceKm, distanceMeters: res.distanceMeters);
    final hasDiscount = res.specialDiets.any((d) => d.toLowerCase().contains('giảm')) || res.isSponsor;

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: GestureDetector(
        onTap: () => _openDetail(res),
        child: Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: const Color(0xFFE2EBE9)),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withOpacity(0.03),
                blurRadius: 8,
                offset: const Offset(0, 2),
              ),
            ],
          ),
          child: Row(
            children: [
              // Ảnh thumbnail vuông bo góc
              ClipRRect(
                borderRadius: BorderRadius.circular(14),
                child: Container(
                  width: 84,
                  height: 84,
                  color: const Color(0xFFF1F5F9),
                  child: (res.imageUrl != null && res.imageUrl!.isNotEmpty)
                      ? Image.network(
                          res.imageUrl!,
                          fit: BoxFit.cover,
                          errorBuilder: (_, __, ___) => Image.asset(
                            'assets/images/featured_food.jpg',
                            fit: BoxFit.cover,
                          ),
                        )
                      : Image.asset(
                          'assets/images/featured_food.jpg',
                          fit: BoxFit.cover,
                        ),
                ),
              ),
              const SizedBox(width: 12),

              // Thông tin ở giữa
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            res.name,
                            style: GoogleFonts.nunito(
                              fontSize: 15,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF0F2423),
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                        if (hasDiscount) ...[
                          const SizedBox(width: 4),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                            decoration: BoxDecoration(
                              color: const Color(0xFFFFF1F2),
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text(
                              res.isSponsor ? tr('sponsored') : tr('featured'),
                              style: GoogleFonts.nunito(
                                fontSize: 10,
                                fontWeight: FontWeight.w800,
                                color: const Color(0xFFE11D48),
                              ),
                            ),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 4),
                    // Rating & Reviews
                    Row(
                      children: [
                        if (rating != null) ...[
                          const Icon(Icons.star_rounded, color: kStarYellow, size: 15),
                          const SizedBox(width: 3),
                          Text(
                            rating,
                            style: GoogleFonts.nunito(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: const Color(0xFF334155),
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
                      ],
                    ),
                    // Distance & Opening hours
                    Row(
                      children: [
                        const Icon(Icons.location_on_outlined, size: 13, color: Color(0xFF64748B)),
                        const SizedBox(width: 2),
                        Text(
                          '$distance • ${tr('open_time')}: ${res.openingHours ?? "08:00 - 22:00"}',
                          style: GoogleFonts.nunito(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                            color: const Color(0xFF64748B),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ],
                ),
              ),

              // Icon Bookmark / Heart bên phải
              IconButton(
                icon: const Icon(Icons.bookmark_border_rounded, color: Color(0xFF94A3B8), size: 22),
                onPressed: () {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text('${tr('saved_restaurant_prefix')} ${res.name}'),
                      duration: const Duration(seconds: 1),
                    ),
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}
