import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import 'app_animations.dart';

/// Modal bottom sheet cho phép sinh viên cài đặt sở thích:
/// 1. Ngân sách mỗi bữa (50.000đ / 100.000đ / Không giới hạn)
/// 2. Trần giá Bữa ăn tiết kiệm (20.000đ / 25.000đ / 30.000đ)
/// 3. Bán kính tìm kiếm
/// 4. Các tag món ăn yêu thích
class StudentPreferencesSheet extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final UserProfile? initialProfile;
  final VoidCallback? onSaved;

  const StudentPreferencesSheet({
    super.key,
    required this.api,
    this.currentUser,
    this.initialProfile,
    this.onSaved,
  });

  static const String keyMaxBudget = 'student_max_budget';
  static const String keyBudgetMealMax = 'student_budget_meal_max';
  static const String keySearchRadius = 'student_search_radius_km';
  static const String keyFavoriteTags = 'student_favorite_tags';

  static const List<String> availableTags = [
    'cơm bình dân',
    'phở bún',
    'bánh mì',
    'đồ ăn vặt',
    'trà sữa',
    'lẩu nướng',
    'thanh đạm',
    'cay nồng',
    'ít calo',
    'đồ uống',
    'sinh viên tiết kiệm',
    'món cuốn',
  ];

  static Future<double> getSavedRadius() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getDouble(keySearchRadius) ?? 5.0;
    } catch (_) {
      return 5.0;
    }
  }

  static Future<void> saveRadius(double radiusKm) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setDouble(keySearchRadius, radiusKm);
    } catch (_) {}
  }

  static Future<double?> getSavedMaxBudget() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getDouble(keyMaxBudget);
    } catch (_) {
      return null;
    }
  }

  /// Đọc trần giá Bữa ăn tiết kiệm đã lưu (VNĐ), trả `null` nếu người dùng chưa thiết lập.
  static Future<double?> getSavedBudgetMealMax() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getDouble(keyBudgetMealMax);
    } catch (_) {
      return null;
    }
  }

  /// Chuẩn hóa giá trị ngân sách chung cũ (vd 30k, 70k) về đúng 1 trong 3 chip:
  /// `50000`, `100000`, hoặc `null` (Không giới hạn) để tránh đánh dấu dirty giả khi mở sheet.
  static double? normalizeMaxBudgetChip(double? raw) {
    if (raw == null || !raw.isFinite || raw <= 0) return null;
    if (raw <= 50000) return 50000;
    if (raw <= 100000) return 100000;
    return null;
  }

  /// Chuẩn hóa trần giá Bữa ăn tiết kiệm về 1 trong 3 chip (`20000`, `25000`, `30000`).
  static double normalizeBudgetMealChip(double? raw) {
    if (raw == null || !raw.isFinite || raw <= 0) return 30000;
    if (raw <= 20000) return 20000;
    if (raw <= 25000) return 25000;
    return 30000;
  }

  /// Ánh xạ ngân sách mỗi bữa sang mã `budget_range` backend (`LOW`/`MEDIUM`/`UNLIMITED`).
  /// Giá trị `null` (Không giới hạn) ánh xạ sang `'UNLIMITED'` để không phạt món giá cao.
  static String mapMaxBudgetToRange(double? maxBudget) {
    if (maxBudget == null) return 'UNLIMITED';
    if (maxBudget <= 40000) return 'LOW';
    if (maxBudget <= 80000) return 'MEDIUM';
    return 'UNLIMITED';
  }

  static Future<List<String>> getSavedFavoriteTags() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getStringList(keyFavoriteTags) ?? [];
    } catch (_) {
      return [];
    }
  }

  static Future<void> show(
    BuildContext context, {
    required ApiService api,
    RoleLoginResponse? currentUser,
    UserProfile? initialProfile,
    VoidCallback? onSaved,
  }) {
    return showEditorialSheet(
      context: context,
      isScrollControlled: true,
      constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 2 / 3),
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (_) => StudentPreferencesSheet(
        api: api,
        currentUser: currentUser,
        initialProfile: initialProfile,
        onSaved: onSaved,
      ),
    );
  }

  @override
  State<StudentPreferencesSheet> createState() => _StudentPreferencesSheetState();
}

