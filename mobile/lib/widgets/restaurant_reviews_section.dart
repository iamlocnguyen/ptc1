import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/network_status.dart';
import '../services/offline_viewed_cache_service.dart';
import '../theme/app_colors.dart';
import '../utils/helpers.dart';
import 'app_animations.dart';

/// Widget tái dùng hiển thị đánh giá cộng đồng & form chấm sao/bình luận cho quán ăn
class RestaurantReviewsSection extends StatefulWidget {
  final ApiService api;
  final Restaurant restaurant;
  final RoleLoginResponse? currentUser;
  final VoidCallback? onRequireLogin;
  final void Function(double? newRating, int newCount)? onRatingUpdated;

  const RestaurantReviewsSection({
    super.key,
    required this.api,
    required this.restaurant,
    this.currentUser,
    this.onRequireLogin,
    this.onRatingUpdated,
  });

  @override
  State<RestaurantReviewsSection> createState() => _RestaurantReviewsSectionState();
}

class _RestaurantReviewsSectionState extends State<RestaurantReviewsSection> {
  RestaurantReviewsData? _data;
  bool _loading = true;
  bool _submitting = false;
  bool _isEditing = false;
  bool _offlineNoCache = false;
  int _selectedRating = 5;
  final TextEditingController _commentController = TextEditingController();
  RestaurantReview? _myReview;

  @override
  void initState() {
    super.initState();
    _loadReviews();
  }

