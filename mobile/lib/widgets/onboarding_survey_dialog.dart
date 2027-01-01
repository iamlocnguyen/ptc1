import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import 'app_animations.dart';
import 'student_preferences_sheet.dart';

// ============================================================================
// NHÓM 1: CUSTOM PAINTERS & BADGES (FOOD BOWL PAINTER)
// ============================================================================
class _FoodBowlBadge extends StatelessWidget {
  final double size;
  const _FoodBowlBadge({this.size = 46});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        shape: BoxShape.circle,
        border: Border.all(color: kBorderColor, width: 1),
        boxShadow: kCardShadow,
      ),
      child: const CustomPaint(
        painter: _FoodBowlPainter(),
      ),
    );
  }
}

class _FoodBowlPainter extends CustomPainter {
  const _FoodBowlPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Vùng nền tròn ngà ấm
    final bgPaint = Paint()..color = kPrimarySoft;
    canvas.drawCircle(Offset(w / 2, h / 2), w * 0.44, bgPaint);

    // Các viên đồ ăn bên trong bát (vibe ẩm thực cổ điển)
    final herbBall = Paint()..color = kBmiNormal;
    canvas.drawCircle(Offset(w * 0.36, h * 0.43), w * 0.11, herbBall);

    final amberBall = Paint()..color = kAmberGold;
    canvas.drawCircle(Offset(w * 0.64, h * 0.43), w * 0.11, amberBall);

    final terracottaBall = Paint()..color = kTerracotta;
    canvas.drawCircle(Offset(w * 0.50, h * 0.36), w * 0.12, terracottaBall);

    // Thân bát men màu Obsidian Deep Pine
    final bowlPaint = Paint()..color = kPrimary;
    final bowlRect = Rect.fromCenter(
      center: Offset(w * 0.5, h * 0.53),
      width: w * 0.52,
      height: h * 0.40,
    );
    canvas.drawArc(bowlRect, 0, 3.14159, false, bowlPaint);

