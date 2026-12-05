import 'package:fl_chart/fl_chart.dart';
import '../theme/app_typography.dart';
import 'package:flutter/material.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_dishes_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/preference_tracker.dart';
import '../theme/app_colors.dart';
import '../utils/contextual_badge.dart';
import '../utils/display_format.dart';
import 'app_animations.dart';
import 'editorial/contextual_badge_pill.dart';
import 'restaurant_reviews_section.dart';


// ==========================================
// CLIENT MENU & FAVOURITING (GUEST-FIRST)
// ==========================================
class RestaurantMenuWidget extends StatefulWidget {
  final ApiService api;
  final Restaurant restaurant;
  final ScrollController scrollController;
  final RoleLoginResponse? currentUser;
  final VoidCallback onRequireLogin;
  final void Function(double lat, double lon, [Restaurant? restaurant])? onNavigateToMap;

  const RestaurantMenuWidget({
    super.key,
    required this.api,
    required this.restaurant,
    required this.scrollController,
    this.currentUser,
    required this.onRequireLogin,
    this.onNavigateToMap,
  });

  @override
  State<RestaurantMenuWidget> createState() => _RestaurantMenuWidgetState();
}

class _RestaurantMenuWidgetState extends State<RestaurantMenuWidget> {
  // ============================================================================
  // NHÓM 1: CONTROLLERS & BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  List<Category> _categories = [];
  List<Dish> _dishes = [];
  Set<int> _favouriteDishIds = {};
  bool _isRestaurantSaved = false;
  int? _selectedCategoryId;
  String _searchQuery = '';
  final TextEditingController _searchController = TextEditingController();
  bool _loading = true;
  String? _error;
  int _selectedTabIndex = 0;

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    FavoriteDishesService().addListener(_onFavDishesChanged);
    FavoriteRestaurantsService().addListener(_onFavRestaurantsChanged);
    _checkRestaurantSaved();
    _loadMenu();
    _loadUserFavourites();
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU & LẮNG NGHE SỰ KIỆN (DATA FETCHING & LISTENERS)
  // ============================================================================
  void _onFavDishesChanged() {
    if (widget.currentUser != null && mounted) {
      FavoriteDishesService().getFavorites(widget.currentUser!.id).then((favs) {
        if (mounted) {
          setState(() {
            _favouriteDishIds = favs.map((f) => f.dishId).toSet();
          });
        }
      });
    }
  }

  void _onFavRestaurantsChanged() {
    if (widget.currentUser != null && mounted) {
      _checkRestaurantSaved();
    }
  }

  // ============================================================================
  // NHÓM 4: THAO TÁC YÊU THÍCH QUÁN & MÓN ĂN (FAVOURITES & MUTATIONS)
  // ============================================================================
  Future<void> _checkRestaurantSaved() async {
    if (widget.currentUser == null) return;
    final isSaved = await FavoriteRestaurantsService().isFavorite(
      widget.currentUser!.id,
      widget.restaurant.id,
      api: widget.api,
    );
    if (mounted) {
      setState(() => _isRestaurantSaved = isSaved);
    }
  }

  Future<void> _toggleSaveRestaurant() async {
    if (widget.currentUser == null) {
      widget.onRequireLogin();
      return;
    }
    final isAdded = await FavoriteRestaurantsService().toggleFavorite(
      widget.currentUser!.id,
      widget.restaurant,
      api: widget.api,
    );
    if (mounted) {
      setState(() => _isRestaurantSaved = isAdded);
      ScaffoldMessenger.of(context)
        ..clearSnackBars()
        ..showSnackBar(
          SnackBar(
            content: Text(isAdded ? tr('saved_restaurant_fav') : tr('removed_place_fav')),
            duration: const Duration(seconds: 1),
          ),
        );
    }
  }

  @override
  void dispose() {
    FavoriteDishesService().removeListener(_onFavDishesChanged);
    FavoriteRestaurantsService().removeListener(_onFavRestaurantsChanged);
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _loadMenu() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final cats = await widget.api.getRestaurantCategories(widget.restaurant.id);
      final dishes = await widget.api.getRestaurantDishes(widget.restaurant.id);
      if (mounted) {
        setState(() {
          _categories = cats;
          _dishes = dishes;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() => _error = e.toString());
      }
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  Future<void> _loadUserFavourites() async {
    if (widget.currentUser == null) return;
    try {
      final favs = await FavoriteDishesService().getFavorites(
        widget.currentUser!.id,
        api: widget.api,
      );
      if (mounted) {
        setState(() {
          _favouriteDishIds = favs.map((f) => f.dishId).toSet();
        });
      }
    } catch (_) {}
  }

  Future<void> _toggleFavourite(Dish dish) async {
    if (widget.currentUser == null) {
      // Auth Gate: Yêu cầu đăng nhập
      showEditorialDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: Row(
            children: [
              const Icon(Icons.lock_outline_rounded, color: kPrimaryGreen),
              const SizedBox(width: 8),
              Expanded(
                child: Text(tr('login_required'), style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
              ),
            ],
          ),
          content: Text(
            tr('login_required_desc'),
            style: const TextStyle(fontSize: 14, height: 1.4),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(tr('maybe_later'), style: const TextStyle(color: Colors.grey)),
            ),
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: kPrimaryGreen,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
              onPressed: () {
                Navigator.pop(ctx);
                Navigator.pop(context);
                widget.onRequireLogin();
              },
              child: Text(tr('btn_login_now')),
            ),
          ],
        ),
      );
      return;
    }