  @override
  void didUpdateWidget(covariant RestaurantReviewsSection oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.restaurant.id != widget.restaurant.id ||
        oldWidget.currentUser?.id != widget.currentUser?.id) {
      _loadReviews();
    }
  }

  @override
  void dispose() {
    _commentController.dispose();
    super.dispose();
  }

  void _applyReviewsData(RestaurantReviewsData data, int? userId) {
    RestaurantReview? mine;
    if (userId != null) {
      for (final r in data.reviews) {
        if (r.userId == userId) {
          mine = r;
          break;
        }
      }
    }
    setState(() {
      _data = data;
      _myReview = mine;
      _offlineNoCache = false;
      if (mine != null) {
        _selectedRating = mine.rating;
        _commentController.text = mine.comment ?? '';
      } else {
        _selectedRating = 5;
        _commentController.clear();
        _isEditing = false;
      }
      _loading = false;
    });
  }

  Future<void> _loadReviews() async {
    final restaurantId = widget.restaurant.id;
    final userId = widget.currentUser?.id;
    setState(() {
      _loading = true;
      _offlineNoCache = false;
    });
    final cached = await OfflineViewedCacheService.instance.getReviews(restaurantId);
    if (!mounted || restaurantId != widget.restaurant.id || userId != widget.currentUser?.id) {
      return;
    }
    if (cached != null) {
      _applyReviewsData(cached, userId);
    }
    if (NetworkStatus.instance.isOffline.value) {
      setState(() {
        _loading = false;
        _offlineNoCache = cached == null;
      });
      return;
    }
    try {
      final data = await widget.api.getRestaurantReviews(restaurantId);
      if (!mounted) return;
      if (restaurantId != widget.restaurant.id || userId != widget.currentUser?.id) return;
      _applyReviewsData(data, userId);
      OfflineViewedCacheService.instance
          .saveReviews(
            restaurantId,
            data,
            pinnedIds: FavoriteRestaurantsService().cachedIdsFor(userId),
          )
          .ignore();
    } catch (_) {
      if (mounted) {
        setState(() {
          _loading = false;
          _offlineNoCache = cached == null;
        });
      }
    }
  }

  Future<void> _submitReview() async {
    if (widget.currentUser == null) {
      widget.onRequireLogin?.call();
      return;
    }
    setState(() => _submitting = true);
    try {
      final res = await widget.api.submitRestaurantReview(
        restaurantId: widget.restaurant.id,
        userId: widget.currentUser!.id,
        rating: _selectedRating,
        comment: _commentController.text.trim(),
      );
      final newRating = (res['average_rating'] as num?)?.toDouble();
      final newCount = (res['reviews_count'] as num?)?.toInt() ?? 0;
      widget.onRatingUpdated?.call(newRating, newCount);
      _isEditing = false;
      await _loadReviews();
      if (mounted) {
        ScaffoldMessenger.of(context)
          ..clearSnackBars()
          ..showSnackBar(
            SnackBar(
              content: Text(AppLanguage.instance.isVietnamese
                  ? 'Đã lưu đánh giá của bạn!'
                  : 'Your review has been saved!'),
              backgroundColor: kPrimaryTeal,
              duration: const Duration(seconds: 2),
            ),
          );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(formatErrorMessage(e))),
        );
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _deleteMyReview() async {
    if (widget.currentUser == null || _myReview == null) return;
    setState(() => _submitting = true);
    try {
      final res = await widget.api.deleteRestaurantReview(
        restaurantId: widget.restaurant.id,
        userId: widget.currentUser!.id,
      );
      final newRating = (res['average_rating'] as num?)?.toDouble();
      final newCount = (res['reviews_count'] as num?)?.toInt() ?? 0;
      widget.onRatingUpdated?.call(newRating, newCount);
      _commentController.clear();
      _selectedRating = 5;
      _isEditing = false;
      await _loadReviews();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(formatErrorMessage(e))),
        );
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  String _formatDate(String iso) {
    try {
      final dt = DateTime.parse(iso).toLocal();
      return '${dt.day.toString().padLeft(2, '0')}/${dt.month.toString().padLeft(2, '0')}/${dt.year}';
    } catch (_) {
      return '';
    }
  }

  @override
  Widget build(BuildContext context) {
    final avgRating = _data?.averageRating ?? widget.restaurant.rating;
    final reviews = _data?.reviews ?? [];
    final isVi = AppLanguage.instance.isVietnamese;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // 1. Tóm tắt điểm số + phân bố sao
        Row(
          children: [
            if (avgRating != null)
              AnimatedCounter(
                value: avgRating,
                fractionDigits: 1,
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  color: kPrimaryTeal,
                ),
              )
            else
              Text(
                '--',
                style: appFont(
                  fontSize: 32,
                  fontWeight: FontWeight.w700,
                  color: kPrimaryTeal,
                ),
              ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: List.generate(
                      5,
                      (i) => Icon(
                        Icons.star_rounded,
                        size: 17,
                        color: i < (avgRating ?? 0).round() ? kStarYellow : Colors.grey.shade300,
                      ),
                    ),
                  ),
                  Text(
                    'Đánh giá thực khách',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: appFont(fontSize: 13, color: const Color(0xFF64748B)),
                  ),
                ],
              ),
            ),
          ],
        ),
        if (reviews.isNotEmpty) ...[
          const SizedBox(height: 10),
          Column(
            children: List.generate(5, (idx) {
              final starLevel = 5 - idx;
              final count = reviews.where((r) => r.rating == starLevel).length;
              final ratio = count / reviews.length;
              return Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  children: [
                    SizedBox(
                      width: 24,
                      child: Text(
                        '$starLevel★',
                        style: appFont(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: const Color(0xFF64748B),
                        ),
                      ),
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: AnimatedProgressBar(
                        value: ratio,
                        height: 6,
                        backgroundColor: const Color(0xFFE7E4DD),
                        fillColor: kStarYellow,
                      ),
                    ),
                    const SizedBox(width: 8),
                    SizedBox(
                      width: 22,
                      child: Text(
                        '$count',
                        textAlign: TextAlign.right,
                        style: appFont(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: const Color(0xFF64748B),
                        ),
                      ),
                    ),
                  ],
                ),
              );
            }),
          ),
        ],
        const SizedBox(height: 16),

        // 2. Form đánh giá (khi chưa đánh giá / đang sửa) hoặc nút đăng nhập (Guest)
        if (widget.currentUser == null || _myReview == null || _isEditing) ...[
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: const Color(0xFFF8FAFC),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: const Color(0xFFE2E8F0)),
            ),
            child: widget.currentUser == null
                ? Row(
                    children: [
                      const Icon(Icons.rate_review_outlined, color: kPrimaryTeal, size: 22),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          'Hãy trải nghiệm món ngon và chia sẻ đánh giá thực tế của bạn về quán nhé!',
                          style: appFont(fontSize: 13, color: const Color(0xFF475569)),
                        ),
                      ),
                      const SizedBox(width: 8),
                      FilledButton(
                        style: FilledButton.styleFrom(
                          backgroundColor: kPrimaryTeal,
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                        onPressed: widget.onRequireLogin,
                        child: Text(
                          'Đăng nhập',
                          style: appFont(fontSize: 13, fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  )
                : Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            _myReview != null
                                ? (isVi ? 'Đánh giá của bạn' : 'Your review')
                                : (isVi ? 'Viết đánh giá của bạn' : 'Write your review'),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: const Color(0xFF0F172A),
                            ),
                          ),
                        ),
                        if (_myReview != null)
                          TextButton(
                            onPressed: _submitting ? null : _deleteMyReview,
                            style: TextButton.styleFrom(
                              foregroundColor: Colors.red.shade600,
                              padding: const EdgeInsets.symmetric(horizontal: 8),
                              minimumSize: Size.zero,
                              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                            ),
                            child: Text(
                              isVi ? 'Xóa' : 'Delete',
                              style: appFont(fontSize: 13, fontWeight: FontWeight.w700),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      children: List.generate(5, (index) {
                        final star = index + 1;
                        final isSelected = star <= _selectedRating;
                        final isFocusStar = star == _selectedRating;
                        return GestureDetector(
                          onTap: () {
                            HapticFeedback.selectionClick();
                            setState(() => _selectedRating = star);
                          },
                          child: Padding(
                            padding: const EdgeInsets.only(right: 4),
                            child: AnimatedScale(
                              scale: isFocusStar ? 1.18 : (isSelected ? 1.05 : 0.96),
                              duration: AppAnimationConfig.scaled(
                                context,
                                const Duration(milliseconds: 180),
                              ),
                              curve: Curves.easeOutBack,
                              child: Icon(
                                Icons.star_rounded,
                                size: 28,
                                color: isSelected ? kStarYellow : const Color(0xFFCBD5E1),
                              ),
                            ),
                          ),
                        );
                      }),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _commentController,
                      maxLines: 3,
                      maxLength: 1000,
                      scrollPadding: const EdgeInsets.only(bottom: 120),
                      decoration: InputDecoration(
                        hintText: isVi
                            ? 'Chia sẻ cảm nhận về món ăn, không gian, phục vụ...'
                            : 'Share your thoughts about food, service, atmosphere...',
                        hintStyle: appFont(fontSize: 13, color: const Color(0xFF94A3B8)),
                        filled: true,
                        fillColor: Colors.white,
                        counterStyle: appFont(fontSize: 12, color: const Color(0xFF94A3B8)),
                        contentPadding: const EdgeInsets.all(12),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(12),
                          borderSide: const BorderSide(color: Color(0xFFCBD5E1)),
                        ),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.end,
                      children: [
                        if (_myReview != null) ...[
                          TextButton(
                            onPressed: _submitting ? null : () => setState(() => _isEditing = false),
                            child: Text(
                              isVi ? 'Hủy' : 'Cancel',
                              style: appFont(
                                fontWeight: FontWeight.w600,
                                fontSize: 13,
                                color: const Color(0xFF64748B),
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                        ],
                        FilledButton(
                          style: FilledButton.styleFrom(
                            backgroundColor: kPrimaryTeal,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                          onPressed: _submitting ? null : _submitReview,
                          child: Text(
                            _submitting
                                ? (isVi ? 'Đang gửi...' : 'Submitting...')
                                : (_myReview != null
                                    ? (isVi ? 'Cập nhật đánh giá' : 'Update review')
                                    : (isVi ? 'Gửi đánh giá' : 'Submit review')),
                            style: appFont(fontWeight: FontWeight.w700, fontSize: 13),
                          ),
                        ),
                      ],
                    ),
                    ],
                  ),
          ),
          const SizedBox(height: 16),
        ],

        // 3. Danh sách đánh giá cộng đồng
        if (_loading)
          Column(
            children: List.generate(
              2,
              (_) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: ShimmerLoadingWrapper(
                  isLoading: true,
                  child: Container(
                    height: 76,
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                    ),
                  ),
                ),
              ),
            ),
          )
        else if (reviews.isEmpty)
          EditorialSheetEntrance(
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Text(
                _offlineNoCache
                    ? (isVi
                        ? 'Không có kết nối mạng để tải đánh giá quán ăn.'
                        : 'No internet connection to load restaurant reviews.')
                    : (isVi
                        ? 'Chưa có bình luận chi tiết nào. Hãy là người đầu tiên chia sẻ trải nghiệm!'
                        : 'No written reviews yet. Be the first to share your experience!'),
                style: appFont(fontSize: 13, color: const Color(0xFF64748B)),
              ),
            ),
          )
        else
          ...List.generate(reviews.length, (i) {
            final rev = reviews[i];
            final isMine = widget.currentUser != null && rev.userId == widget.currentUser!.id;
            final card = Container(
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: const Color(0xFFE2E8F0)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      CircleAvatar(
                        radius: 14,
                        backgroundColor: kPrimarySoft,
                        child: Text(
                          rev.userName.isNotEmpty ? rev.userName[0].toUpperCase() : 'U',
                          style: appFont(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: kPrimaryTeal,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          rev.userName,
                          style: appFont(
                            fontSize: 14,
                            fontWeight: FontWeight.w700,
                            color: const Color(0xFF0F172A),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                      Text(
                        _formatDate(rev.updatedAt),
                        style: appFont(fontSize: 12, color: const Color(0xFF94A3B8)),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      ...List.generate(
                        5,
                        (idx) => Icon(
                          Icons.star_rounded,
                          size: 14,
                          color: idx < rev.rating ? kStarYellow : Colors.grey.shade300,
                        ),
                      ),
                      const Spacer(),
                      if (isMine && !_isEditing) ...[
                        TextButton(
                          onPressed: _submitting ? null : () => setState(() => _isEditing = true),
                          style: TextButton.styleFrom(
                            foregroundColor: kPrimaryTeal,
                            padding: const EdgeInsets.symmetric(horizontal: 6),
                            minimumSize: Size.zero,
                            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                          ),
                          child: Text(
                            isVi ? 'Sửa' : 'Edit',
                            style: appFont(fontSize: 12, fontWeight: FontWeight.w700),
                          ),
                        ),
                        TextButton(
                          onPressed: _submitting ? null : _deleteMyReview,
                          style: TextButton.styleFrom(
                            foregroundColor: Colors.red.shade600,
                            padding: const EdgeInsets.symmetric(horizontal: 6),
                            minimumSize: Size.zero,
                            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                          ),
                          child: Text(
                            isVi ? 'Xóa' : 'Delete',
                            style: appFont(fontSize: 12, fontWeight: FontWeight.w700),
                          ),
                        ),
                      ],
                    ],
                  ),
                  if (rev.comment != null && rev.comment!.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Text(
                      rev.comment!,
                      style: appFont(
                        fontSize: 13,
                        color: const Color(0xFF334155),
                        height: 1.4,
                      ),
                    ),
                  ],
                ],
              ),
            );
            return i < 8 ? StaggeredFadeSlide(index: i, child: card) : card;
          }),
      ],
    );
  }
}
