import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import 'app_animations.dart';

/// Modal bottom sheet cho phép sinh viên cài đặt sở thích:
/// 1. Mức ngân sách tối đa
/// 2. Bán kính tìm kiếm
/// 3. Các tag món ăn yêu thích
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
  static const String keySearchRadius = 'student_search_radius_km';
  static const String keyFavoriteTags = 'student_favorite_tags';

  static const List<String> availableTags = [
    '#cơm_bình_dân',
    '#phở_bún',
    '#bánh_mì',
    '#đồ_ăn_vặt',
    '#trà_sữa',
    '#lẩu_nướng',
    '#thanh_đạm',
    '#cay_nồng',
    '#ít_calo',
    '#đồ_uống',
    '#sinh_viên_tiết_kiệm',
    '#món_cuốn',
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
    return showModalBottomSheet(
      context: context,
      isScrollControlled: true,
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
  double _searchRadiusKm = 2.0;
  List<String> _availableTags = List.from(StudentPreferencesSheet.availableTags);
  final Set<String> _selectedTags = {'#cơm_bình_dân', '#bún_phở'};
  bool _saving = false;
  bool _promptingDiscard = false;
  late String _initialSnapshot;

  String _currentSnapshot() {
    final tags = _selectedTags.toList()..sort();
    return '${_maxBudget?.toStringAsFixed(0) ?? ''}|${_searchRadiusKm.toStringAsFixed(1)}|$tags';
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
            if (clean.isEmpty) continue;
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
      final savedBudget = prefs.getDouble(StudentPreferencesSheet.keyMaxBudget);
      final savedTags = prefs.getStringList(StudentPreferencesSheet.keyFavoriteTags);

      if (mounted) {
        setState(() {
          if (savedRadius != null) _searchRadiusKm = savedRadius;
          if (savedBudget != null) _maxBudget = savedBudget;
          if (savedTags != null && savedTags.isNotEmpty) {
            _selectedTags.clear();
            _selectedTags.addAll(savedTags);
          } else if (widget.initialProfile != null) {
            final diets = widget.initialProfile!.dietaryPreferences;
            for (final d in diets) {
              final tag = d.startsWith('#') ? d : '#$d';
              if (StudentPreferencesSheet.availableTags.contains(tag)) {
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
      await prefs.setDouble(StudentPreferencesSheet.keySearchRadius, _searchRadiusKm);
      await prefs.setStringList(
        StudentPreferencesSheet.keyFavoriteTags,
        _selectedTags.toList(),
      );

      // Đồng bộ profile nếu đã đăng nhập
      if (widget.currentUser != null) {
        String budgetRange = 'moderate';
        if (_maxBudget != null) {
          if (_maxBudget! <= 40000) {
            budgetRange = 'budget';
          } else if (_maxBudget! <= 80000) {
            budgetRange = 'moderate';
          } else {
            budgetRange = 'premium';
          }
        }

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
            backgroundColor: const Color(0xFF0D7A65),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Lỗi: $e'),
            backgroundColor: Colors.red,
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
        child: SingleChildScrollView(
          padding: EdgeInsets.fromLTRB(
            20,
            12,
            20,
            MediaQuery.of(context).viewInsets.bottom + 24,
          ),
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
                  color: const Color(0xFFCBD5E1),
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
                    color: const Color(0xFFEBF6F3),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Icon(
                    Icons.tune_rounded,
                    color: Color(0xFF0D7A65),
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
                        style: GoogleFonts.nunito(
                          fontSize: 19.5,
                          fontWeight: FontWeight.w900,
                          color: const Color(0xFF1E293B),
                        ),
                      ),
                      Text(
                        isVi
                            ? 'Tùy chỉnh ngân sách, bán kính & món yêu thích'
                            : 'Customize budget, radius & favorite tags',
                        style: GoogleFonts.nunito(
                          fontSize: 13.5,
                          fontWeight: FontWeight.w600,
                          color: const Color(0xFF334155),
                        ),
                      ),
                    ],
                  ),
                ),
                IconButton(
                  onPressed: _saving ? null : _attemptClose,
                  icon: const Icon(Icons.close_rounded, color: Color(0xFF64748B)),
                ),
              ],
            ),
            const Divider(height: 24, color: Color(0xFFF1F5F9)),

            // 1. MỨC NGÂN SÁCH TỐI ĐA
            Text(
              isVi ? '1. Mức ngân sách tối đa mỗi bữa' : '1. Maximum Budget per Meal',
              style: GoogleFonts.nunito(
                fontSize: 16.5,
                fontWeight: FontWeight.w800,
                color: const Color(0xFF1E293B),
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildBudgetChip(30000, '30.000đ (Tiết kiệm)'),
                _buildBudgetChip(50000, '50.000đ (Tiêu chuẩn)'),
                _buildBudgetChip(70000, '70.000đ (Thoải mái)'),
                _buildBudgetChip(100000, '100.000đ (Liên hoan)'),
                _buildBudgetChip(null, isVi ? 'Không giới hạn' : 'Unlimited'),
              ],
            ),
            const SizedBox(height: 20),

            // 2. BÁN KÍNH TÌM KIẾM
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Text(
                    isVi ? '2. Bán kính tìm kiếm quanh trường' : '2. Search Radius',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: GoogleFonts.nunito(
                      fontSize: 16.5,
                      fontWeight: FontWeight.w800,
                      color: const Color(0xFF1E293B),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                  decoration: BoxDecoration(
                    color: const Color(0xFFEBF6F3),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    '${_searchRadiusKm.toStringAsFixed(1)} km',
                    style: GoogleFonts.nunito(
                      fontSize: 14,
                      fontWeight: FontWeight.w800,
                      color: const Color(0xFF0D7A65),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildRadiusChip(1.0, isVi ? '1.0 km (Gần trường)' : '1.0 km'),
                _buildRadiusChip(2.0, isVi ? '2.0 km (Chuẩn HVNN)' : '2.0 km'),
                _buildRadiusChip(3.0, isVi ? '3.0 km (Đặng Xá/Ocean)' : '3.0 km'),
                _buildRadiusChip(5.0, isVi ? '5.0 km (Gia Lâm)' : '5.0 km'),
              ],
            ),
            Slider(
              value: _searchRadiusKm.clamp(1.0, 10.0),
              min: 1.0,
              max: 10.0,
              divisions: 18,
              activeColor: const Color(0xFF0D7A65),
              inactiveColor: const Color(0xFFE2E8F0),
              onChanged: (val) => setState(() => _searchRadiusKm = val),
            ),
            const SizedBox(height: 14),

            // 3. CÁC TAG MÓN ĂN YÊU THÍCH
            Text(
              isVi ? '3. Tag món ăn sinh viên yêu thích' : '3. Favorite Food Tags',
              style: GoogleFonts.nunito(
                fontSize: 16.5,
                fontWeight: FontWeight.w800,
                color: const Color(0xFF1E293B),
              ),
            ),
            const SizedBox(height: 4),
            Text(
              isVi
                  ? 'Chọn các tag bạn quan tâm để gợi ý món ăn chuẩn xác hơn'
                  : 'Select tags to personalize your food recommendations',
              style: GoogleFonts.nunito(
                fontSize: 13.5,
                fontWeight: FontWeight.w600,
                color: const Color(0xFF334155),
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
                    selectedColor: const Color(0xFF0D7A65),
                    labelStyle: GoogleFonts.nunito(
                      fontSize: 14,
                      fontWeight: isSelected ? FontWeight.w800 : FontWeight.w600,
                      color: isSelected ? Colors.white : const Color(0xFF1E293B),
                    ),
                    backgroundColor: const Color(0xFFF8FAFC),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(20),
                      side: BorderSide(
                        color: isSelected ? const Color(0xFF0D7A65) : const Color(0xFFCBD5E1),
                      ),
                    ),
                    showCheckmark: isSelected,
                    checkmarkColor: Colors.white,
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 24),

            // Nút Lưu
            PressableScale(
              enabled: !_saving,
              child: SizedBox(
                width: double.infinity,
                height: 48,
                child: FilledButton.icon(
                  key: const ValueKey('btn_save_preferences'),
                  onPressed: _saving ? null : _save,
                  style: FilledButton.styleFrom(
                    backgroundColor: const Color(0xFF0D7A65),
                    foregroundColor: Colors.white,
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
                        : (isVi ? 'Lưu cài đặt sở thích' : 'Save Preferences'),
                    style: GoogleFonts.nunito(
                      fontSize: 16.5,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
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
        selectedColor: const Color(0xFF0D7A65),
        labelStyle: GoogleFonts.nunito(
          fontSize: 13.5,
          fontWeight: isSelected ? FontWeight.w800 : FontWeight.w600,
          color: isSelected ? Colors.white : const Color(0xFF1E293B),
        ),
        backgroundColor: Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(
            color: isSelected ? const Color(0xFF0D7A65) : const Color(0xFFCBD5E1),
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
        selectedColor: const Color(0xFF0D7A65),
        labelStyle: GoogleFonts.nunito(
          fontSize: 13.5,
          fontWeight: isSelected ? FontWeight.w800 : FontWeight.w600,
          color: isSelected ? Colors.white : const Color(0xFF1E293B),
        ),
        backgroundColor: Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: BorderSide(
            color: isSelected ? const Color(0xFF0D7A65) : const Color(0xFFCBD5E1),
          ),
        ),
      ),
    );
  }
}