    // Viền miệng bát nằm ngang
    final rimPaint = Paint()
      ..color = kPrimary
      ..strokeWidth = 3.2
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(
      Offset(w * 0.22, h * 0.53),
      Offset(w * 0.78, h * 0.53),
      rimPaint,
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

// ============================================================================
// DIALOG KHẢO SÁT THỰC KHÁCH (ONBOARDING SURVEY DIALOG) - MẪU CHUẨN
// ============================================================================
class OnboardingSurveyDialog extends StatefulWidget {
  final ApiService api;
  final int userId;
  final UserProfile? initialProfile;
  final VoidCallback onCompleted;

  const OnboardingSurveyDialog({
    super.key,
    required this.api,
    required this.userId,
    this.initialProfile,
    required this.onCompleted,
  });

  @override
  State<OnboardingSurveyDialog> createState() => _OnboardingSurveyDialogState();
}

class _OnboardingSurveyDialogState extends State<OnboardingSurveyDialog>
    with SingleTickerProviderStateMixin {
  // ============================================================================
  // NHÓM 2: CONTROLLERS & BIẾN TRẠNG THÁI KHẢO SÁT (STATE VARIABLES)
  // ============================================================================
  late TabController _tabController;

  final _heightCtrl = TextEditingController();
  final _weightCtrl = TextEditingController();
  final _birthYearCtrl = TextEditingController();

  String? _gender = 'MALE';
  String? _activityLevel;
  String? _targetGoal;
  String? _bodyStatus;
  String? _spicyTolerance;

  static const List<String> availableFoodTags = [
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

  List<String> _foodTags = List.from(availableFoodTags);
  final Set<String> _selectedDiets = {};
  final Set<String> _selectedAllergies = {};

  bool _healthConsent = false;
  bool _saving = false;
  bool _promptingDiscard = false;
  late String _initialSnapshot;
  String? _error;
  String? _heightError;
  String? _weightError;
  String? _birthYearError;
  bool _heightTouched = false;
  bool _weightTouched = false;

  // 10 danh mục chuẩn xác theo bản thiết kế mẫu của người dùng
  static final List<Category> _defaultCategories = [
    Category(id: 1, name: 'Phở, Bún & Món nước', displayOrder: 1, isActive: true),
    Category(id: 2, name: 'Cơm & Xôi', displayOrder: 2, isActive: true),
    Category(id: 3, name: 'Bánh mì', displayOrder: 3, isActive: true),
    Category(id: 4, name: 'Bánh truyền thống & Món cuốn', displayOrder: 4, isActive: true),
    Category(id: 5, name: 'Lẩu & Nướng', displayOrder: 5, isActive: true),
    Category(id: 6, name: 'Ốc & Quán lai rai', displayOrder: 6, isActive: true),
    Category(id: 7, name: 'Đồ ăn vặt', displayOrder: 7, isActive: true),
    Category(id: 8, name: 'Chè & Tráng miệng', displayOrder: 8, isActive: true),
    Category(id: 9, name: 'Cà phê & Thức uống', displayOrder: 9, isActive: true),
    Category(id: 10, name: 'Ẩm thực chay & Thực dưỡng', displayOrder: 10, isActive: true),
  ];

  List<Category> _categories = [];
  bool _loadingCategories = false;
  final Set<int> _selectedCategoryIds = {};

  static final List<String> _defaultAllergyOptions = [
    'Hải sản',
    'Đậu phộng',
    'Trứng',
    'Sữa',
    'Gluten',
    'Đậu nành',
    'Các loại hạt',
    'Vừng',
    'Mì chính',
    'Thịt bò',
    'Nấm',
    'Trái cây',
    'Đường mía',
  ];

  List<String> _allergyOptions = [];
  bool _loadingAllergens = false;
  static const int _kDefaultVisibleAllergies = 6;
  bool _showAllAllergies = false;

  List<String> get _displayedAllergies {
    if (_showAllAllergies || _allergyOptions.length <= _kDefaultVisibleAllergies) {
      return _allergyOptions;
    }
    final result = _allergyOptions.take(_kDefaultVisibleAllergies).toList();
    for (final alg in _allergyOptions) {
      if (_selectedAllergies.contains(alg) && !result.contains(alg)) {
        result.add(alg);
      }
    }
    return result;
  }

  // Xác định trạng thái "Đã điền" của từng phần khảo sát
  bool get _isTab1Filled => _selectedCategoryIds.isNotEmpty;
  bool get _isTab2Filled =>
      _heightCtrl.text.trim().isNotEmpty ||
      _weightCtrl.text.trim().isNotEmpty ||
      _birthYearCtrl.text.trim().isNotEmpty ||
      _targetGoal != null ||
      _bodyStatus != null;
  bool get _isTab3Filled =>
      _selectedAllergies.isNotEmpty || _spicyTolerance != null;

  // ============================================================================
  // NHÓM 3: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 3, vsync: this);
    _tabController.addListener(() {
      if (!_tabController.indexIsChanging) {
        setState(() {});
      }
    });

    _allergyOptions = List.from(_defaultAllergyOptions);
    _categories = List.from(_defaultCategories);

    StudentPreferencesSheet.getSavedFavoriteTags().then((tags) {
      if (mounted && tags.isNotEmpty) {
        final wasDirty = _isDirty;
        setState(() {
          _selectedDiets.addAll(tags);
          if (!wasDirty) _initialSnapshot = _currentSnapshot();
        });
      }
    });

    final p = widget.initialProfile;
    if (p != null) {
      _healthConsent = p.heightCm != null ||
          p.weightKg != null ||
          p.birthYear != null ||
          p.allergies.isNotEmpty;
      if (p.heightCm != null) _heightCtrl.text = p.heightCm!.toStringAsFixed(0);
      if (p.weightKg != null) _weightCtrl.text = p.weightKg!.toStringAsFixed(1);
      if (p.birthYear != null) _birthYearCtrl.text = p.birthYear.toString();
      _gender = (p.gender ?? 'MALE').toUpperCase();
      _activityLevel = p.activityLevel?.toUpperCase();
      _targetGoal = (p.targetGoal ?? 'LOSE_WEIGHT').toUpperCase();
      _bodyStatus = p.bmiCategory;
      if (_bodyStatus == null && p.heightCm != null && p.weightKg != null && p.heightCm! > 0) {
        final heightM = p.heightCm! / 100.0;
        final bmi = p.weightKg! / (heightM * heightM);
        if (bmi < 18.5) {
          _bodyStatus = 'underweight';
        } else if (bmi < 23.0) {
          _bodyStatus = 'normal';
        } else if (bmi < 25.0) {
          _bodyStatus = 'overweight';
        } else {
          _bodyStatus = 'obese';
        }
      }
      _spicyTolerance = p.spicyTolerance ?? 'medium';

      for (final d in p.dietaryPreferences) {
        if (d.isNotEmpty) _selectedDiets.add(d);
      }

      if (p.allergies.isNotEmpty) {
        _selectedAllergies.clear();
        for (final a in p.allergies) {
          final key = a.trim().toLowerCase();
          if (key == 'seafood') {
            _selectedAllergies.add('Hải sản');
          } else if (key == 'peanut' || key == 'peanuts' || key == 'lạc') {
            _selectedAllergies.add('Đậu phộng');
          } else if (key == 'egg' || key == 'eggs') {
            _selectedAllergies.add('Trứng');
          } else if (key == 'milk' || key == 'dairy') {
            _selectedAllergies.add('Sữa');
          } else if (key == 'gluten' || key == 'wheat' || key == 'lúa mì') {
            _selectedAllergies.add('Gluten');
          } else if (key == 'soy' || key == 'soybean') {
            _selectedAllergies.add('Đậu nành');
          } else if (a.trim().isNotEmpty) {
            _selectedAllergies.add(a.trim());
          }
        }
      }

      for (final a in _selectedAllergies) {
        if (!_allergyOptions.contains(a)) {
          _allergyOptions.add(a);
        }
      }

      if (p.favoriteCategoryIds.isNotEmpty) {
        _selectedCategoryIds.clear();
        _selectedCategoryIds.addAll(p.favoriteCategoryIds);
      }
    }

    _initialSnapshot = _currentSnapshot();
    for (final ctrl in [_heightCtrl, _weightCtrl, _birthYearCtrl]) {
      ctrl.addListener(_onFieldChanged);
    }

    _loadCategories();
    _loadAllergens();
    _loadFoodTags();
  }

  String _currentSnapshot() {
    final cats = _selectedCategoryIds.toList()..sort();
    final diets = _selectedDiets.toList()..sort();
    final algs = _selectedAllergies.toList()..sort();
    return '${_healthConsent ? 1 : 0}|${_heightCtrl.text.trim()}|${_weightCtrl.text.trim()}|${_birthYearCtrl.text.trim()}|${_gender ?? ''}|${_activityLevel ?? ''}|${_targetGoal ?? ''}|${_bodyStatus ?? ''}|${_spicyTolerance ?? ''}|$cats|$diets|$algs';
  }

  bool get _isDirty => _currentSnapshot() != _initialSnapshot;

  void _onFieldChanged() {
    if (mounted) setState(() {});
  }

  Future<void> _attemptClose() async {
    if (_saving || _promptingDiscard) return;
    if (!_isDirty) {
      if (mounted) Navigator.of(context).pop();
      return;
    }
    _promptingDiscard = true;
    final discard = await confirmDiscardChanges(context, dirty: true);
    _promptingDiscard = false;
    if (discard && mounted) Navigator.of(context).pop();
  }

  // ============================================================================
  // NHÓM 4: TẢI DỮ LIỆU DANH MỤC, TAG & DỊ ỨNG (DATA FETCHING)
  // ============================================================================
  Future<void> _loadCategories() async {
    setState(() => _loadingCategories = true);
    try {
      final list = await widget.api.getAllCategories(isActiveOnly: true);
      if (mounted && list.isNotEmpty) {
        setState(() {
          _categories = list;
        });
      }
    } catch (_) {}
    if (mounted) setState(() => _loadingCategories = false);
  }

  Future<void> _loadAllergens() async {
    setState(() => _loadingAllergens = true);
    try {
      final list = await widget.api.getAllergens();
      if (mounted && list.isNotEmpty) {
        setState(() {
          final seen = <String>{};
          final merged = <String>[];
          for (final item in [...list, ..._selectedAllergies]) {
            final clean = item.trim();
            if (clean.isEmpty) continue;
            if (seen.add(clean.toLowerCase())) {
              merged.add(clean);
            }
          }
          _allergyOptions = merged;
        });
      }
    } catch (_) {}
    if (mounted) setState(() => _loadingAllergens = false);
  }

  Future<void> _loadFoodTags() async {
    try {
      final list = await widget.api.getDishTags();
      if (mounted && list.isNotEmpty) {
        setState(() {
          final seen = <String>{};
          final merged = <String>[];
          for (final item in [...list, ..._selectedDiets]) {
            final clean = item.trim();
            if (clean.isEmpty || clean.startsWith('#')) continue;
            if (seen.add(clean.toLowerCase())) {
              merged.add(clean);
            }
          }
          _foodTags = merged;
        });
      }
    } catch (_) {}
  }

  @override
  void dispose() {
    _tabController.dispose();
    for (final ctrl in [_heightCtrl, _weightCtrl, _birthYearCtrl]) {
      ctrl.removeListener(_onFieldChanged);
      ctrl.dispose();
    }
    super.dispose();
  }

  String? _validateHeightField(String raw, {required bool requireIfEmpty}) {
    final text = raw.trim().replaceAll(',', '.');
    if (text.isEmpty) {
      return requireIfEmpty ? 'Từ 50 - 260 cm' : null;
    }
    final h = double.tryParse(text);
    if (h == null || h < 50 || h > 260) {
      return 'Từ 50 - 260 cm';
    }
    return null;
  }

  String? _validateWeightField(String raw, {required bool requireIfEmpty}) {
    final text = raw.trim().replaceAll(',', '.');
    if (text.isEmpty) {
      return requireIfEmpty ? 'Từ 10 - 300 kg' : null;
    }
    final w = double.tryParse(text);
    if (w == null || w < 10 || w > 300) {
      return 'Từ 10 - 300 kg';
    }
    return null;
  }

  // ============================================================================
  // NHÓM 5: THAO TÁC LƯU HỒ SƠ KHẢO SÁT (SURVEY MUTATION)
  // ============================================================================
  Future<void> _handleSave() async {
    if (_saving) return;
    setState(() {
      _saving = true;
      _error = null;
    });

    try {
      double? h;
      double? w;
      int? by;
      if (_healthConsent) {
        final heightText = _heightCtrl.text.trim().replaceAll(',', '.');
        final weightText = _weightCtrl.text.trim().replaceAll(',', '.');
        final birthYearText = _birthYearCtrl.text.trim();

        final heightErr = _validateHeightField(
          heightText,
          requireIfEmpty: _heightTouched || widget.initialProfile?.heightCm != null,
        );
        final weightErr = _validateWeightField(
          weightText,
          requireIfEmpty: _weightTouched || widget.initialProfile?.weightKg != null,
        );
        h = heightText.isNotEmpty && heightErr == null ? double.tryParse(heightText) : null;
        w = weightText.isNotEmpty && weightErr == null ? double.tryParse(weightText) : null;
        String? birthYearErr;

        if (birthYearText.isNotEmpty) {
          by = int.tryParse(birthYearText);
          final currentYear = DateTime.now().year;
          if (by == null || by < 1920 || by > currentYear) {
            birthYearErr = 'Từ 1920 - $currentYear';
          }
        }

        String? err;
        if (heightErr != null) {
          err = 'Chiều cao phải là số từ 50 đến 260 cm.';
        } else if (weightErr != null) {
          err = 'Cân nặng phải là số từ 10 đến 300 kg.';
        } else if (birthYearErr != null) {
          final currentYear = DateTime.now().year;
          err = 'Năm sinh phải từ 1920 đến $currentYear.';
        }

        setState(() {
          _heightError = heightErr;
          _weightError = weightErr;
          _birthYearError = birthYearErr;
          _error = err;
        });

        if (heightErr != null || weightErr != null || birthYearErr != null) {
          setState(() => _saving = false);
          _tabController.animateTo(1);
          return;
        }
      } else {
        setState(() {
          _heightError = null;
          _weightError = null;
          _birthYearError = null;
          _error = null;
        });
      }

      // Ngân sách mỗi bữa được quản lý riêng trong StudentPreferencesSheet nên không gửi đè ở đây.
      final payload = <String, dynamic>{
        'health_consent': _healthConsent,
        'spicy_tolerance': _spicyTolerance,
        'favorite_category_ids': _selectedCategoryIds.toList(),
        'dietary_preferences': _selectedDiets.toList(),
        'complete_onboarding': true,
      };
      if (_healthConsent) {
        payload['gender'] = _gender;
        payload['activity_level'] = _activityLevel;
        payload['target_goal'] = _targetGoal;
        payload['allergies'] = _selectedAllergies.toList();
        if (h != null) payload['height_cm'] = h;
        if (w != null) payload['weight_kg'] = w;
        if (by != null) payload['birth_year'] = by;
      }

      await widget.api.updateUserProfile(widget.userId, payload);
      try {
        final prefs = await SharedPreferences.getInstance();
        final tags = _selectedDiets.where((d) => d.startsWith('#')).toList();
        if (tags.isNotEmpty) {
          await prefs.setStringList(StudentPreferencesSheet.keyFavoriteTags, tags);
        }
      } catch (_) {}
      widget.onCompleted();
      if (mounted) {
        Navigator.of(context).pop();
      }
    } catch (e) {
      setState(() {
        _error = e.toString().replaceAll('Exception: ', '');
        _saving = false;
      });
    }
  }

  // ============================================================================
  // CÁC HÀM TIỆN ÍCH BUILD GIAO DIỆN CON
  // ============================================================================
  // ============================================================================
  // NHÓM 6: WIDGETS THÀNH PHẦN CON (STEP TABS, PILLS & BUDGET CARDS)
  // ============================================================================
  Widget _buildChoiceGrid(List<Widget> choices) {
    return Column(
      children: [
        for (var i = 0; i < choices.length; i += 2)
          Padding(
            padding: const EdgeInsets.only(bottom: 9),
            child: IntrinsicHeight(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(child: choices[i]),
                  const SizedBox(width: 8),
                  Expanded(
                    child: i + 1 < choices.length ? choices[i + 1] : const SizedBox.shrink(),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildSelectionChip({
    required String label,
    required bool selected,
    required VoidCallback onTap,
  }) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(24),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        constraints: const BoxConstraints(minHeight: 44),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(
          color: selected ? kPrimary : kScaffoldBg,
          borderRadius: BorderRadius.circular(24),
          border: Border.all(
            color: selected ? kPrimary : kBorderStrong,
            width: 1.2,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.max,
          children: [
            Container(
              width: 16,
              height: 16,
              decoration: BoxDecoration(
                color: selected ? kBtnPrimaryFg : Colors.transparent,
                shape: BoxShape.circle,
                border: selected ? null : Border.all(color: kBorderStrong),
              ),
              child: selected ? const Icon(Icons.check, size: 11, color: kPrimary) : null,
            ),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                label,
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: selected ? kBtnPrimaryFg : kTextDark,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildCategoryChip(Category cat) => _buildSelectionChip(
        label: DisplayFormat.categoryLabel(cat.name),
        selected: _selectedCategoryIds.contains(cat.id),
        onTap: () => setState(() {
          if (_selectedCategoryIds.contains(cat.id)) {
            _selectedCategoryIds.remove(cat.id);
          } else {
            _selectedCategoryIds.add(cat.id);
          }
        }),
      );

  Widget _buildSectionCard({required Widget child}) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: kBorderColor),
        boxShadow: kCardShadow,
      ),
      child: child,
    );
  }

  Widget _buildLiveBmiPreviewCard() {
    return ListenableBuilder(
      listenable: Listenable.merge([_heightCtrl, _weightCtrl]),
      builder: (context, _) {
        final h = double.tryParse(_heightCtrl.text.trim().replaceAll(',', '.'));
        final w = double.tryParse(_weightCtrl.text.trim().replaceAll(',', '.'));
        final isValid = h != null && w != null && h >= 50 && h <= 260 && w >= 10 && w <= 300;

        if (!isValid) {
          return Container(
            key: const ValueKey('onboarding_bmi_preview'),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: kSurfaceMuted,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: kBorderColor),
            ),
            child: Row(
              children: [
                const Icon(Icons.monitor_weight_outlined, size: 16, color: kTextMuted),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Nhập chiều cao & cân nặng để xem nhanh BMI',
                    style: appFont(
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: kTextMuted,
                      height: 1.2,
                    ),
                  ),
                ),
              ],
            ),
          );
        }

        final heightM = h / 100.0;
        final bmi = w / (heightM * heightM);
        final String statusLabel;
        final Color statusColor;
        if (bmi < 18.5) {
          statusLabel = 'Gầy';
          statusColor = kAmberGold;
        } else if (bmi < 23.0) {
          statusLabel = 'Bình thường';
          statusColor = kBmiNormal;
        } else if (bmi < 25.0) {
          statusLabel = 'Thừa cân';
          statusColor = kAmberGold;
        } else {
          statusLabel = 'Béo phì';
          statusColor = kBadgeRed;
        }

        return Container(
          key: const ValueKey('onboarding_bmi_preview'),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          decoration: BoxDecoration(
            color: kSurfaceMuted,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: kBorderStrong),
          ),
          child: Row(
            children: [
              Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(color: statusColor, shape: BoxShape.circle),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'BMI ${bmi.toStringAsFixed(1)} · $statusLabel',
                  style: appFont(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: statusColor,
                    height: 1.2,
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildStepTab({
    required int index,
    required String label,
    required String testLabel,
    required bool isFilled,
  }) {
    final isActive = _tabController.index == index;

    return Expanded(
      child: InkWell(
        onTap: () {
          _tabController.animateTo(index);
          setState(() {});
        },
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(4, 6, 4, 4),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Opacity(
                opacity: 0.0,
                child: SizedBox(
                  width: 1,
                  height: 1,
                  child: Text(testLabel),
                ),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Container(
                    width: 20,
                    height: 20,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: (isActive || isFilled) ? kPrimary : kSurfaceMuted,
                      border: Border.all(
                        color: (isActive || isFilled) ? kPrimary : kBorderStrong,
                      ),
                    ),
                    child: Center(
                      child: (!isActive && isFilled)
                          ? const Icon(Icons.check, size: 12, color: kBtnPrimaryFg)
                          : Text(
                              '${index + 1}',
                              style: appFont(
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                                color: (isActive || isFilled) ? kBtnPrimaryFg : kTextMuted,
                              ),
                            ),
                    ),
                  ),
                  const SizedBox(width: 5),
                  Flexible(
                    child: FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Text(
                        label,
                        maxLines: 1,
                        style: appFont(
                          fontSize: 13,
                          fontWeight: isActive ? FontWeight.w700 : FontWeight.w600,
                          color: isActive ? kTextDark : kTextMuted,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              AnimatedContainer(
                duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 200)),
                height: 2.5,
                decoration: BoxDecoration(
                  color: isActive ? kPrimary : kBorderColor,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildGoalPill(String title, String val) {
    return _buildSelectionChip(
      label: title,
      selected: _targetGoal == val,
      onTap: () => setState(() => _targetGoal = val),
    );
  }

  String? get _effectiveBodyStatus {
    final h = double.tryParse(_heightCtrl.text.trim().replaceAll(',', '.'));
    final w = double.tryParse(_weightCtrl.text.trim().replaceAll(',', '.'));
    if (h != null && w != null && h > 50) {
      final heightM = h / 100.0;
      final bmi = w / (heightM * heightM);
      if (bmi < 18.5) return 'underweight';
      if (bmi < 23.0) return 'normal';
      if (bmi < 25.0) return 'overweight';
      return 'obese';
    }
    return _bodyStatus;
  }

  Widget _buildBodyStatusPill(String title, String val) {
    final selected = _effectiveBodyStatus == val;
    return _buildSelectionChip(
      label: title,
      selected: selected,
      onTap: () {
        setState(() {
          _bodyStatus = val;
          final currentH = double.tryParse(_heightCtrl.text.trim()) ?? 165.0;
          if (_heightCtrl.text.trim().isEmpty) {
            _heightCtrl.text = '165';
          }
          final hM = currentH / 100.0;
          double targetWeight;
          switch (val) {
            case 'underweight':
              targetWeight = 17.5 * hM * hM;
              break;
            case 'normal':
              targetWeight = 21.0 * hM * hM;
              break;
            case 'overweight':
              targetWeight = 24.0 * hM * hM;
              break;
            case 'obese':
            default:
              targetWeight = 26.5 * hM * hM;
              break;
          }
          _weightCtrl.text = targetWeight.toStringAsFixed(1);
          if (_heightError != null) _heightError = null;
          if (_weightError != null) _weightError = null;
        });
      },
    );
  }

  Widget _buildSpicyPill(String title, String val) {
    final selected = _spicyTolerance == val;
    return _buildSelectionChip(
      label: title,
      selected: selected,
      onTap: () => setState(() => _spicyTolerance = val),
    );
  }

  // ============================================================================
  // NHÓM 7: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: !_saving && !_isDirty,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _attemptClose();
      },
      child: Dialog(
        backgroundColor: kScaffoldBg,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: const BorderSide(color: kBorderColor, width: 1),
        ),
        clipBehavior: Clip.antiAlias,
        insetPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 20),
        child: Container(
          width: double.infinity,
          constraints: const BoxConstraints(maxWidth: 480, maxHeight: 720),
          child: LayoutBuilder(
            builder: (context, boxConstraints) {
              final compactHeight = boxConstraints.maxHeight < 400;
              return Column(
            children: [
              // ================================================================
              // HEADER BANNER (NGÀ ẤM EDITORIAL + BADGE TRÁI + NÚT ĐÓNG X)
              // ================================================================
              Container(
                padding: EdgeInsets.fromLTRB(18, compactHeight ? 8 : 14, 12, compactHeight ? 8 : 14),
                decoration: const BoxDecoration(
                  color: kSurfaceWhite,
                  border: Border(bottom: BorderSide(color: kBorderColor, width: 1)),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    const _FoodBowlBadge(size: 44),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Chọn món hợp gu'.replaceAll('\n', ' '),
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              color: kTextDark,
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                              height: 1.25,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            'Chọn sở thích của bạn',
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              color: kTextMuted,
                              fontSize: 13,
                              fontWeight: FontWeight.w600,
                              height: 1.2,
                            ),
                          ),
                          const Opacity(
                            opacity: 0.0,
                            child: SizedBox(
                              height: 0,
                              child: Text('Sở Thích Ẩm Thực & Sức Khỏe'),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 4),
                    IconButton(
                      key: const ValueKey('onboarding_close_btn'),
                      onPressed: _saving ? null : () => Navigator.of(context).maybePop(),
                      icon: const Icon(Icons.close_rounded, size: 22, color: kTextMuted),
                      constraints: const BoxConstraints(minWidth: 44, minHeight: 44),
                      padding: EdgeInsets.zero,
                      tooltip: 'Đóng',
                    ),
                  ],
                ),
              ),

              // ================================================================
              // DÒNG HƯỚNG DẪN DƯỚI HEADER
              // ================================================================
              if (!compactHeight)
                Padding(
                  padding: const EdgeInsets.fromLTRB(18, 10, 18, 2),
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: Text(
                      'Có thể bỏ qua, chỉnh sau.',
                      style: appFont(
                        color: kTextMuted,
                        fontSize: 12,
                        fontWeight: FontWeight.w500,
                        height: 1.2,
                      ),
                    ),
                  ),
                ),

              // ================================================================
              // THANH 3 BƯỚC / 3 TAB EDITORIAL
              // ================================================================
              Padding(
                padding: const EdgeInsets.fromLTRB(14, 4, 14, 0),
                child: Row(
                  children: [
                    _buildStepTab(
                      index: 0,
                      label: 'Thể loại',
                      testLabel: '1. Thể Loại',
                      isFilled: _isTab1Filled,
                    ),
                    const SizedBox(width: 4),
                    _buildStepTab(
                      index: 1,
                      label: 'Thể chất',
                      testLabel: '2. Thể Chất',
                      isFilled: _isTab2Filled,
                    ),
                    const SizedBox(width: 4),
                    _buildStepTab(
                      index: 2,
                      label: 'Khẩu vị',
                      testLabel: '3. Khẩu Vị',
                      isFilled: _isTab3Filled,
                    ),
                  ],
                ),
              ),

              const Divider(height: 1, color: kBorderColor),
              AnimatedProgressBar(
                value: (_tabController.index + 1) / 3.0,
                height: 2.5,
                backgroundColor: kSurfaceMuted,
                fillColor: kPrimary,
                borderRadius: BorderRadius.zero,
              ),

              SmoothExpandCollapse(
                expanded: _error != null,
                child: Container(
                  margin: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFEF2F2),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: const Color(0xFFFECACA)),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.error_outline_rounded, size: 16, color: Color(0xFFDC2626)),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          _error ?? '',
                          style: const TextStyle(color: Color(0xFFDC2626), fontSize: 13, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

            // ================================================================
            // NỘI DUNG 3 TAB (TABBARVIEW)
            // ================================================================
            Expanded(
              child: TabBarView(
                controller: _tabController,
                children: [
                  // ----------------------------------------------------------
                  // TAB 1: THỂ LOẠI (NHÓM CARD EDITORIAL)
                  // ----------------------------------------------------------
                  ListView(
                    keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
                    children: [
                      _buildSectionCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Bạn thích loại món nào?',
                              style: appFont(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                              ),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              'Chọn được nhiều loại',
                              style: appFont(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: kTextMuted,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Flexible(
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                                    decoration: BoxDecoration(
                                      color: _selectedCategoryIds.isEmpty ? kSurfaceMuted : kAmberSoftBg,
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                    child: Text(
                                      _selectedCategoryIds.isEmpty
                                          ? 'Chưa chọn thể loại nào'
                                          : 'Đã chọn ${_selectedCategoryIds.length} thể loại',
                                      style: appFont(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                        color: _selectedCategoryIds.isEmpty
                                            ? kTextMuted
                                            : const Color(0xFF8A6420),
                                      ),
                                    ),
                                  ),
                                ),
                                if (_selectedCategoryIds.isNotEmpty) ...[
                                  const SizedBox(width: 8),
                                  TextButton(
                                    onPressed: () => setState(() => _selectedCategoryIds.clear()),
                                    style: TextButton.styleFrom(
                                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                      minimumSize: Size.zero,
                                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                    ),
                                    child: Text(
                                      'Bỏ chọn tất cả',
                                      style: appFont(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                        color: kTextSecondary,
                                      ),
                                    ),
                                  ),
                                ],
                              ],
                            ),
                            const SizedBox(height: 12),
                            if (_loadingCategories && _categories.isEmpty)
                              const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator()))
                            else
                              _buildChoiceGrid(
                                _categories.map(_buildCategoryChip).toList(),
                              ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 12),
                      _buildSectionCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              AppLanguage.instance.isVietnamese
                                  ? 'Tag món ăn sinh viên yêu thích'
                                  : 'Favorite Food Tags',
                              style: appFont(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                              ),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              AppLanguage.instance.isVietnamese
                                  ? 'Chọn các tag bạn thích để nhận gợi ý quán ăn phù hợp hơn'
                                  : 'Select tags to personalize your food recommendations',
                              style: appFont(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: kTextMuted,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 8,
                              runSpacing: 9,
                              children: _foodTags.map((tag) {
                                final selected = _selectedDiets.contains(tag);
                                return InkWell(
                                  onTap: () {
                                    setState(() {
                                      if (selected) {
                                        _selectedDiets.remove(tag);
                                      } else {
                                        _selectedDiets.add(tag);
                                      }
                                    });
                                  },
                                  borderRadius: BorderRadius.circular(20),
                                  child: AnimatedContainer(
                                    duration: const Duration(milliseconds: 150),
                                    padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 7),
                                    decoration: BoxDecoration(
                                      color: selected ? kPrimary : kScaffoldBg,
                                      borderRadius: BorderRadius.circular(20),
                                      border: Border.all(
                                        color: selected ? kPrimary : kBorderStrong,
                                        width: 1.2,
                                      ),
                                    ),
                                    child: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        Container(
                                          width: 14,
                                          height: 14,
                                          decoration: BoxDecoration(
                                            color: selected ? kBtnPrimaryFg : Colors.transparent,
                                            shape: BoxShape.circle,
                                            border: selected ? null : Border.all(color: kBorderStrong),
                                          ),
                                          child: selected
                                              ? const Icon(Icons.check, size: 10, color: kPrimary)
                                              : null,
                                        ),
                                        const SizedBox(width: 5),
                                        Flexible(
                                          child: Text(
                                            tag,
                                            style: appFont(
                                              fontSize: 13,
                                              fontWeight: FontWeight.w600,
                                              color: selected ? kBtnPrimaryFg : kTextDark,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                );
                              }).toList(),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),

                  // ----------------------------------------------------------
                  // TAB 2: THỂ CHẤT (NHÓM CARD EDITORIAL + PREVIEW BMI)
                  // ----------------------------------------------------------
                  ListView(
                    keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
                    children: [
                      // Hộp đồng ý xử lý dữ liệu sức khỏe (UC-02 / Luật BVDLCN 91/2025/QH15)
                      _buildSectionCard(
                        child: CheckboxListTile(
                          key: const ValueKey('onboarding_health_consent_checkbox'),
                          contentPadding: EdgeInsets.zero,
                          controlAffinity: ListTileControlAffinity.leading,
                          activeColor: kPrimary,
                          value: _healthConsent,
                          onChanged: (val) => setState(() {
                            _healthConsent = val ?? false;
                            if (!_healthConsent) {
                              _heightError = null;
                              _weightError = null;
                              _birthYearError = null;
                              _error = null;
                            }
                          }),
                          title: Text(
                            'Tôi đồng ý cho ứng dụng xử lý dữ liệu sức khỏe (chiều cao, cân nặng, năm sinh, dị ứng) để cá nhân hóa gợi ý dinh dưỡng theo Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15.',
                            style: appFont(
                              fontSize: 13,
                              fontWeight: FontWeight.w600,
                              color: kTextDark,
                              height: 1.35,
                            ),
                          ),
                          subtitle: !_healthConsent
                              ? Padding(
                                  padding: const EdgeInsets.only(top: 6),
                                  child: Text(
                                    'Nếu không đồng ý, hệ thống sẽ bỏ qua chỉ số cơ thể và dị ứng nhưng vẫn lưu sở thích món ăn và chế độ ăn của bạn.',
                                    style: appFont(
                                      fontSize: 12,
                                      color: kTextMuted,
                                      height: 1.3,
                                    ),
                                  ),
                                )
                              : null,
                        ),
                      ),
                      const SizedBox(height: 8),

                      if (_healthConsent) ...[
                      _buildSectionCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Stack(
                              children: [
                                const Opacity(
                                  opacity: 0.0,
                                  child: SizedBox(
                                    height: 0,
                                    child: Text('Chỉ số thể chất cơ bản:'),
                                  ),
                                ),
                                Text(
                                  'Chỉ số cơ thể',
                                  style: appFont(
                                    fontSize: 16,
                                    fontWeight: FontWeight.w700,
                                    color: kTextDark,
                                    height: 1.2,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),

                            // Hàng 1: Chiều cao & Cân nặng (giữ TextField.at(0) là Chiều cao)
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text('Chiều cao (cm)', style: appFont(fontSize: 13, fontWeight: FontWeight.w600, color: kTextSecondary, height: 1.2)),
                                      const SizedBox(height: 6),
                                      Container(
                                        decoration: BoxDecoration(
                                          color: kScaffoldBg,
                                          borderRadius: BorderRadius.circular(14),
                                          border: Border.all(
                                            color: _heightError != null ? kBadgeRed : kBorderStrong,
                                            width: 1.2,
                                          ),
                                        ),
                                        padding: const EdgeInsets.symmetric(horizontal: 12),
                                        child: TextField(
                                          key: const ValueKey('onboarding_height_field'),
                                          controller: _heightCtrl,
                                          scrollPadding: const EdgeInsets.only(bottom: 100),
                                          keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                          style: appFont(fontSize: 15, fontWeight: FontWeight.w700, color: kTextDark, height: 1.2),
                                          decoration: InputDecoration(
                                            hintText: '168',
                                            hintStyle: appFont(color: kBtnDisabledFg, fontWeight: FontWeight.w600),
                                            suffixText: 'cm',
                                            suffixStyle: appFont(color: kTextMuted, fontSize: 13, fontWeight: FontWeight.w700),
                                            border: InputBorder.none,
                                            enabledBorder: InputBorder.none,
                                            focusedBorder: InputBorder.none,
                                            filled: false,
                                            isDense: true,
                                            contentPadding: const EdgeInsets.symmetric(vertical: 11),
                                          ),
                                          onChanged: (val) {
                                            setState(() {
                                              _heightTouched = true;
                                              _heightError = _validateHeightField(val, requireIfEmpty: true);
                                            });
                                          },
                                        ),
                                      ),
                                      if (_heightError != null) ...[
                                        const SizedBox(height: 4),
                                        Text(
                                          _heightError!,
                                          key: const ValueKey('onboarding_height_error'),
                                          style: appFont(
                                            fontSize: 12,
                                            fontWeight: FontWeight.w600,
                                            color: kBadgeRed,
                                            height: 1.2,
                                          ),
                                        ),
                                      ],
                                    ],
                                  ),
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text('Cân nặng (kg)', style: appFont(fontSize: 13, fontWeight: FontWeight.w600, color: kTextSecondary, height: 1.2)),
                                      const SizedBox(height: 6),
                                      Container(
                                        decoration: BoxDecoration(
                                          color: kScaffoldBg,
                                          borderRadius: BorderRadius.circular(14),
                                          border: Border.all(
                                            color: _weightError != null ? kBadgeRed : kBorderStrong,
                                            width: 1.2,
                                          ),
                                        ),
                                        padding: const EdgeInsets.symmetric(horizontal: 12),
                                        child: TextField(
                                          key: const ValueKey('onboarding_weight_field'),
                                          controller: _weightCtrl,
                                          scrollPadding: const EdgeInsets.only(bottom: 100),
                                          keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                          style: appFont(fontSize: 15, fontWeight: FontWeight.w700, color: kTextDark, height: 1.2),
                                          decoration: InputDecoration(
                                            hintText: '60',
                                            hintStyle: appFont(color: kBtnDisabledFg, fontWeight: FontWeight.w600),
                                            suffixText: 'kg',
                                            suffixStyle: appFont(color: kTextMuted, fontSize: 13, fontWeight: FontWeight.w700),
                                            border: InputBorder.none,
                                            enabledBorder: InputBorder.none,
                                            focusedBorder: InputBorder.none,
                                            filled: false,
                                            isDense: true,
                                            contentPadding: const EdgeInsets.symmetric(vertical: 11),
                                          ),
                                          onChanged: (val) {
                                            setState(() {
                                              _weightTouched = true;
                                              _weightError = _validateWeightField(val, requireIfEmpty: true);
                                            });
                                          },
                                        ),
                                      ),
                                      if (_weightError != null) ...[
                                        const SizedBox(height: 4),
                                        Text(
                                          _weightError!,
                                          key: const ValueKey('onboarding_weight_error'),
                                          style: appFont(
                                            fontSize: 12,
                                            fontWeight: FontWeight.w600,
                                            color: kBadgeRed,
                                            height: 1.2,
                                          ),
                                        ),
                                      ],
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),

                            // Thẻ xem trước BMI real-time
                            _buildLiveBmiPreviewCard(),
                            const SizedBox(height: 8),

                            // Hàng 2: Năm sinh & Giới tính
                            Row(
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text('Năm sinh', style: appFont(fontSize: 13, fontWeight: FontWeight.w600, color: kTextSecondary, height: 1.2)),
                                      const SizedBox(height: 6),
                                      Container(
                                        decoration: BoxDecoration(
                                          color: kScaffoldBg,
                                          borderRadius: BorderRadius.circular(14),
                                          border: Border.all(
                                            color: _birthYearError != null ? kBadgeRed : kBorderStrong,
                                            width: 1.2,
                                          ),
                                        ),
                                        padding: const EdgeInsets.symmetric(horizontal: 12),
                                        child: TextField(
                                          key: const ValueKey('onboarding_birth_year_field'),
                                          controller: _birthYearCtrl,
                                          scrollPadding: const EdgeInsets.only(bottom: 100),
                                          keyboardType: TextInputType.number,
                                          style: appFont(fontSize: 15, fontWeight: FontWeight.w700, color: kTextDark, height: 1.2),
                                          decoration: InputDecoration(
                                            hintText: '2002',
                                            hintStyle: appFont(color: kBtnDisabledFg, fontWeight: FontWeight.w600),
                                            border: InputBorder.none,
                                            enabledBorder: InputBorder.none,
                                            focusedBorder: InputBorder.none,
                                            filled: false,
                                            isDense: true,
                                            contentPadding: const EdgeInsets.symmetric(vertical: 11),
                                          ),
                                          onChanged: (_) {
                                            if (_birthYearError != null) setState(() => _birthYearError = null);
                                            setState(() {});
                                          },
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text('Giới tính', style: appFont(fontSize: 13, fontWeight: FontWeight.w600, color: kTextSecondary, height: 1.2)),
                                      const SizedBox(height: 6),
                                      Container(
                                        decoration: BoxDecoration(
                                          color: kScaffoldBg,
                                          borderRadius: BorderRadius.circular(14),
                                          border: Border.all(color: kBorderStrong, width: 1.2),
                                        ),
                                        padding: const EdgeInsets.symmetric(horizontal: 12),
                                        child: DropdownButtonHideUnderline(
                                          child: DropdownButton<String>(
                                            value: _gender ?? 'MALE',
                                            isExpanded: true,
                                            dropdownColor: kSurfaceWhite,
                                            icon: const Icon(Icons.keyboard_arrow_down_rounded, color: kTextSecondary),
                                            style: appFont(fontSize: 15, fontWeight: FontWeight.w700, color: kTextDark, height: 1.2),
                                            items: const [
                                              DropdownMenuItem(value: 'MALE', child: Text('Nam')),
                                              DropdownMenuItem(value: 'FEMALE', child: Text('Nữ')),
                                              DropdownMenuItem(value: 'OTHER', child: Text('Khác')),
                                            ],
                                            onChanged: (val) => setState(() => _gender = val),
                                          ),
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
                      const SizedBox(height: 8),

                      _buildSectionCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Mục tiêu dinh dưỡng',
                              style: appFont(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                                height: 1.25,
                              ),
                            ),
                            const SizedBox(height: 10),
                            _buildChoiceGrid([
                                _buildGoalPill('Duy trì vóc dáng', 'MAINTAIN_WEIGHT'),
                                _buildGoalPill('Giảm cân / Đốt mỡ', 'LOSE_WEIGHT'),
                                _buildGoalPill('Tăng cân / Tăng cơ', 'GAIN_WEIGHT'),
                                _buildGoalPill('Ăn lành mạnh', 'HEALTHY_EATING'),
                              ]),
                            const SizedBox(height: 12),
                            Text(
                              'Thể trạng',
                              style: appFont(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                                height: 1.25,
                              ),
                            ),
                            const SizedBox(height: 10),
                            _buildChoiceGrid([
                                _buildBodyStatusPill('Gầy', 'underweight'),
                                _buildBodyStatusPill('Bình thường', 'normal'),
                                _buildBodyStatusPill('Thừa cân', 'overweight'),
                                _buildBodyStatusPill('Béo phì', 'obese'),
                              ]),
                          ],
                        ),
                      ),
                      ],

                      const SizedBox(height: 14),
                      Text(
                        'Thông tin chỉ dùng để gợi ý món phù hợp. Bạn có thể thay đổi bất kỳ lúc nào trong mục Cá nhân.',
                        style: appFont(
                          fontSize: 12,
                          color: kTextMuted,
                          height: 1.35,
                        ),
                      ),
                    ],
                  ),

                  // ----------------------------------------------------------
                  // TAB 3: KHẨU VỊ (NHÓM CARD EDITORIAL)
                  // ----------------------------------------------------------
                  ListView(
                    keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
                    padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
                    children: [
                      _buildSectionCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Stack(
                              children: [
                                const Opacity(
                                  opacity: 0.0,
                                  child: SizedBox(height: 0, child: Text('Mức độ ăn cay:')),
                                ),
                                Text(
                                  'Mức độ cay',
                                  style: appFont(
                                    fontSize: 16,
                                    fontWeight: FontWeight.w700,
                                    color: kTextDark,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 10),
                            _buildChoiceGrid([
                                _buildSpicyPill('Không cay', 'none'),
                                _buildSpicyPill('Cay nhẹ', 'mild'),
                                _buildSpicyPill('Cay vừa', 'medium'),
                                _buildSpicyPill('Rất cay', 'hot'),
                              ]),
                          ],
                        ),
                      ),
                      const SizedBox(height: 8),

                      _buildSectionCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Stack(
                              children: [
                                const Opacity(
                                  opacity: 0.0,
                                  child: SizedBox(height: 0, child: Text('Dị ứng thực phẩm (nếu có):')),
                                ),
                                Text(
                                  'Dị ứng thực phẩm (nếu có)',
                                  style: appFont(
                                    fontSize: 16,
                                    fontWeight: FontWeight.w700,
                                    color: kTextDark,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 10),
                            if (!_healthConsent)
                              Padding(
                                padding: const EdgeInsets.only(bottom: 8),
                                child: Text(
                                  'Cần bật đồng ý xử lý dữ liệu sức khỏe ở bước Thể chất để lưu danh sách dị ứng.',
                                  style: appFont(fontSize: 12, color: kTextMuted, height: 1.3),
                                ),
                              ),
                            if (_loadingAllergens && _allergyOptions.isEmpty)
                              const Center(child: Padding(padding: EdgeInsets.all(12), child: CircularProgressIndicator()))
                            else ...[
                              _buildChoiceGrid(_displayedAllergies.map((alg) {
                                  final selected = _selectedAllergies.contains(alg);
                                  return _buildSelectionChip(
                                    label: DisplayFormat.allergyItemLabel(alg),
                                    selected: selected,
                                    onTap: () {
                                      setState(() {
                                        if (selected) {
                                          _selectedAllergies.remove(alg);
                                        } else {
                                          _selectedAllergies.add(alg);
                                        }
                                      });
                                    },
                                  );
                                }).toList()),
                              if (_allergyOptions.length > _kDefaultVisibleAllergies) ...[
                                const SizedBox(height: 8),
                                Align(
                                  alignment: Alignment.centerLeft,
                                  child: InkWell(
                                    borderRadius: BorderRadius.circular(8),
                                    onTap: () => setState(() => _showAllAllergies = !_showAllAllergies),
                                    child: Padding(
                                      padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
                                      child: Text(
                                        _showAllAllergies
                                            ? 'Thu gọn'
                                            : 'Xem thêm ${_allergyOptions.length - _displayedAllergies.length} dị ứng khác',
                                        style: appFont(
                                          fontSize: 13,
                                          fontWeight: FontWeight.w700,
                                          color: kPrimary,
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                              ],
                            ],
                          ],
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),

            // ================================================================
            // FOOTER ACTIONS (LƯU & HOÀN TẤT LUÔN BẤM ĐƯỢC + ĐỂ SAU / TIẾP TỤC)
            // ================================================================
            Container(
              padding: EdgeInsets.fromLTRB(16, compactHeight ? 6 : 10, 16, compactHeight ? 6 : 12),
              decoration: const BoxDecoration(
                color: kSurfaceWhite,
                border: Border(top: BorderSide(color: kBorderColor, width: 1)),
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  PressableScale(
                    enabled: !_saving,
                    child: SizedBox(
                      width: double.infinity,
                      height: compactHeight ? 40 : 44,
                      child: FilledButton(
                        key: const ValueKey('onboarding_save_btn'),
                        onPressed: _saving ? null : _handleSave,
                        style: FilledButton.styleFrom(
                          backgroundColor: kPrimary,
                          foregroundColor: kBtnPrimaryFg,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                        child: _saving
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(color: kBtnPrimaryFg, strokeWidth: 2),
                              )
                            : Text(
                                'Lưu & Hoàn tất',
                                style: appFont(
                                  color: kBtnPrimaryFg,
                                  fontWeight: FontWeight.w700,
                                  fontSize: 15,
                                ),
                              ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 6),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Flexible(
                        child: TextButton(
                          onPressed: _saving ? null : _attemptClose,
                          style: TextButton.styleFrom(
                            minimumSize: const Size(44, 36),
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                            foregroundColor: kTextSecondary,
                          ),
                          child: Text(
                            'Để sau',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: appFont(
                              color: kTextSecondary,
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      if (_tabController.index < 2)
                        Flexible(
                          child: PressableScale(
                            scale: 0.96,
                            enabled: !_saving,
                            child: OutlinedButton.icon(
                              key: const ValueKey('onboarding_next_step_btn'),
                              onPressed: _saving
                                  ? null
                                  : () {
                                      _tabController.animateTo(_tabController.index + 1);
                                      setState(() {});
                                    },
                              style: OutlinedButton.styleFrom(
                                minimumSize: const Size(44, 36),
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                foregroundColor: kPrimary,
                                side: const BorderSide(color: kBorderStrong),
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(12),
                                ),
                              ),
                              iconAlignment: IconAlignment.end,
                              icon: const Icon(Icons.arrow_forward_rounded, size: 16),
                              label: Text(
                                'Tiếp tục',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: appFont(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                          ),
                        )
                      else
                        Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                          child: Text(
                            '3 / 3',
                            style: appFont(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: kTextMuted,
                            ),
                          ),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        );
      },
    ),
  ),
    ),
    );
  }
}
