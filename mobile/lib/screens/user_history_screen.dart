import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/network_status.dart';
import '../services/offline_viewed_cache_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../widgets/app_animations.dart';
import 'restaurant_detail_screen.dart';

class UserHistoryScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse currentUser;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;

  const UserHistoryScreen({
    super.key,
    required this.api,
    required this.currentUser,
    this.onNavigateToMap,
  });

  @override
  State<UserHistoryScreen> createState() => _UserHistoryScreenState();
}

class _UserHistoryScreenState extends State<UserHistoryScreen> {
  List<UserHistoryItem> _items = [];
  bool _loading = true;
  bool _isOfflineFallback = false;
  String? _error;
  String? _filterAction; // null = all, 'view', 'click_route'

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  /// Loads cached viewed restaurants formatted as [UserHistoryItem] when offline or API fails.
  Future<List<UserHistoryItem>> _loadCachedHistoryFallback() async {
    if (_filterAction == 'click_route') return const [];
    final recent = await OfflineViewedCacheService.instance.getRecentRestaurants(
      userId: widget.currentUser.id,
    );
    final timestamps = await OfflineViewedCacheService.instance.getViewedTimestamps(
      userId: widget.currentUser.id,
    );
    return recent
        .map(
          (r) => UserHistoryItem(
            id: -r.id,
            userId: widget.currentUser.id,
            restaurantId: r.id,
            actionType: 'view',
            createdAt: timestamps[r.id] ?? '',
            restaurantName: r.name,
            restaurantAddress: r.address ?? '',
            restaurantImageUrl: r.rawImageUrl,
            restaurantRating: r.rating,
            restaurantReviewsCount: r.reviewsCount,
            latitude: r.latitude,
            longitude: r.longitude,
          ),
        )
        .toList(growable: false);
  }

  Future<void> _loadHistory() async {
    setState(() {
      _loading = true;
      _error = null;
      _isOfflineFallback = false;
    });
    if (NetworkStatus.instance.isOffline.value) {
      final cached = await _loadCachedHistoryFallback();
      if (!mounted) return;
      setState(() {
        _items = cached;
        _isOfflineFallback = cached.isNotEmpty;
        _loading = false;
      });
      return;
    }
    try {
      final list = await widget.api.getUserHistory(
        userId: widget.currentUser.id,
        actionType: _filterAction,
      );
      if (!mounted) return;
      setState(() {
        _items = list;
        _isOfflineFallback = false;
        _loading = false;
      });
    } catch (e) {
      final cached = await _loadCachedHistoryFallback();
      if (!mounted) return;
      if (cached.isNotEmpty) {
        setState(() {
          _items = cached;
          _isOfflineFallback = true;
          _loading = false;
        });
        return;
      }
      setState(() {
        _error = e.toString().replaceFirst('Exception: ', '');
        _loading = false;
      });
    }
  }