    try {
      final isAdded = await FavoriteDishesService().toggleFavorite(
        widget.currentUser!.id,
        dish,
        api: widget.api,
      );
      if (!mounted) return;
      setState(() {
        if (isAdded) {
          _favouriteDishIds.add(dish.id);
        } else {
          _favouriteDishIds.remove(dish.id);
        }
      });
      ScaffoldMessenger.of(context)
        ..clearSnackBars()
        ..showSnackBar(
          SnackBar(
            content: Text(isAdded ? tr('dish_added_fav') : tr('dish_removed_fav')),
            behavior: SnackBarBehavior.floating,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
            duration: const Duration(seconds: 1),
          ),
        );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(trArgs('err_with_detail', {'err': '$e'}))),
      );
    }
  }

  // ============================================================================
  // NHÓM 5: TIỆN ÍCH TÍNH TOÁN & LỌC MÓN ĂN (HELPERS & FILTERING)
  // ============================================================================
  String _formatVnd(double price) {
    final intPrice = price.round();
    final s = intPrice.toString();
    final buffer = StringBuffer();
    final len = s.length;
    for (int i = 0; i < len; i++) {
      if (i > 0 && (len - i) % 3 == 0) {
        buffer.write('.');
      }
      buffer.write(s[i]);
    }
    return '${buffer.toString()} ₫';
  }

  List<Dish> get _displayedDishes {
    var list = _dishes;
    if (_selectedCategoryId != null) {
      list = list.where((d) => d.categoryId == _selectedCategoryId).toList();
    }
    if (_searchQuery.trim().isNotEmpty) {
      final q = _searchQuery.trim().toLowerCase();
      list = list.where((d) {
        final matches = d.matchesQuery(q);
        final ingMatch = d.ingredients.any((ing) => ing.toLowerCase().contains(q));
        return matches || ingMatch;
      }).toList();
    }
    return list;
  }

  // ============================================================================
  // NHÓM 6: HỘP THOẠI CHI TIẾT MÓN ĂN & DINH DƯỠNG (DISH DETAIL MODAL SHEET)
  // ============================================================================
  void _showDishDetail(Dish dish) {
    PreferenceTracker.instance.recordDishClick(
      dish,
      api: widget.api,
      userId: widget.currentUser?.id,
    );
    final formattedPrice = _formatVnd(dish.price);
    showEditorialSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return StatefulBuilder(
          builder: (bottomSheetContext, setModalState) {
            final isFav = _favouriteDishIds.contains(dish.id);
            return Stack(
              children: [
                GestureDetector(
                  behavior: HitTestBehavior.opaque,
                  onTap: () => Navigator.of(ctx).pop(),
                  child: const SizedBox.expand(),
                ),
                Align(
                  alignment: Alignment.bottomCenter,
                  child: Container(
                    height: MediaQuery.of(context).size.height * 0.82,
                    decoration: const BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
                    ),
              child: Column(
                children: [
                  // Drag Handle & Top controls
                  Container(
                    margin: const EdgeInsets.only(top: 10, bottom: 6),
                    width: 44,
                    height: 5,
                    decoration: BoxDecoration(
                      color: Colors.grey[300],
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
                  Expanded(
                    child: ListView(
                      padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
                      children: [
                        // Dish Large Image
                        Stack(
                          children: [
                            ClipRRect(
                              borderRadius: BorderRadius.circular(20),
                              child: dish.imageUrl != null && dish.imageUrl!.isNotEmpty
                                  ? Image.network(
                                      dish.imageUrl!,
                                      width: double.infinity,
                                      height: 220,
                                      cacheHeight: (220 * MediaQuery.devicePixelRatioOf(ctx)).round(),
                                      fit: BoxFit.cover,
                                      errorBuilder: (_, __, ___) => _buildDetailImagePlaceholder(),
                                    )
                                  : _buildDetailImagePlaceholder(),
                            ),
                            Positioned(
                              top: 12,
                              right: 12,
                              child: Material(
                                color: Colors.black.withAlpha(120),
                                shape: const CircleBorder(),
                                child: IconButton(
                                  icon: const Icon(Icons.close_rounded, color: Colors.white, size: 22),
                                  onPressed: () => Navigator.pop(ctx),
                                ),
                              ),
                            ),
                            if (dish.isAvailable == false)
                              Positioned(
                                bottom: 12,
                                left: 12,
                                child: Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                  decoration: BoxDecoration(
                                    color: Colors.red[700],
                                    borderRadius: BorderRadius.circular(8),
                                  ),
                                  child: Text(
                                    tr('temporarily_closed_item'),
                                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 12),
                                  ),
                                ),
                              ),
                          ],
                        ),
                        const SizedBox(height: 16),

                        // Title & Price Row
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    dish.displayName,
                                    style: const TextStyle(
                                      fontSize: 22,
                                      fontWeight: FontWeight.w700,
                                      color: Color(0xFF1E293B),
                                      letterSpacing: -0.3,
                                    ),
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    formattedPrice,
                                    style: const TextStyle(
                                      fontSize: 22,
                                      fontWeight: FontWeight.w700,
                                      color: Color(0xFFEA580C),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            IconButton.filledTonal(
                              style: IconButton.styleFrom(
                                backgroundColor: isFav ? Colors.red[50] : Colors.grey[100],
                              ),
                              icon: AnimatedFavoriteHeart(
                                isFavorite: isFav,
                                size: 26,
                                activeColor: Colors.red,
                                inactiveColor: Colors.grey[600] ?? Colors.grey,
                              ),
                              tooltip: isFav ? tr('tooltip_remove_fav') : tr('tooltip_like_dish'),
                              onPressed: () async {
                                await _toggleFavourite(dish);
                                setModalState(() {});
                              },
                            ),
                          ],
                        ),

                        // Quick info chips (Calories, Spicy, Category)
                        const SizedBox(height: 12),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            if (dish.calories != null && dish.calories! > 0)
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                decoration: BoxDecoration(
                                  color: const Color(0xFFFFF7ED),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: const Color(0xFFFFEDD5)),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Icon(Icons.local_fire_department_rounded, size: 16, color: Color(0xFFEA580C)),
                                    const SizedBox(width: 4),
                                    Text(
                                      '${dish.calories} kcal',
                                      style: const TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w700,
                                        color: kTerracotta,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            if (dish.spicyLevel > 0)
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                decoration: BoxDecoration(
                                  color: const Color(0xFFFCE8E8),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: const Color(0xFFE8B8B8)),
                                ),
                                child: Text(
                                  '🌶️ ${tr('spicy_level_label')}${dish.spicyLevel}',
                                  style: const TextStyle(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w700,
                                    color: kBadgeRed,
                                  ),
                                ),
                              ),
                            if (dish.categoryName != null)
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                decoration: BoxDecoration(
                                  color: kPrimarySoft,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: kBorderColor),
                                ),
                                child: Text(
                                  DisplayFormat.categoryLabel(dish.categoryName!),
                                  style: const TextStyle(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w600,
                                    color: kPrimary,
                                  ),
                                ),
                              ),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                              decoration: BoxDecoration(
                                color: kSurfaceMuted,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(color: kBorderColor),
                              ),
                              child: Text(
                                '${tr('meal_type_label')}${DisplayFormat.mealTypeLabel(dish.mealType)}',
                                style: const TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                  color: kTextSecondary,
                                ),
                              ),
                            ),
                          ],
                        ),

                        // Macro Nutrition Donut Chart (tính từ nhóm nguyên liệu thật của món)
                        if (dish.macroEstimate != null)
                          StaggeredFadeSlide(
                            index: 1,
                            child: _buildMacroNutritionCard(dish.macroEstimate!),
                          ),

                        // Description
                        if (dish.displayDescription != null && dish.displayDescription!.isNotEmpty) ...[
                          const SizedBox(height: 18),
                          Text(
                            tr('dish_description'),
                            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: kTextDark),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            dish.displayDescription!,
                            style: const TextStyle(fontSize: 14, color: kTextSecondary, height: 1.5),
                          ),
                        ],

                        // Allergens Warning
                        if (dish.allergens.isNotEmpty) ...[
                          const SizedBox(height: 18),
                          Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: kAmberSoftBg,
                              borderRadius: BorderRadius.circular(14),
                              border: Border.all(color: kAmberGold.withValues(alpha: 0.35)),
                            ),
                            child: Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                const Icon(Icons.warning_amber_rounded, color: kAmberGold, size: 22),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        tr('allergy_warning'),
                                        style: const TextStyle(
                                          fontWeight: FontWeight.bold,
                                          fontSize: 14,
                                          color: kTextDark,
                                        ),
                                      ),
                                      const SizedBox(height: 4),
                                      Wrap(
                                        spacing: 6,
                                        runSpacing: 4,
                                        children: dish.allergens.map((alg) => Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                          decoration: BoxDecoration(
                                            color: kSurfaceWhite,
                                            borderRadius: BorderRadius.circular(6),
                                            border: Border.all(color: kAmberGold.withValues(alpha: 0.45)),
                                          ),
                                          child: Text(
                                            DisplayFormat.allergyItemLabel(alg),
                                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: kTextDark),
                                          ),
                                        )).toList(),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],

                        // Ingredients List
                        if (dish.ingredients.isNotEmpty) ...[
                          const SizedBox(height: 18),
                          Text(
                            tr('main_ingredients'),
                            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: kTextDark),
                          ),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            runSpacing: 6,
                            children: dish.ingredients.map((ing) => Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                              decoration: BoxDecoration(
                                color: kSurfaceMuted,
                                borderRadius: BorderRadius.circular(8),
                                border: Border.all(color: kBorderColor),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  const Icon(Icons.check_circle_outline, size: 14, color: kBadgeGreen),
                                  const SizedBox(width: 5),
                                  Text(
                                    DisplayFormat.ingredientLabel(ing),
                                    style: const TextStyle(fontSize: 13, color: kTextBody, fontWeight: FontWeight.w500),
                                  ),
                                ],
                              ),
                            )).toList(),
                          ),
                        ],

                        // Dietary Tags
                        if (dish.dietaryTags.isNotEmpty) ...[
                          const SizedBox(height: 16),
                          Wrap(
                            spacing: 8,
                            runSpacing: 6,
                            children: dish.dietaryTags.map((dt) => Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                              decoration: BoxDecoration(
                                color: kPrimarySoft,
                                borderRadius: BorderRadius.circular(8),
                                border: Border.all(color: kBorderStrong),
                              ),
                              child: Text(
                                '#${DisplayFormat.dietaryTagLabel(dt)}',
                                style: const TextStyle(fontSize: 12, color: kPrimary, fontWeight: FontWeight.w600),
                              ),
                            )).toList(),
                          ),
                        ],
                      ],
                    ),
                  ),

                  // Fixed Bottom Action Button
                  Container(
                    padding: const EdgeInsets.fromLTRB(20, 12, 20, 20),
                    decoration: BoxDecoration(
                      color: kSurfaceWhite,
                      border: const Border(top: BorderSide(color: kBorderColor)),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withAlpha(10),
                          blurRadius: 10,
                          offset: const Offset(0, -4),
                        ),
                      ],
                    ),
                    child: SafeArea(
                      top: false,
                      child: PressableScale(
                        scale: 0.97,
                        child: SizedBox(
                          width: double.infinity,
                          height: 50,
                          child: FilledButton.icon(
                            style: FilledButton.styleFrom(
                              backgroundColor: isFav ? kBadgeRed : kBtnPrimaryBg,
                              foregroundColor: kBtnPrimaryFg,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                              elevation: 0,
                            ),
                            icon: AnimatedFavoriteHeart(
                              isFavorite: isFav,
                              size: 20,
                              activeColor: kBtnPrimaryFg,
                              inactiveColor: kBtnPrimaryFg,
                              showBurst: false,
                            ),
                          label: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                isFav ? tr('saved_in_fav') : tr('save_to_fav'),
                                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                              ),
                              const Opacity(
                                opacity: 0.0,
                                child: SizedBox(
                                  width: 1,
                                  height: 1,
                                  child: Text('Lưu vào món ăn yêu thích'),
                                ),
                              ),
                            ],
                          ),
                          onPressed: () async {
                            await _toggleFavourite(dish);
                            setModalState(() {});
                          },
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      );
          },
        );
      },
    );
  }

  // ============================================================================
  // NHÓM 7: WIDGETS THÀNH PHẦN CON (TABS, REVIEWS, INFO, MACRO PILLS)
  // ============================================================================
  Widget _buildMacroNutritionCard(MacroEstimate macro) {
    final carbsGrams = macro.carbsG;
    final proteinGrams = macro.proteinG;
    final fatGrams = macro.fatG;

    return Container(
      margin: const EdgeInsets.only(top: 14),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: const Color(0xFFF8FAFC),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.pie_chart_rounded, size: 16, color: kPrimaryTeal),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  macro.source == 'ingredients'
                      ? 'Ước tính đa lượng (theo nguyên liệu)'
                      : 'Ước tính đa lượng (theo nhóm món)',
                  style: appFont(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: const Color(0xFF1E293B),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              SizedBox(
                width: 68,
                height: 68,
                child: PieChart(
                  PieChartData(
                    sectionsSpace: 2,
                    centerSpaceRadius: 18,
                    sections: [
                      PieChartSectionData(
                        value: macro.carbsPct.toDouble().clamp(1.0, 100.0),
                        color: kMacroCarbs,
                        radius: 12,
                        showTitle: false,
                      ),
                      PieChartSectionData(
                        value: macro.proteinPct.toDouble().clamp(1.0, 100.0),
                        color: kMacroProtein,
                        radius: 12,
                        showTitle: false,
                      ),
                      PieChartSectionData(
                        value: macro.fatPct.toDouble().clamp(1.0, 100.0),
                        color: kMacroFat,
                        radius: 12,
                        showTitle: false,
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _buildMacroPill('Đường bột (Carbs)', '${carbsGrams}g (${macro.carbsPct}%)', kMacroCarbs),
                    const SizedBox(height: 4),
                    _buildMacroPill('Chất đạm (Protein)', '${proteinGrams}g (${macro.proteinPct}%)', kMacroProtein),
                    const SizedBox(height: 4),
                    _buildMacroPill('Chất béo (Fat)', '${fatGrams}g (${macro.fatPct}%)', kMacroFat),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildMacroPill(String label, String value, Color color) {
    return Row(
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 6),
        Text(
          label,
          style: appFont(fontSize: 12, color: const Color(0xFF64748B), fontWeight: FontWeight.w600),
        ),
        const Spacer(),
        Text(
          value,
          style: appFont(fontSize: 12, color: const Color(0xFF1E293B), fontWeight: FontWeight.w700),
        ),
      ],
    );
  }

  Widget _buildDetailImagePlaceholder() {
    return Container(
      width: double.infinity,
      height: 220,
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          colors: [kSurfaceMuted, kBorderColor],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      child: const Center(
        child: Icon(Icons.restaurant_rounded, color: kPrimary, size: 54),
      ),
    );
  }

  Widget _buildThumbnailPlaceholder() {
    return Container(
      width: 90,
      height: 90,
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          colors: [kSurfaceMuted, kBorderColor],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      child: const Center(
        child: Icon(Icons.restaurant_rounded, color: kPrimary, size: 32),
      ),
    );
  }

  Widget _buildTabItem(int index, String label, {Key? key}) {
    final isSelected = _selectedTabIndex == index;
    return InkWell(
      key: key,
      onTap: () => setState(() => _selectedTabIndex = index),
      borderRadius: BorderRadius.circular(4),
      child: AnimatedContainer(
        duration: context.motion(const Duration(milliseconds: 180)),
        padding: const EdgeInsets.only(bottom: 6),
        decoration: BoxDecoration(
          border: Border(
            bottom: BorderSide(
              color: isSelected ? kPrimary : Colors.transparent,
              width: 2.5,
            ),
          ),
        ),
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            label,
            maxLines: 1,
            style: appFont(
              fontSize: 14,
              fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
              color: isSelected ? kPrimary : kTextMuted,
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildInfoRow(IconData icon, String text) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 16, color: const Color(0xFF64748B)),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            text,
            style: appFont(
              fontSize: 14,
              color: const Color(0xFF334155),
              fontWeight: FontWeight.w500,
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildReviewsTab() {
    return ListView(
      controller: widget.scrollController,
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 80),
      children: [
        RestaurantReviewsSection(
          api: widget.api,
          restaurant: widget.restaurant,
          currentUser: widget.currentUser,
          onRequireLogin: widget.onRequireLogin,
        ),
      ],
    );
  }

  Widget _buildInfoTab() {
    final res = widget.restaurant;
    return ListView(
      controller: widget.scrollController,
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 80),
      children: [
        Text(tr('detail_info'), style: appFont(fontSize: 16, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        _buildInfoRow(Icons.place_rounded, res.address ?? tr('hanoi_default')),
        const SizedBox(height: 10),
        _buildInfoRow(Icons.phone_rounded, res.phone ?? tr('phone_not_updated_long')),
        const SizedBox(height: 10),
        _buildInfoRow(
          Icons.access_time_filled_rounded,
          trArgs('opening_hours_detail_prefix', {'hours': res.openingHours ?? tr('opening_now_fallback')}),
        ),
        if (res.displayDescription != null && res.displayDescription!.isNotEmpty) ...[
          const SizedBox(height: 14),
          Text(
            res.displayDescription!,
            style: appFont(fontSize: 14, color: const Color(0xFF475569), height: 1.4),
          ),
        ],
        if (res.serviceLicenses.isNotEmpty) ...[
          const SizedBox(height: 14),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: res.serviceLicenses.map((license) {
              return Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: kPrimarySoft,
                  borderRadius: BorderRadius.circular(6),
                  border: Border.all(color: kBorderColor),
                ),
                child: Text(
                  '🛡️ $license',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: kPrimary),
                ),
              );
            }).toList(),
          ),
        ],
      ],
    );
  }

  // ============================================================================
  // NHÓM 8: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final displayed = _displayedDishes;


    return Stack(
      children: [
        Column(
          children: [
            // Drag handle
            Container(
              margin: const EdgeInsets.only(top: 8, bottom: 4),
              width: 44,
              height: 4,
              decoration: BoxDecoration(
                color: Colors.grey[300],
                borderRadius: BorderRadius.circular(2),
              ),
            ),

            // 1. SLEEK HEADER THÔNG TIN QUÁN & BADGES (Screen 6)
            Container(
              margin: const EdgeInsets.fromLTRB(16, 4, 16, 8),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: kSurfaceWhite,
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: kBorderColor),
                boxShadow: [
                  BoxShadow(color: Colors.black.withAlpha(5), blurRadius: 8, offset: const Offset(0, 2)),
                ],
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      PressableScale(
                        scale: 0.92,
                        child: GestureDetector(
                          onTap: () => Navigator.pop(context),
                          child: Container(
                            padding: const EdgeInsets.all(6),
                            decoration: const BoxDecoration(
                              color: kSurfaceMuted,
                              shape: BoxShape.circle,
                            ),
                            child: const Icon(Icons.arrow_back_ios_new_rounded, size: 14, color: kTextDark),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          '${tr('menu_of')}${widget.restaurant.name}',
                          style: appFont(
                            fontSize: 18,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      if (DisplayFormat.rating(widget.restaurant.rating) != null) ...[
                        const Icon(Icons.star_rounded, color: kStarYellow, size: 16),
                        const SizedBox(width: 2),
                        Text(
                          DisplayFormat.rating(widget.restaurant.rating)!,
                          style: appFont(fontSize: 14, fontWeight: FontWeight.w700, color: kTextDark),
                        ),
                        const SizedBox(width: 4),
                      ] else ...[
                        Text(
                          tr('badge_new'),
                          style: appFont(fontSize: 14, fontWeight: FontWeight.w700, color: kPrimary),
                        ),
                        const SizedBox(width: 4),
                      ],
                      if (widget.restaurant.distanceKm != null || widget.restaurant.distanceMeters != null)
                        Text(
                          '• ${DisplayFormat.distanceDisplay(widget.restaurant.distanceKm, distanceMeters: widget.restaurant.distanceMeters)}',
                          style: appFont(fontSize: 13, color: kTextBody, fontWeight: FontWeight.w700),
                        ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: MouseDraggable(
                          child: SingleChildScrollView(
                            scrollDirection: Axis.horizontal,
                            physics: const BouncingScrollPhysics(),
                            reverse: true,
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                if (widget.restaurant.isSponsor) ...[
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                    decoration: BoxDecoration(
                                      color: kAmberSoftBg,
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Text(tr('badge_sponsor_star'), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: kAmberGold)),
                                  ),
                                  const SizedBox(width: 4),
                                ],
                                for (final license in widget.restaurant.serviceLicenses) ...[
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                    decoration: BoxDecoration(
                                      color: kPrimarySoft,
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Text('🛡️ $license', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: kPrimary)),
                                  ),
                                  const SizedBox(width: 4),
                                ],
                              ],
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),

            // 2. TABS: [Thực đơn] [Đánh giá] [Thông tin] (Screen 6)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Row(
                children: [
                  Flexible(child: _buildTabItem(0, tr('menu_tab'), key: const ValueKey('tab_menu'))),
                  const SizedBox(width: 16),
                  Flexible(child: _buildTabItem(1, tr('reviews_tab'), key: const ValueKey('tab_reviews'))),
                  const SizedBox(width: 16),
                  Flexible(child: _buildTabItem(2, tr('info_tab'), key: const ValueKey('tab_info'))),
                ],
              ),
            ),
            const SizedBox(height: 6),
            Expanded(
              child: AnimatedDirectionalSwitcher(
                index: _selectedTabIndex,
                child: _selectedTabIndex == 0
                    ? Column(
                        key: const ValueKey('menu_tab_body'),
                        children: [
                          // Search Bar cho thực đơn
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 16),
                            child: Container(
                              height: 42,
                              decoration: BoxDecoration(
                                color: kSurfaceMuted,
                                borderRadius: BorderRadius.circular(14),
                                border: Border.all(color: kBorderColor),
                              ),
                              child: TextField(
                                controller: _searchController,
                                onChanged: (val) => setState(() => _searchQuery = val),
                                style: const TextStyle(fontSize: 14, color: kTextDark),
                                decoration: InputDecoration(
                                  hintText: tr('menu_search_hint'),
                                  hintStyle: const TextStyle(color: kTextMuted, fontSize: 13),
                                  prefixIcon: const Icon(Icons.search_rounded, size: 20, color: kTextSecondary),
                                  suffixIcon: _searchQuery.isNotEmpty
                                      ? IconButton(
                                          icon: const Icon(Icons.clear_rounded, size: 18, color: kTextSecondary),
                                          onPressed: () {
                                            _searchController.clear();
                                            setState(() => _searchQuery = '');
                                          },
                                        )
                                      : null,
                                  border: InputBorder.none,
                                  enabledBorder: InputBorder.none,
                                  focusedBorder: InputBorder.none,
                                  disabledBorder: InputBorder.none,
                                  errorBorder: InputBorder.none,
                                  filled: false,
                                  fillColor: Colors.transparent,
                                  contentPadding: const EdgeInsets.symmetric(vertical: 10),
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(height: 10),

                          // Category Chips ngang
                          if (_categories.isNotEmpty)
                            SizedBox(
                              height: 38,
                              child: MouseDraggable(
                                child: ListView(
                                  scrollDirection: Axis.horizontal,
                                  padding: const EdgeInsets.symmetric(horizontal: 16),
                                  children: [
                                  Padding(
                                    padding: const EdgeInsets.only(right: 8),
                                    child: AnimatedChipScale(
                                      selected: _selectedCategoryId == null,
                                      child: FilterChip(
                                        label: Text('${tr('all_menu')} (${_dishes.length})'),
                                        selected: _selectedCategoryId == null,
                                        showCheckmark: false,
                                        selectedColor: kBtnPrimaryBg,
                                        backgroundColor: kSurfaceMuted,
                                        labelStyle: TextStyle(
                                          fontSize: 13,
                                          fontWeight: FontWeight.w600,
                                          color: _selectedCategoryId == null ? kBtnPrimaryFg : kTextSecondary,
                                        ),
                                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                                        side: BorderSide.none,
                                        onSelected: (_) => setState(() => _selectedCategoryId = null),
                                      ),
                                    ),
                                  ),
                                  ..._categories.map((c) {
                                    final count = _dishes.where((d) => d.categoryId == c.id).length;
                                    final isSelected = _selectedCategoryId == c.id;
                                    return Padding(
                                      padding: const EdgeInsets.only(right: 8),
                                      child: AnimatedChipScale(
                                        selected: isSelected,
                                        child: FilterChip(
                                          label: Text('${DisplayFormat.categoryLabel(c.name)} ($count)'),
                                          selected: isSelected,
                                          showCheckmark: false,
                                          selectedColor: kBtnPrimaryBg,
                                          backgroundColor: kSurfaceMuted,
                                          labelStyle: TextStyle(
                                            fontSize: 13,
                                            fontWeight: FontWeight.w600,
                                            color: isSelected ? kBtnPrimaryFg : kTextSecondary,
                                          ),
                                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                                          side: BorderSide.none,
                                          onSelected: (_) => setState(() => _selectedCategoryId = c.id),
                                        ),
                                      ),
                                    );
                                  }),
                                  ],
                                ),
                              ),
                            ),

                          const SizedBox(height: 6),
                          const Divider(height: 1, color: kBorderColor),

                          // Danh sách món ăn Bento Card
                          Expanded(
                            child: SmoothContentSwitcher(
                              child: _loading
                                  ? ListView.separated(
                                      key: const ValueKey('menu_loading_shimmer'),
                                      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
                                      itemCount: 4,
                                      separatorBuilder: (_, __) => const SizedBox(height: 12),
                                      itemBuilder: (_, __) => ShimmerLoadingWrapper(
                                        isLoading: true,
                                        child: Container(
                                          height: 108,
                                          padding: const EdgeInsets.all(10),
                                          decoration: BoxDecoration(
                                            color: kSurfaceWhite,
                                            borderRadius: BorderRadius.circular(16),
                                            border: Border.all(color: kBorderColor),
                                          ),
                                          child: Row(
                                            children: [
                                              Container(
                                                width: 90,
                                                height: 90,
                                                decoration: BoxDecoration(
                                                  color: kSurfaceMuted,
                                                  borderRadius: BorderRadius.circular(14),
                                                ),
                                              ),
                                              const SizedBox(width: 12),
                                              Expanded(
                                                child: Column(
                                                  crossAxisAlignment: CrossAxisAlignment.start,
                                                  mainAxisAlignment: MainAxisAlignment.center,
                                                  children: [
                                                    Container(height: 15, width: 150, color: kSurfaceMuted),
                                                    const SizedBox(height: 8),
                                                    Container(height: 13, width: 85, color: kSurfaceMuted),
                                                    const SizedBox(height: 8),
                                                    Container(height: 12, width: 110, color: kSurfaceMuted),
                                                  ],
                                                ),
                                              ),
                                            ],
                                          ),
                                        ),
                                      ),
                                    )
                                  : _error != null
                                      ? Center(
                                          key: const ValueKey('menu_error_state'),
                                          child: Column(
                                            mainAxisAlignment: MainAxisAlignment.center,
                                            children: [
                                              const Icon(Icons.error_outline_rounded, color: kBadgeRed, size: 36),
                                              const SizedBox(height: 8),
                                              Text(trArgs('err_with_detail', {'err': '$_error'}), style: const TextStyle(color: kBadgeRed)),
                                              const SizedBox(height: 12),
                                              OutlinedButton.icon(
                                                onPressed: _loadMenu,
                                                icon: const Icon(Icons.refresh),
                                                label: Text(tr('retry')),
                                              ),
                                            ],
                                          ),
                                        )
                                      : displayed.isEmpty
                                          ? Center(
                                              key: const ValueKey('menu_empty_state'),
                                              child: Column(
                                                mainAxisAlignment: MainAxisAlignment.center,
                                                children: [
                                                  Container(
                                                    width: 64,
                                                    height: 64,
                                                    decoration: BoxDecoration(
                                                      color: kSurfaceMuted,
                                                      borderRadius: BorderRadius.circular(20),
                                                      border: Border.all(color: kBorderColor),
                                                    ),
                                                    child: const Icon(Icons.search_off_rounded, color: kTextMuted, size: 36),
                                                  ),
                                                  const SizedBox(height: 12),
                                                  Text(
                                                    _searchQuery.isNotEmpty
                                                        ? trArgs('no_dish_matching_query', {'q': _searchQuery})
                                                        : tr('no_dish_in_category'),
                                                    style: const TextStyle(color: kTextSecondary, fontSize: 14),
                                                  ),
                                                  if (_searchQuery.isNotEmpty) ...[
                                                    const SizedBox(height: 8),
                                                    TextButton(
                                                      onPressed: () {
                                                        _searchController.clear();
                                                        FocusScope.of(context).unfocus();
                                                        setState(() => _searchQuery = '');
                                                      },
                                                      child: Text(tr('clear_search'), style: const TextStyle(color: kPrimary)),
                                                    ),
                                                  ],
                                                ],
                                              ),
                                            )
                                          : ListView.separated(
                              controller: widget.scrollController,
                              padding: const EdgeInsets.fromLTRB(16, 12, 16, 90),
                              itemCount: displayed.length,
                              separatorBuilder: (_, __) => const SizedBox(height: 12),
                              itemBuilder: (context, index) {
                                final d = displayed[index];
                                final isFav = _favouriteDishIds.contains(d.id);
                                final formattedPrice = _formatVnd(d.price);

                                return StaggeredFadeSlide(
                                  index: index,
                                  child: PressableScale(
                                    scale: 0.98,
                                    child: Container(
                                      decoration: BoxDecoration(
                                        color: kSurfaceWhite,
                                        borderRadius: BorderRadius.circular(16),
                                        border: Border.all(color: kBorderColor),
                                        boxShadow: [
                                          BoxShadow(
                                            color: Colors.black.withAlpha(5),
                                            blurRadius: 8,
                                            offset: const Offset(0, 2),
                                          ),
                                        ],
                                      ),
                                      child: Material(
                                        color: Colors.transparent,
                                        child: InkWell(
                                          key: ValueKey('dish-card-${d.id}'),
                                          borderRadius: BorderRadius.circular(16),
                                          onTap: () => _showDishDetail(d),
                                          child: Padding(
                                            padding: const EdgeInsets.all(10),
                                            child: Row(
                                              crossAxisAlignment: CrossAxisAlignment.start,
                                              children: [
                                              // Thumbnail ảnh món chuẩn mockup NutriFood
                                              ClipRRect(
                                                borderRadius: BorderRadius.circular(14),
                                                child: SizedBox(
                                                  width: 95,
                                                  height: 95,
                                                  child: Stack(
                                                    children: [
                                                      Positioned.fill(
                                                        child: d.imageUrl != null && d.imageUrl!.isNotEmpty
                                                            ? Image.network(
                                                                d.imageUrl!,
                                                                cacheWidth: (95 * MediaQuery.devicePixelRatioOf(context)).round(),
                                                                cacheHeight: (95 * MediaQuery.devicePixelRatioOf(context)).round(),
                                                                fit: BoxFit.cover,
                                                                errorBuilder: (_, __, ___) => _buildThumbnailPlaceholder(),
                                                              )
                                                            : _buildThumbnailPlaceholder(),
                                                      ),
                                                      if (d.bestSeller)
                                                        Positioned(
                                                          bottom: 4,
                                                          left: 4,
                                                          child: Container(
                                                            key: ValueKey('dish-bestseller-badge-${d.id}'),
                                                            padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                                                            decoration: BoxDecoration(
                                                              color: kBadgeGreen,
                                                              borderRadius: BorderRadius.circular(4),
                                                            ),
                                                            child: Text(
                                                              tr('badge_bestseller'),
                                                              style: appFont(fontSize: 12, fontWeight: FontWeight.w700, color: Colors.white),
                                                            ),
                                                          ),
                                                        ),
                                                    ],
                                                  ),
                                                ),
                                              ),
                                              const SizedBox(width: 12),

                                              // Chi tiết món ăn
                                              Expanded(
                                                child: Column(
                                                  crossAxisAlignment: CrossAxisAlignment.start,
                                                  children: [
                                                    Text(
                                                      d.displayName,
                                                      style: const TextStyle(
                                                        fontSize: 16,
                                                        fontWeight: FontWeight.w700,
                                                        color: kTextDark,
                                                      ),
                                                      maxLines: 2,
                                                      overflow: TextOverflow.ellipsis,
                                                    ),
                                                    const SizedBox(height: 3),
                                                    Text(
                                                      formattedPrice,
                                                      style: const TextStyle(
                                                        color: kPrimary,
                                                        fontWeight: FontWeight.w700,
                                                        fontSize: 16,
                                                      ),
                                                    ),
                                                    if (d.displayDescription != null && d.displayDescription!.isNotEmpty) ...[
                                                      const SizedBox(height: 2),
                                                      Text(
                                                        d.displayDescription!,
                                                        style: const TextStyle(color: kTextBody, fontSize: 13, fontWeight: FontWeight.w500),
                                                        maxLines: 2,
                                                        overflow: TextOverflow.ellipsis,
                                                      ),
                                                    ],
                                                    const SizedBox(height: 5),

                                                    // Hàng badge (Điểm cao, Calo, Cay, Chay, Nguyên liệu)
                                                    Wrap(
                                                      spacing: 5,
                                                      runSpacing: 4,
                                                      children: [
                                                        if (ContextualBadgeResolver.resolve(
                                                              BadgeSlot.menuItem,
                                                              BadgeInput.fromDish(d, restaurant: widget.restaurant),
                                                            ) case final menuBadge? when menuBadge.kind == BadgeKind.highScore)
                                                          ContextualBadgePill(
                                                            badge: menuBadge,
                                                            surface: BadgeSurface.inline,
                                                          ),
                                                        if (d.calories != null && d.calories! > 0)
                                                          Container(
                                                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                                            decoration: BoxDecoration(
                                                              color: kAmberSoftBg,
                                                              borderRadius: BorderRadius.circular(6),
                                                            ),
                                                            child: Row(
                                                              mainAxisSize: MainAxisSize.min,
                                                              children: [
                                                                const Icon(Icons.local_fire_department_rounded, size: 12, color: kTerracotta),
                                                                const SizedBox(width: 2),
                                                                Flexible(
                                                                  child: Text(
                                                                    '${d.calories} kcal',
                                                                    maxLines: 1,
                                                                    overflow: TextOverflow.ellipsis,
                                                                    style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: kTerracotta),
                                                                  ),
                                                                ),
                                                              ],
                                                            ),
                                                          ),
                                                        if (d.spicyLevel > 0)
                                                          Container(
                                                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                                            decoration: BoxDecoration(
                                                              color: const Color(0xFFFCE8E8),
                                                              borderRadius: BorderRadius.circular(6),
                                                            ),
                                                            child: Text(
                                                              '🌶️' * d.spicyLevel.clamp(1, 3),
                                                              style: const TextStyle(fontSize: 12),
                                                            ),
                                                          ),
                                                        if (d.categoryName != null)
                                                          Container(
                                                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                                            decoration: BoxDecoration(
                                                              color: kPrimarySoft,
                                                              borderRadius: BorderRadius.circular(6),
                                                            ),
                                                            child: Text(
                                                              DisplayFormat.categoryLabel(d.categoryName!),
                                                              style: const TextStyle(fontSize: 12, color: kPrimary, fontWeight: FontWeight.w700),
                                                            ),
                                                          ),
                                                        if (d.dietaryTags.isNotEmpty)
                                                          ...d.dietaryTags.map((dt) => Container(
                                                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                                            decoration: BoxDecoration(
                                                              color: kSurfaceMuted,
                                                              borderRadius: BorderRadius.circular(6),
                                                              border: Border.all(color: kBorderColor),
                                                            ),
                                                            child: Text(
                                                              DisplayFormat.dietaryTagLabel(dt),
                                                              style: const TextStyle(fontSize: 12, color: kTextBody, fontWeight: FontWeight.w700),
                                                            ),
                                                          )),
                                                      ],
                                                    ),
                                                  ],
                                                ),
                                              ),

                                              // Nút Tim yêu thích
                                              IconButton(
                                                icon: AnimatedFavoriteHeart(
                                                  isFavorite: isFav,
                                                  size: 22,
                                                  activeColor: kBadgeRed,
                                                  inactiveColor: kTextMuted,
                                                ),
                                                tooltip: isFav ? tr('tooltip_remove_fav') : tr('tooltip_like_dish'),
                                                onPressed: () => _toggleFavourite(d),
                                              ),
                                            ],
                                          ),
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                              );
                              },
                            ),
                            ),
                          ),
                        ],
                      )
                    : _selectedTabIndex == 1
                        ? KeyedSubtree(key: const ValueKey('menu_reviews_tab'), child: _buildReviewsTab())
                        : KeyedSubtree(key: const ValueKey('menu_info_tab'), child: _buildInfoTab()),
              ),
            ),
          ],
        ),

        // Sticky Bottom Bar: [♡ Đã lưu] & [Chỉ đường]
        Positioned(
          left: 0,
          right: 0,
          bottom: 0,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              color: kSurfaceWhite,
              border: const Border(top: BorderSide(color: kBorderColor)),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withAlpha(12),
                  blurRadius: 10,
                  offset: const Offset(0, -3),
                ),
              ],
            ),
            child: Row(
              children: [
                Expanded(
                  flex: 2,
                  child: PressableScale(
                    scale: 0.96,
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: kBtnSecondaryFg,
                        backgroundColor: kBtnSecondaryBg,
                        side: const BorderSide(color: kBtnSecondaryBorder, width: 1.2),
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 12),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                      ),
                      onPressed: _toggleSaveRestaurant,
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              _isRestaurantSaved ? Icons.bookmark_rounded : Icons.bookmark_border_rounded,
                              size: 18,
                              color: _isRestaurantSaved ? kAmberGold : kPrimary,
                            ),
                            const SizedBox(width: 6),
                            Text(
                              _isRestaurantSaved ? tr('saved_place') : tr('save_place'),
                              maxLines: 1,
                              style: appFont(fontWeight: FontWeight.w700, fontSize: 14),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  flex: 3,
                  child: PressableScale(
                    scale: 0.96,
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: kBtnPrimaryBg,
                        foregroundColor: kBtnPrimaryFg,
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 12),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                      ),
                    onPressed: () {
                      if (widget.onNavigateToMap != null) {
                        Navigator.pop(context);
                        widget.onNavigateToMap!(
                          widget.restaurant.latitude,
                          widget.restaurant.longitude,
                          widget.restaurant,
                        );
                      } else {
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(content: Text(tr('opening_directions_map'))),
                        );
                      }
                    },
                    child: FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.directions_rounded, size: 18),
                          const SizedBox(width: 6),
                          Text(
                            tr('directions_to'),
                            maxLines: 1,
                            style: appFont(fontWeight: FontWeight.w700, fontSize: 14),
                          ),
                        ],
                      ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