class _StudentPreferencesSheetState extends State<StudentPreferencesSheet> {
  double? _maxBudget = 50000;
  double _budgetMealMax = 30000;
  double _searchRadiusKm = 2.0;
  List<String> _availableTags = List.from(StudentPreferencesSheet.availableTags);
  final Set<String> _selectedTags = {};
  bool _saving = false;
  bool _promptingDiscard = false;
  late String _initialSnapshot;

  String _currentSnapshot() {
    final tags = _selectedTags.toList()..sort();
    return '${_maxBudget?.toStringAsFixed(0) ?? ''}|${_budgetMealMax.toStringAsFixed(0)}|${_searchRadiusKm.toStringAsFixed(1)}|$tags';
  }

  bool get _isDirty => _currentSnapshot() != _initialSnapshot;

  Future<void> _attemptClose() async {
    if (_saving || _promptingDiscard) return;
    if (!_isDirty) {
      if (mounted) Navigator.pop(context);
      return;
    }
    _promptingDiscard = true;
    final discard = await confirmDiscardChanges(context, dirty: true);
    _promptingDiscard = false;
    if (discard && mounted) Navigator.pop(context);
  }

  @override
  void initState() {
    super.initState();
    _initialSnapshot = _currentSnapshot();
    _loadPreferences();
    _loadDynamicTags();
  }

  Future<void> _loadDynamicTags() async {
    try {
      final tags = await widget.api.getDishTags();
      if (mounted && tags.isNotEmpty) {
        setState(() {
          final seen = <String>{};
          final merged = <String>[];
          for (final item in [...tags, ..._selectedTags]) {
            final clean = item.trim();
            if (clean.isEmpty || clean.startsWith('#')) continue;
            if (seen.add(clean.toLowerCase())) {
              merged.add(clean);
            }
          }
          _availableTags = merged;
        });
      }
    } catch (_) {}
  }

  Future<void> _loadPreferences() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedRadius = prefs.getDouble(StudentPreferencesSheet.keySearchRadius);
      final hasSavedBudget = prefs.containsKey(StudentPreferencesSheet.keyMaxBudget);
      final savedBudget = prefs.getDouble(StudentPreferencesSheet.keyMaxBudget);
      final savedBudgetMealMax = prefs.getDouble(StudentPreferencesSheet.keyBudgetMealMax);
      final savedTags = prefs.getStringList(StudentPreferencesSheet.keyFavoriteTags);