  String _formatDate(String iso) {
    final dt = DateTime.tryParse(iso)?.toLocal();
    if (dt == null) return iso;
    String pad(int n) => n.toString().padLeft(2, '0');
    return '${pad(dt.day)}/${pad(dt.month)}/${dt.year} ${pad(dt.hour)}:${pad(dt.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    return Scaffold(
      backgroundColor: kScaffoldBg,
      appBar: AppBar(
        backgroundColor: Colors.white,
        elevation: 0,
        title: Text(
          isVi ? 'Lịch sử đã xem & chỉ đường' : 'Viewed & Routed History',
          style: appFont(
            fontSize: 18,
            fontWeight: FontWeight.w700,
            color: kTextDark,
          ),
        ),
        iconTheme: const IconThemeData(color: kTextDark),
      ),
      body: Column(
        children: [
          if (_isOfflineFallback)
            Container(
              width: double.infinity,
              color: kAmberSoftBg,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  const Icon(Icons.wifi_off_rounded, size: 16, color: kPrimaryDark),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      isVi
                          ? 'Đang hiển thị lịch sử đã xem lưu ngoại tuyến.'
                          : 'Showing cached viewed history offline.',
                      style: appFont(fontSize: 12, fontWeight: FontWeight.w600, color: kTextDark),
                    ),
                  ),
                ],
              ),
            ),
          Container(
            color: Colors.white,
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
            child: MouseDraggable(
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                children: [
                  _FilterChipBtn(
                    label: isVi ? 'Tất cả' : 'All',
                    selected: _filterAction == null,
                    onTap: () {
                      _filterAction = null;
                      _loadHistory();
                    },
                  ),
                  const SizedBox(width: 8),
                  _FilterChipBtn(
                    label: isVi ? 'Đã xem' : 'Viewed',
                    selected: _filterAction == 'view',
                    onTap: () {
                      _filterAction = 'view';
                      _loadHistory();
                    },
                  ),
                  const SizedBox(width: 8),
                  _FilterChipBtn(
                    label: isVi ? 'Đã chỉ đường' : 'Routed',
                    selected: _filterAction == 'click_route',
                    onTap: () {
                      _filterAction = 'click_route';
                      _loadHistory();
                    },
                  ),
                ],
              ),
              ),
            ),
          ),
          Expanded(
            child: SmoothContentSwitcher(
              child: _loading
                  ? ListView.separated(
                      key: const ValueKey<String>('history_loading'),
                      padding: const EdgeInsets.all(16),
                    itemCount: 4,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (_, __) => ShimmerLoadingWrapper(
                      isLoading: true,
                      child: Container(
                        height: 82,
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: kBorderSubtle),
                        ),
                      ),
                    ),
                  )
                : _error != null
                    ? EditorialSheetEntrance(
                        key: const ValueKey<String>('history_error'),
                        child: Center(
                          child: Padding(
                            padding: const EdgeInsets.all(24),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(_error!, textAlign: TextAlign.center),
                                const SizedBox(height: 12),
                                PressableScale(
                                  child: ElevatedButton(
                                    onPressed: _loadHistory,
                                    child: Text(isVi ? 'Thử lại' : 'Retry'),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      )
                    : _items.isEmpty
                        ? EditorialSheetEntrance(
                            key: const ValueKey<String>('history_empty'),
                            child: Center(
                              child: Text(
                                isVi
                                    ? 'Bạn chưa có lịch sử xem hoặc chỉ đường nào.'
                                    : 'No viewed or routed history yet.',
                                style: appFont(color: kTextMuted, fontSize: 15),
                              ),
                            ),
                          )
                        : RefreshIndicator(
                            key: ValueKey<String>('history_list_${_filterAction ?? 'all'}'),
                            onRefresh: _loadHistory,
                            child: ListView.separated(
                              padding: const EdgeInsets.all(16),
                              itemCount: _items.length,
                              separatorBuilder: (_, __) => const SizedBox(height: 10),
                              itemBuilder: (context, index) {
                                final item = _items[index];
                                final isRoute = item.actionType == 'click_route';
                                final card = PressableScale(
                                  scale: 0.985,
                                  child: InkWell(
                                    borderRadius: BorderRadius.circular(14),
                                    onTap: () {
                                      Navigator.of(context).push(
                                        AppPageRoutes.fadeSlide(
                                          RestaurantDetailScreen(
                                            api: widget.api,
                                            restaurant: item.toRestaurant(),
                                            currentUser: widget.currentUser,
                                            onNavigateToMap: widget.onNavigateToMap,
                                          ),
                                        ),
                                      );
                                    },
                                    child: Container(
                                      padding: const EdgeInsets.all(12),
                                      decoration: BoxDecoration(
                                        color: Colors.white,
                                        borderRadius: BorderRadius.circular(14),
                                        border: Border.all(color: kBorderSubtle),
                                      ),
                                      child: Row(
                                        children: [
                                          Container(
                                            width: 42,
                                            height: 42,
                                            decoration: BoxDecoration(
                                              color: (isRoute ? kPrimaryTeal : kPrimary)
                                                  .withValues(alpha: 0.12),
                                              borderRadius: BorderRadius.circular(12),
                                            ),
                                            child: Icon(
                                              isRoute
                                                  ? Icons.directions_rounded
                                                  : Icons.visibility_rounded,
                                              color: isRoute ? kPrimaryTeal : kPrimary,
                                            ),
                                          ),
                                          const SizedBox(width: 12),
                                          Expanded(
                                            child: Column(
                                              crossAxisAlignment: CrossAxisAlignment.start,
                                              children: [
                                                Text(
                                                  DisplayFormat.restaurantName(item.restaurantName),
                                                  style: appFont(
                                                    fontSize: 15,
                                                    fontWeight: FontWeight.w700,
                                                    color: kTextDark,
                                                  ),
                                                ),
                                                if (item.restaurantAddress.isNotEmpty) ...[
                                                  const SizedBox(height: 2),
                                                  Text(
                                                    item.restaurantAddress,
                                                    maxLines: 1,
                                                    overflow: TextOverflow.ellipsis,
                                                    style: appFont(
                                                      fontSize: 13,
                                                      color: kTextMuted,
                                                    ),
                                                  ),
                                                ],
                                                const SizedBox(height: 4),
                                                Row(
                                                  children: [
                                                    Container(
                                                      padding: const EdgeInsets.symmetric(
                                                          horizontal: 8, vertical: 2),
                                                      decoration: BoxDecoration(
                                                        color: (isRoute ? kPrimaryTeal : kPrimary)
                                                            .withValues(alpha: 0.1),
                                                        borderRadius: BorderRadius.circular(6),
                                                      ),
                                                      child: Text(
                                                        isRoute
                                                            ? (isVi ? 'Đã chỉ đường' : 'Routed')
                                                            : (isVi ? 'Đã xem' : 'Viewed'),
                                                        style: appFont(
                                                          fontSize: 12,
                                                          fontWeight: FontWeight.w700,
                                                          color: isRoute ? kPrimaryTeal : kPrimary,
                                                        ),
                                                      ),
                                                    ),
                                                    const SizedBox(width: 8),
                                                    Flexible(
                                                      child: Text(
                                                        _formatDate(item.createdAt),
                                                        maxLines: 1,
                                                        overflow: TextOverflow.ellipsis,
                                                        style: appFont(
                                                          fontSize: 12,
                                                          color: kTextMuted,
                                                        ),
                                                      ),
                                                    ),
                                                  ],
                                                ),
                                              ],
                                            ),
                                          ),
                                          const Icon(Icons.chevron_right_rounded, color: kTextMuted),
                                        ],
                                      ),
                                    ),
                                  ),
                                );
                                return index < 8
                                    ? StaggeredFadeSlide(index: index, child: card)
                                    : card;
                              },
                            ),
                          ),
            ),
          ),
        ],
      ),
    );
  }
}

class _FilterChipBtn extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _FilterChipBtn({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedChipScale(
      selected: selected,
      onTap: onTap,
      child: AnimatedContainer(
        duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 200)),
        curve: AppAnimationConfig.entranceCurve,
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
        decoration: BoxDecoration(
          color: selected ? kPrimaryTeal : kScaffoldBg,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: selected ? kPrimaryTeal : kBorderSubtle),
        ),
        child: Text(
          label,
          style: appFont(
            fontSize: 13,
            fontWeight: FontWeight.w700,
            color: selected ? Colors.white : kTextDark,
          ),
        ),
      ),
    );
  }
}