      if (mounted) {
        setState(() {
          if (savedRadius != null) _searchRadiusKm = savedRadius;
          if (hasSavedBudget) {
            _maxBudget = StudentPreferencesSheet.normalizeMaxBudgetChip(savedBudget);
          } else if (widget.initialProfile?.budgetRange == 'UNLIMITED') {
            _maxBudget = null;
          }
          if (savedBudgetMealMax != null) {
            _budgetMealMax = StudentPreferencesSheet.normalizeBudgetMealChip(savedBudgetMealMax);
          }
          if (savedTags != null && savedTags.isNotEmpty) {
            _selectedTags.clear();
            _selectedTags.addAll(
              savedTags.map((t) => t.trim()).where((t) => t.isNotEmpty && !t.startsWith('#')),
            );
          } else if (widget.initialProfile != null) {
            final diets = widget.initialProfile!.dietaryPreferences;
            for (final d in diets) {
              final tag = d.trim();
              if (tag.isNotEmpty && !tag.startsWith('#') && _availableTags.contains(tag)) {
                _selectedTags.add(tag);
              }
            }
          }
          _initialSnapshot = _currentSnapshot();
        });
      }
    } catch (_) {}
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      final prefs = await SharedPreferences.getInstance();
      if (_maxBudget != null) {
        await prefs.setDouble(StudentPreferencesSheet.keyMaxBudget, _maxBudget!);
      } else {
        await prefs.remove(StudentPreferencesSheet.keyMaxBudget);
      }
      await prefs.setDouble(StudentPreferencesSheet.keyBudgetMealMax, _budgetMealMax);
      await prefs.setDouble(StudentPreferencesSheet.keySearchRadius, _searchRadiusKm);
      await prefs.setStringList(
        StudentPreferencesSheet.keyFavoriteTags,
        _selectedTags.toList(),
      );

      // Đồng bộ profile nếu đã đăng nhập (chỉ gọi onSaved sau khi API thành công)
      if (widget.currentUser != null) {
        final budgetRange = StudentPreferencesSheet.mapMaxBudgetToRange(_maxBudget);
        final existingDiets = widget.initialProfile?.dietaryPreferences ?? [];
        final updatedDiets = Set<String>.from(existingDiets)..addAll(_selectedTags);

        await widget.api.updateUserProfile(widget.currentUser!.id, {
          'budget_range': budgetRange,
          'dietary_preferences': updatedDiets.toList(),
        });
      }

      widget.onSaved?.call();
      if (mounted) {
        Navigator.pop(context);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              AppLanguage.instance.isVietnamese
                  ? 'Đã cập nhật cài đặt sở thích thành công!'
                  : 'Preferences updated successfully!',
            ),
            backgroundColor: kPrimary,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Lỗi: $e'),
            backgroundColor: kBadgeRed,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;

    return PopScope(
      canPop: !_saving && !_isDirty,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _attemptClose();
      },
      child: SafeArea(
        child: EditorialSheetEntrance(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 12, 20, 0),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // Handle bar
                    Center(
                      child: Container(
                        width: 40,
                        height: 4.5,
                        margin: const EdgeInsets.only(bottom: 14),
                        decoration: BoxDecoration(
                          color: kBorderStrong,
                          borderRadius: BorderRadius.circular(2.5),
                        ),
                      ),
                    ),

                    // Header
                    Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                            color: kPrimarySoft,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: kBorderColor),
                          ),
                          child: const Icon(
                            Icons.tune_rounded,
                            color: kPrimary,
                            size: 22,
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                isVi ? 'Cài đặt sở thích' : 'Preferences Settings',
                                style: appFont(
                                  fontSize: 18,
                                  fontWeight: FontWeight.w700,
                                  color: kTextDark,
                                ),
                              ),
                              Text(
                                isVi
                                    ? 'Ngân sách, bán kính & món yêu thích'
                                    : 'Budget, radius & favorite tags',
                                style: appFont(
                                  fontSize: 14,
                                  fontWeight: FontWeight.w600,
                                  color: kTextSecondary,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const Divider(height: 24, color: kBorderColor),
                  ],
                ),
              ),

              Flexible(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [

            // 1. MỨC NGÂN SÁCH MỖI BỮA
            Text(
              isVi ? '1. Ngân sách mỗi bữa' : '1. Budget per Meal',
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildBudgetChip(50000, '50.000đ'),
                _buildBudgetChip(100000, '100.000đ'),
                _buildBudgetChip(null, isVi ? 'Không giới hạn' : 'Unlimited'),
              ],
            ),
            const SizedBox(height: 20),

            // 2. BỮA ĂN TIẾT KIỆM (TRẦN GIÁ RIÊNG CHO CỤM TIẾT KIỆM)
            Text(
              isVi ? '2. Bữa ăn tiết kiệm' : '2. Budget Meal',
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildBudgetMealChip(20000, '20.000đ'),
                _buildBudgetMealChip(25000, '25.000đ'),
                _buildBudgetMealChip(30000, '30.000đ'),
              ],
            ),
            const SizedBox(height: 20),

            // 3. BÁN KÍNH TÌM KIẾM
            Text(
              isVi ? '3. Bán kính tìm kiếm' : '3. Search Radius',
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildRadiusChip(1.0, '1.0 km'),
                _buildRadiusChip(2.0, '2.0 km'),
                _buildRadiusChip(3.0, '3.0 km'),
                _buildRadiusChip(5.0, '5.0 km'),
              ],
            ),
            const SizedBox(height: 20),

            // 4. CÁC TAG MÓN ĂN YÊU THÍCH
            Text(
              isVi ? '4. Món ăn yêu thích' : '4. Favorite Food Tags',
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              isVi
                  ? 'Chọn tag để gợi ý món chuẩn xác hơn'
                  : 'Select tags to personalize recommendations',
              style: appFont(
                fontSize: 14,
                fontWeight: FontWeight.w600,
                color: kTextSecondary,
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: _availableTags.map((tag) {
                final isSelected = _selectedTags.contains(tag);
                return AnimatedChipScale(
                  selected: isSelected,
                  child: FilterChip(
                    label: Text(tag),
                    selected: isSelected,
                    onSelected: (selected) {
                      setState(() {
                        if (selected) {
                          _selectedTags.add(tag);
                        } else {
                          _selectedTags.remove(tag);
                        }
                      });
                    },
                    selectedColor: kBtnPrimaryBg,
                    labelStyle: appFont(
                      fontSize: 14,
                      fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
                      color: isSelected ? kBtnPrimaryFg : kTextDark,
                    ),
                    backgroundColor: kSurfaceMuted,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(20),
                      side: BorderSide(
                        color: isSelected ? kBtnPrimaryBg : kBorderStrong,
                      ),
                    ),
                    showCheckmark: isSelected,
                    checkmarkColor: kBtnPrimaryFg,
                  ),
                );
                  }).toList(),
                ),
              ],
            ),
          ),
        ),

        // Sticky footer: Nút Lưu
        Container(
          padding: EdgeInsets.fromLTRB(
            20,
            12,
            20,
            MediaQuery.of(context).viewInsets.bottom + 16,
          ),
          decoration: const BoxDecoration(
            border: Border(top: BorderSide(color: kBorderColor)),
          ),
          child: PressableScale(
            enabled: !_saving,
            child: SizedBox(
              width: double.infinity,
              height: 48,
              child: FilledButton.icon(
                key: const ValueKey('btn_save_preferences'),
                onPressed: _saving ? null : _save,
                style: FilledButton.styleFrom(
                  backgroundColor: kBtnPrimaryBg,
                  foregroundColor: kBtnPrimaryFg,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(16),
                  ),
                ),
                icon: _saving
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                      )
                    : const Icon(Icons.check_rounded, size: 20),
                label: Text(
                  _saving
                      ? (isVi ? 'Đang lưu...' : 'Saving...')
                      : (isVi ? 'Lưu sở thích' : 'Save Preferences'),
                  style: appFont(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ),
          ),
        ),
      ],
    ),
    ),
    ),
    );
  }

  Widget _buildBudgetChip(double? value, String label) {
    final isSelected = _maxBudget == value;
    return AnimatedChipScale(
      selected: isSelected,
      child: ChoiceChip(
        label: Text(label),
        selected: isSelected,
        onSelected: (_) => setState(() => _maxBudget = value),
        selectedColor: kBtnPrimaryBg,
        labelStyle: appFont(
          fontSize: 14,
          fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
          color: isSelected ? kBtnPrimaryFg : kTextDark,
        ),
        backgroundColor: kSurfaceWhite,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(
            color: isSelected ? kBtnPrimaryBg : kBorderStrong,
          ),
        ),
      ),
    );
  }

  Widget _buildBudgetMealChip(double value, String label) {
    final isSelected = (_budgetMealMax - value).abs() < 1.0;
    return AnimatedChipScale(
      selected: isSelected,
      child: ChoiceChip(
        label: Text(label),
        selected: isSelected,
        onSelected: (_) => setState(() => _budgetMealMax = value),
        selectedColor: kBtnPrimaryBg,
        labelStyle: appFont(
          fontSize: 14,
          fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
          color: isSelected ? kBtnPrimaryFg : kTextDark,
        ),
        backgroundColor: kSurfaceWhite,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(
            color: isSelected ? kBtnPrimaryBg : kBorderStrong,
          ),
        ),
      ),
    );
  }

  Widget _buildRadiusChip(double value, String label) {
    final isSelected = (_searchRadiusKm - value).abs() < 0.1;
    return AnimatedChipScale(
      selected: isSelected,
      child: ChoiceChip(
        label: Text(label),
        selected: isSelected,
        onSelected: (_) => setState(() => _searchRadiusKm = value),
        selectedColor: kBtnPrimaryBg,
        labelStyle: appFont(
          fontSize: 14,
          fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
          color: isSelected ? kBtnPrimaryFg : kTextDark,
        ),
        backgroundColor: kSurfaceWhite,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(
            color: isSelected ? kBtnPrimaryBg : kBorderStrong,
          ),
        ),
      ),
    );
  }
}
