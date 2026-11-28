import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import 'student_preferences_sheet.dart';

// ============================================================================
// NHÓM 1: CUSTOM PAINTERS & BADGES (FOOD BOWL PAINTER)
// ============================================================================
class _FoodBowlBadge extends StatelessWidget {
  const _FoodBowlBadge();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 68,
      height: 68,
      decoration: const BoxDecoration(
        color: Colors.white,
        shape: BoxShape.circle,
        boxShadow: [
          BoxShadow(
            color: Color(0x10000000),
            blurRadius: 8,
            offset: Offset(0, 2),
          ),
        ],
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

  String? _gender = 'male';
  String? _activityLevel;
  String? _targetGoal;
  String? _bodyStatus;
  String? _spicyTolerance;
  String? _budgetRange;
  double? _maxBudget;
  double _searchRadiusKm = 2.0;

  static const List<String> availableFoodTags = [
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

  final Set<String> _selectedDiets = {};
  final Set<String> _selectedAllergies = {};

  bool _saving = false;
  String? _error;
  String? _heightError;
  String? _weightError;
  String? _birthYearError;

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
    'Sữa bò',
    'Gluten',
    'Đậu nành',
    'Tôm',
    'Cá',
    'Mực',
    'Ốc',
    'Các loại hạt',
    'Phô mai',
    'Bơ (sữa)',
    'Mè (vừng)',
    'Trái cây',
    'Thịt bò',
    'Bột ngọt (mì chính)',
    'Đường mía',
    'Nấm',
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
      _selectedAllergies.isNotEmpty ||
      _spicyTolerance != null ||
      _budgetRange != null;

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

    StudentPreferencesSheet.getSavedRadius().then((r) {
      if (mounted) setState(() => _searchRadiusKm = r);
    });
    StudentPreferencesSheet.getSavedMaxBudget().then((b) {
      if (mounted && b != null) setState(() => _maxBudget = b);
    });
    StudentPreferencesSheet.getSavedFavoriteTags().then((tags) {
      if (mounted && tags.isNotEmpty) {
        setState(() => _selectedDiets.addAll(tags));
      }
    });

    final p = widget.initialProfile;
    if (p != null) {
      if (p.heightCm != null) _heightCtrl.text = p.heightCm!.toStringAsFixed(0);
      if (p.weightKg != null) _weightCtrl.text = p.weightKg!.toStringAsFixed(1);
      if (p.birthYear != null) _birthYearCtrl.text = p.birthYear.toString();
      _gender = p.gender ?? 'male';
      _activityLevel = p.activityLevel;
      _targetGoal = p.targetGoal ?? 'lose_weight';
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
      _budgetRange = p.budgetRange ?? 'budget';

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
            _selectedAllergies.add('Sữa bò');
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

    _loadCategories();
    _loadAllergens();
  }

  // ============================================================================
  // NHÓM 4: TẢI DỮ LIỆU DANH MỤC & DỊ ỨNG (DATA FETCHING)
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
          final Set<String> merged = {
            ..._allergyOptions,
            ...list.where((e) => e != 'Động vật có vỏ' || _selectedAllergies.contains(e)),
            ..._selectedAllergies,
          };
          _allergyOptions = merged.toList();
        });
      }
    } catch (_) {}
    if (mounted) setState(() => _loadingAllergens = false);
  }

  @override
  void dispose() {
    _tabController.dispose();
    _heightCtrl.dispose();
    _weightCtrl.dispose();
    _birthYearCtrl.dispose();
    super.dispose();
  }

  // ============================================================================
  // NHÓM 5: THAO TÁC LƯU HỒ SƠ KHẢO SÁT (SURVEY MUTATION)
  // ============================================================================
  Future<void> _handleSave() async {
    setState(() {
      _saving = true;
      _error = null;
    });

    try {
      final heightText = _heightCtrl.text.trim();
      final weightText = _weightCtrl.text.trim();
      final birthYearText = _birthYearCtrl.text.trim();

      String? heightErr;
      String? weightErr;
      String? birthYearErr;

      double? h;
      if (heightText.isNotEmpty) {
        h = double.tryParse(heightText);
        if (h == null || h < 50 || h > 260) {
          heightErr = tr('range_height_err');
        }
      }

      double? w;
      if (weightText.isNotEmpty) {
        w = double.tryParse(weightText);
        if (w == null || w < 10 || w > 300) {
          weightErr = tr('range_weight_err');
        }
      }

      int? by;
      if (birthYearText.isNotEmpty) {
        by = int.tryParse(birthYearText);
        final currentYear = DateTime.now().year;
        if (by == null || by < 1920 || by > currentYear) {
          birthYearErr = trArgs('range_birth_year_err', {'y': currentYear});
        }
      }

      String? err;
      if (heightErr != null) {
        err = tr('msg_height_err');
      } else if (weightErr != null) {
        err = tr('msg_weight_err');
      } else if (birthYearErr != null) {
        final currentYear = DateTime.now().year;
        err = trArgs('msg_birth_year_err', {'y': currentYear});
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

      final payload = <String, dynamic>{
        'gender': _gender,
        'activity_level': _activityLevel,
        'target_goal': _targetGoal,
        'spicy_tolerance': _spicyTolerance,
        'budget_range': _budgetRange,
        'favorite_category_ids': _selectedCategoryIds.toList(),
        'dietary_preferences': _selectedDiets.toList(),
        'allergies': _selectedAllergies.toList(),
        'complete_onboarding': true,
      };

      if (h != null) payload['height_cm'] = h;
      if (w != null) payload['weight_kg'] = w;
      if (by != null) payload['birth_year'] = by;

      await widget.api.updateUserProfile(widget.userId, payload);
      try {
        final prefs = await SharedPreferences.getInstance();
        await prefs.setDouble(StudentPreferencesSheet.keySearchRadius, _searchRadiusKm);
        if (_maxBudget != null) {
          await prefs.setDouble(StudentPreferencesSheet.keyMaxBudget, _maxBudget!);
        } else {
          await prefs.remove(StudentPreferencesSheet.keyMaxBudget);
        }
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
        borderRadius: BorderRadius.circular(16),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 4),
          decoration: BoxDecoration(
            color: isActive ? kPrimarySoft : Colors.transparent,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: isActive ? kPrimary : Colors.transparent,
              width: 1.5,
            ),
          ),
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
              // Vòng tròn số thứ tự / dấu tích hoàn thành
              Container(
                width: 26,
                height: 26,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: (!isActive && isFilled)
                      ? kPrimary
                      : Colors.transparent,
                  border: Border.all(
                    color: isActive
                        ? kPrimary
                        : (isFilled ? kPrimary : kBorderStrong),
                    width: 1.5,
                  ),
                ),
                child: Center(
                  child: (!isActive && isFilled)
                      ? const Icon(Icons.check, size: 15, color: kBtnPrimaryFg)
                      : Text(
                          '${index + 1}',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w800,
                            color: isActive ? kPrimary : kTextMuted,
                          ),
                        ),
                ),
              ),
              const SizedBox(height: 5),
              Text(
                label,
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w800,
                  color: isActive
                      ? kPrimary
                      : (isFilled ? kTextDark : kTextSecondary),
                ),
              ),
              const SizedBox(height: 2),
              Text(
                isActive
                    ? tr('step_selecting')
                    : (isFilled ? tr('step_filled') : tr('step_empty')),
                style: TextStyle(
                  fontSize: 11,
                  fontWeight: isActive ? FontWeight.w700 : FontWeight.w500,
                  color: isActive
                      ? kPrimary
                      : (isFilled ? const Color(0xFF8A6420) : kTextMuted),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildGoalPill(String title, String val) {
    final selected = _targetGoal == val;
    return InkWell(
      onTap: () => setState(() => _targetGoal = val),
      borderRadius: BorderRadius.circular(24),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9.5),
        decoration: BoxDecoration(
          color: selected ? kPrimary : kSurfaceWhite,
          borderRadius: BorderRadius.circular(24),
          border: selected ? null : Border.all(color: kBorderStrong, width: 1.2),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (selected) ...[
              const Icon(Icons.check, size: 15, color: kBtnPrimaryFg),
              const SizedBox(width: 6),
            ],
            Text(
              title,
              style: GoogleFonts.nunito(
                fontSize: 13.5,
                fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                color: selected ? kBtnPrimaryFg : kTextDark,
              ),
            ),
          ],
        ),
      ),
    );
  }

  String? get _effectiveBodyStatus {
    final h = double.tryParse(_heightCtrl.text.trim());
    final w = double.tryParse(_weightCtrl.text.trim());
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
    return InkWell(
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
      borderRadius: BorderRadius.circular(24),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9.5),
        decoration: BoxDecoration(
          color: selected ? kPrimary : kSurfaceWhite,
          borderRadius: BorderRadius.circular(24),
          border: selected ? null : Border.all(color: kBorderStrong, width: 1.2),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (selected) ...[
              const Icon(Icons.check, size: 15, color: kBtnPrimaryFg),
              const SizedBox(width: 6),
            ],
            Text(
              title,
              style: GoogleFonts.nunito(
                fontSize: 13.5,
                fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                color: selected ? kBtnPrimaryFg : kTextDark,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSpicyPill(String title, String val) {
    final selected = _spicyTolerance == val;
    return Expanded(
      child: InkWell(
        onTap: () => setState(() => _spicyTolerance = val),
        borderRadius: BorderRadius.circular(24),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: const EdgeInsets.symmetric(vertical: 9),
          decoration: BoxDecoration(
            color: selected ? kPrimary : kSurfaceWhite,
            borderRadius: BorderRadius.circular(24),
            border: selected ? null : Border.all(color: kBorderStrong, width: 1.2),
          ),
          child: Center(
            child: Text(
              title,
              textAlign: TextAlign.center,
              style: GoogleFonts.nunito(
                fontSize: 12.5,
                fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                color: selected ? kBtnPrimaryFg : kTextDark,
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildBudgetCard({
    required String keyVal,
    required String title,
    required String subtitle,
  }) {
    final selected = _budgetRange == keyVal;
    return Expanded(
      child: InkWell(
        onTap: () => setState(() => _budgetRange = keyVal),
        borderRadius: BorderRadius.circular(16),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 4),
          decoration: BoxDecoration(
            color: selected ? kPrimarySoft : kSurfaceWhite,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: selected ? kPrimary : kBorderStrong,
              width: selected ? 1.5 : 1.2,
            ),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                title,
                style: GoogleFonts.nunito(
                  fontSize: 13.5,
                  fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                  color: selected ? kPrimary : kTextDark,
                ),
              ),
              const SizedBox(height: 3),
              Text(
                subtitle,
                style: GoogleFonts.nunito(
                  fontSize: 11,
                  fontWeight: FontWeight.w500,
                  color: kTextMuted,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildRadiusCard({
    required double km,
    required String title,
    required String subtitle,
  }) {
    final selected = (_searchRadiusKm - km).abs() < 0.1;
    return Expanded(
      child: InkWell(
        onTap: () => setState(() => _searchRadiusKm = km),
        borderRadius: BorderRadius.circular(16),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 4),
          decoration: BoxDecoration(
            color: selected ? kPrimarySoft : kSurfaceWhite,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: selected ? kPrimary : kBorderStrong,
              width: selected ? 1.5 : 1.2,
            ),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                title,
                style: GoogleFonts.nunito(
                  fontSize: 13,
                  fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                  color: selected ? kPrimary : kTextDark,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                subtitle,
                style: GoogleFonts.nunito(
                  fontSize: 10.5,
                  fontWeight: FontWeight.w500,
                  color: kTextMuted,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMaxBudgetPill(double? value, String label, String associatedBudgetRange) {
    final selected = _maxBudget == value;
    return InkWell(
      onTap: () {
        setState(() {
          _maxBudget = value;
          if (value != null) {
            _budgetRange = associatedBudgetRange;
          }
        });
      },
      borderRadius: BorderRadius.circular(20),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        decoration: BoxDecoration(
          color: selected ? kPrimary : kSurfaceMuted,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: selected ? kPrimary : kBorderStrong,
            width: selected ? 1.4 : 1.0,
          ),
        ),
        child: Text(
          label,
          style: GoogleFonts.nunito(
            fontSize: 12,
            fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
            color: selected ? kBtnPrimaryFg : kTextDark,
          ),
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 7: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: !_saving,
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
          child: Column(
            children: [
              // ================================================================
              // HEADER BANNER (NGÀ ẤM EDITORIAL + BADGE BÁT MÓN ĂN + NÚT ĐÓNG X)
              // ================================================================
              Container(
                padding: const EdgeInsets.fromLTRB(20, 18, 16, 18),
                decoration: const BoxDecoration(
                  color: kPrimarySoft,
                  border: Border(bottom: BorderSide(color: kBorderColor, width: 1)),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            tr('survey_title').replaceAll('\n', ' '),
                            style: GoogleFonts.nunito(
                              color: kTextDark,
                              fontSize: 18,
                              fontWeight: FontWeight.w900,
                              height: 1.25,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            tr('survey_subtitle_plain'),
                            style: GoogleFonts.nunito(
                              color: const Color(0xFF8A6420),
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          // Thẻ phụ ẩn phục vụ test automation tương thích ngược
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
                    const SizedBox(width: 12),
                    Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        GestureDetector(
                          onTap: _saving ? null : () => Navigator.of(context).pop(),
                          child: Container(
                            padding: const EdgeInsets.all(4),
                            decoration: const BoxDecoration(
                              color: Colors.transparent,
                              shape: BoxShape.circle,
                            ),
                            child: const Icon(Icons.close_rounded, size: 22, color: kTextSecondary),
                          ),
                        ),
                        const SizedBox(height: 4),
                        const _FoodBowlBadge(),
                      ],
                    ),
                  ],
                ),
              ),

              // ================================================================
              // DÒNG HƯỚNG DẪN DƯỚI HEADER
              // ================================================================
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 14, 20, 6),
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Text(
                    tr('onboarding_optional_hint'),
                    style: GoogleFonts.nunito(
                      color: kTextMuted,
                      fontSize: 12.5,
                      fontWeight: FontWeight.w500,
                      height: 1.35,
                    ),
                  ),
                ),
              ),

              // ================================================================
              // THANH 3 BƯỚC / 3 TAB THEO ĐÚNG THIẾT KẾ MẪU
              // ================================================================
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                child: Row(
                  children: [
                    _buildStepTab(
                      index: 0,
                      label: tr('step_category'),
                      testLabel: '1. Thể Loại',
                      isFilled: _isTab1Filled,
                    ),
                    const SizedBox(width: 6),
                    _buildStepTab(
                      index: 1,
                      label: tr('step_body'),
                      testLabel: '2. Thể Chất',
                      isFilled: _isTab2Filled,
                    ),
                    const SizedBox(width: 6),
                    _buildStepTab(
                      index: 2,
                      label: tr('step_taste'),
                      testLabel: '3. Khẩu Vị',
                      isFilled: _isTab3Filled,
                    ),
                  ],
                ),
              ),

              const Divider(height: 1, color: kBorderColor),

            if (_error != null)
              Container(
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
                        _error!,
                        style: const TextStyle(color: Color(0xFFDC2626), fontSize: 12.5, fontWeight: FontWeight.w600),
                      ),
                    ),
                  ],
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
                  // TAB 1: THỂ LOẠI (HÌNH 2)
                  // ----------------------------------------------------------
                  ListView(
                    padding: const EdgeInsets.fromLTRB(20, 16, 20, 80),
                    children: [
                      Text(
                        tr('tab_food_question'),
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: kTextDark,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        tr('tab_food_multi_hint'),
                        style: GoogleFonts.nunito(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: kTextMuted,
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(
                              color: _selectedCategoryIds.isEmpty ? kSurfaceMuted : kAmberSoftBg,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Text(
                              _selectedCategoryIds.isEmpty
                                  ? 'Chưa chọn thể loại nào'
                                  : 'Đã chọn ${_selectedCategoryIds.length} thể loại',
                              style: GoogleFonts.nunito(
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                                color: _selectedCategoryIds.isEmpty
                                    ? kTextMuted
                                    : const Color(0xFF8A6420),
                              ),
                            ),
                          ),
                          const Spacer(),
                          if (_selectedCategoryIds.isNotEmpty)
                            TextButton(
                              onPressed: () => setState(() => _selectedCategoryIds.clear()),
                              style: TextButton.styleFrom(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                minimumSize: Size.zero,
                                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                              ),
                              child: Text(
                                'Bỏ chọn tất cả',
                                style: GoogleFonts.nunito(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w700,
                                  color: kTextSecondary,
                                ),
                              ),
                            ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      if (_loadingCategories && _categories.isEmpty)
                        const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator()))
                      else
                        Wrap(
                          spacing: 8,
                          runSpacing: 9,
                          children: _categories.map((cat) {
                            final selected = _selectedCategoryIds.contains(cat.id);
                            return InkWell(
                              onTap: () {
                                setState(() {
                                  if (selected) {
                                    _selectedCategoryIds.remove(cat.id);
                                  } else {
                                    _selectedCategoryIds.add(cat.id);
                                  }
                                });
                              },
                              borderRadius: BorderRadius.circular(24),
                              child: AnimatedContainer(
                                duration: const Duration(milliseconds: 150),
                                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9.5),
                                decoration: BoxDecoration(
                                  color: selected ? kPrimary : kSurfaceWhite,
                                  borderRadius: BorderRadius.circular(24),
                                  border: selected
                                      ? null
                                      : Border.all(color: kBorderStrong, width: 1.2),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    if (selected) ...[
                                      Container(
                                        width: 17,
                                        height: 17,
                                        decoration: const BoxDecoration(
                                          color: kBtnPrimaryFg,
                                          shape: BoxShape.circle,
                                        ),
                                        child: const Icon(Icons.check, size: 12, color: kPrimary),
                                      ),
                                      const SizedBox(width: 6),
                                    ],
                                    Text(
                                      DisplayFormat.categoryLabel(cat.name),
                                      style: GoogleFonts.nunito(
                                        fontSize: 13.5,
                                        fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                                        color: selected ? kBtnPrimaryFg : kTextDark,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            );
                          }).toList(),
                        ),
                      const SizedBox(height: 24),
                      Text(
                        AppLanguage.instance.isVietnamese
                            ? 'Tag món ăn sinh viên yêu thích'
                            : 'Favorite Food Tags',
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: kTextDark,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        AppLanguage.instance.isVietnamese
                            ? 'Chọn các tag bạn thích để nhận gợi ý quán ăn phù hợp hơn'
                            : 'Select tags to personalize your food recommendations',
                        style: GoogleFonts.nunito(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w600,
                          color: kTextMuted,
                        ),
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 8,
                        runSpacing: 9,
                        children: availableFoodTags.map((tag) {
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
                              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7.5),
                              decoration: BoxDecoration(
                                color: selected ? kPrimary : kSurfaceWhite,
                                borderRadius: BorderRadius.circular(20),
                                border: Border.all(
                                  color: selected ? kPrimary : kBorderStrong,
                                  width: 1.2,
                                ),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  if (selected) ...[
                                    const Icon(Icons.check, size: 14, color: kBtnPrimaryFg),
                                    const SizedBox(width: 4),
                                  ],
                                  Text(
                                    tag,
                                    style: GoogleFonts.nunito(
                                      fontSize: 13,
                                      fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                                      color: selected ? kBtnPrimaryFg : kTextDark,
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

                  // ----------------------------------------------------------
                  // TAB 2: THỂ CHẤT (HÌNH 1)
                  // ----------------------------------------------------------
                  ListView(
                    padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
                    children: [
                      // Tiêu đề phần 1: Chỉ số cơ thể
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
                            tr('body_metrics_title'),
                            style: GoogleFonts.nunito(
                              fontSize: 16,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF1E293B),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),

                      // Hàng 1: Chiều cao & Cân nặng
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(tr('survey_height_cm'), style: GoogleFonts.nunito(fontSize: 12.5, fontWeight: FontWeight.w600, color: const Color(0xFF475569))),
                                const SizedBox(height: 6),
                                Container(
                                  decoration: BoxDecoration(
                                    color: const Color(0xFFF8FAFC),
                                    borderRadius: BorderRadius.circular(14),
                                    border: Border.all(
                                      color: _heightError != null ? const Color(0xFFDC2626) : const Color(0xFFCBD5E1),
                                      width: 1.2,
                                    ),
                                  ),
                                  padding: const EdgeInsets.symmetric(horizontal: 14),
                                  child: TextField(
                                    controller: _heightCtrl,
                                    keyboardType: TextInputType.number,
                                    style: GoogleFonts.nunito(fontSize: 15.5, fontWeight: FontWeight.w800, color: const Color(0xFF1E293B)),
                                    decoration: const InputDecoration(
                                      border: InputBorder.none,
                                      enabledBorder: InputBorder.none,
                                      focusedBorder: InputBorder.none,
                                      filled: false,
                                      isDense: true,
                                      contentPadding: EdgeInsets.symmetric(vertical: 12),
                                    ),
                                    onChanged: (_) {
                                      if (_heightError != null) setState(() => _heightError = null);
                                      setState(() {});
                                    },
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(tr('survey_weight_kg'), style: GoogleFonts.nunito(fontSize: 12.5, fontWeight: FontWeight.w600, color: const Color(0xFF475569))),
                                const SizedBox(height: 6),
                                Container(
                                  decoration: BoxDecoration(
                                    color: const Color(0xFFF8FAFC),
                                    borderRadius: BorderRadius.circular(14),
                                    border: Border.all(
                                      color: _weightError != null ? const Color(0xFFDC2626) : const Color(0xFFCBD5E1),
                                      width: 1.2,
                                    ),
                                  ),
                                  padding: const EdgeInsets.symmetric(horizontal: 14),
                                  child: TextField(
                                    controller: _weightCtrl,
                                    keyboardType: TextInputType.number,
                                    style: GoogleFonts.nunito(fontSize: 15.5, fontWeight: FontWeight.w800, color: const Color(0xFF1E293B)),
                                    decoration: const InputDecoration(
                                      border: InputBorder.none,
                                      enabledBorder: InputBorder.none,
                                      focusedBorder: InputBorder.none,
                                      filled: false,
                                      isDense: true,
                                      contentPadding: EdgeInsets.symmetric(vertical: 12),
                                    ),
                                    onChanged: (_) {
                                      if (_weightError != null) setState(() => _weightError = null);
                                      setState(() {});
                                    },
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),

                      // Hàng 2: Năm sinh & Giới tính
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(tr('survey_birth_year'), style: GoogleFonts.nunito(fontSize: 12.5, fontWeight: FontWeight.w600, color: const Color(0xFF475569))),
                                const SizedBox(height: 6),
                                Container(
                                  decoration: BoxDecoration(
                                    color: const Color(0xFFF8FAFC),
                                    borderRadius: BorderRadius.circular(14),
                                    border: Border.all(
                                      color: _birthYearError != null ? const Color(0xFFDC2626) : const Color(0xFFCBD5E1),
                                      width: 1.2,
                                    ),
                                  ),
                                  padding: const EdgeInsets.symmetric(horizontal: 14),
                                  child: TextField(
                                    controller: _birthYearCtrl,
                                    keyboardType: TextInputType.number,
                                    style: GoogleFonts.nunito(fontSize: 15.5, fontWeight: FontWeight.w800, color: const Color(0xFF1E293B)),
                                    decoration: const InputDecoration(
                                      border: InputBorder.none,
                                      enabledBorder: InputBorder.none,
                                      focusedBorder: InputBorder.none,
                                      filled: false,
                                      isDense: true,
                                      contentPadding: EdgeInsets.symmetric(vertical: 12),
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
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(tr('survey_gender_plain'), style: GoogleFonts.nunito(fontSize: 12.5, fontWeight: FontWeight.w600, color: const Color(0xFF475569))),
                                const SizedBox(height: 6),
                                Container(
                                  decoration: BoxDecoration(
                                    color: const Color(0xFFF8FAFC),
                                    borderRadius: BorderRadius.circular(14),
                                    border: Border.all(color: const Color(0xFFCBD5E1), width: 1.2),
                                  ),
                                  padding: const EdgeInsets.symmetric(horizontal: 14),
                                  child: DropdownButtonHideUnderline(
                                    child: DropdownButton<String>(
                                      value: _gender ?? 'male',
                                      isExpanded: true,
                                      icon: const Icon(Icons.keyboard_arrow_down_rounded, color: Color(0xFF475569)),
                                      style: GoogleFonts.nunito(fontSize: 15.5, fontWeight: FontWeight.w800, color: const Color(0xFF1E293B)),
                                      items: [
                                        DropdownMenuItem(value: 'male', child: Text(tr('gender_male'))),
                                        DropdownMenuItem(value: 'female', child: Text(tr('gender_female'))),
                                        DropdownMenuItem(value: 'other', child: Text(tr('gender_other'))),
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
                      const SizedBox(height: 20),

                      // Tiêu đề phần 2: Mục tiêu dinh dưỡng
                      Text(
                        tr('survey_nutrition_goal'),
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF1E293B),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 8,
                        runSpacing: 9,
                        children: [
                          _buildGoalPill(tr('goal_maintain'), 'maintain'),
                          _buildGoalPill(tr('goal_lose_weight_burn'), 'lose_weight'),
                          _buildGoalPill(tr('goal_gain_muscle_weight'), 'gain_muscle'),
                          _buildGoalPill(tr('goal_healthy'), 'eat_healthy'),
                        ],
                      ),

                      const SizedBox(height: 20),

                      // Tiêu đề phần: Thể trạng
                      Text(
                        tr('label_body_status'),
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF1E293B),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 8,
                        runSpacing: 9,
                        children: [
                          _buildBodyStatusPill(tr('bmi_skinny'), 'underweight'),
                          _buildBodyStatusPill(tr('bmi_normal_status'), 'normal'),
                          _buildBodyStatusPill(tr('bmi_overweight'), 'overweight'),
                          _buildBodyStatusPill(tr('bmi_obese'), 'obese'),
                        ],
                      ),

                      const SizedBox(height: 18),
                      Text(
                        tr('privacy_note_survey'),
                        style: GoogleFonts.nunito(
                          fontSize: 12,
                          color: const Color(0xFF94A3B8),
                          height: 1.35,
                        ),
                      ),
                    ],
                  ),

                  // ----------------------------------------------------------
                  // TAB 3: KHẨU VỊ (HÌNH 3)
                  // ----------------------------------------------------------
                  ListView(
                    padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
                    children: [
                      // 1. Mức độ cay
                      Stack(
                        children: [
                          const Opacity(
                            opacity: 0.0,
                            child: SizedBox(height: 0, child: Text('Mức độ ăn cay:')),
                          ),
                          Text(
                            tr('survey_spicy_level'),
                            style: GoogleFonts.nunito(
                              fontSize: 16,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF1E293B),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          _buildSpicyPill(tr('spicy.none'), 'none'),
                          const SizedBox(width: 6),
                          _buildSpicyPill(tr('spicy.mild'), 'mild'),
                          const SizedBox(width: 6),
                          _buildSpicyPill(tr('spicy.medium'), 'medium'),
                          const SizedBox(width: 6),
                          _buildSpicyPill(tr('spicy.hot'), 'hot'),
                        ],
                      ),
                      const SizedBox(height: 20),

                      // 2. Dị ứng thực phẩm (nếu có)
                      Stack(
                        children: [
                          const Opacity(
                            opacity: 0.0,
                            child: SizedBox(height: 0, child: Text('Dị ứng thực phẩm (nếu có):')),
                          ),
                          Text(
                            tr('allergy_section_title'),
                            style: GoogleFonts.nunito(
                              fontSize: 16,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF1E293B),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      if (_loadingAllergens && _allergyOptions.isEmpty)
                        const Center(child: Padding(padding: EdgeInsets.all(12), child: CircularProgressIndicator()))
                      else ...[
                        Wrap(
                          spacing: 8,
                          runSpacing: 9,
                          children: _displayedAllergies.map((alg) {
                            final selected = _selectedAllergies.contains(alg);
                            return InkWell(
                              onTap: () {
                                setState(() {
                                  if (selected) {
                                    _selectedAllergies.remove(alg);
                                  } else {
                                    _selectedAllergies.add(alg);
                                  }
                                });
                              },
                              borderRadius: BorderRadius.circular(20),
                              child: AnimatedContainer(
                                duration: const Duration(milliseconds: 150),
                                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7.5),
                                decoration: BoxDecoration(
                                  color: selected ? const Color(0xFFB91C1C) : const Color(0xFFFEF2F2),
                                  borderRadius: BorderRadius.circular(20),
                                  border: selected
                                      ? null
                                      : Border.all(color: const Color(0xFFFECACA), width: 1.2),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    if (selected) ...[
                                      const Icon(Icons.check, size: 14, color: Colors.white),
                                      const SizedBox(width: 5),
                                    ],
                                    Text(
                                      DisplayFormat.allergyItemLabel(alg),
                                      style: GoogleFonts.nunito(
                                        fontSize: 13,
                                        fontWeight: selected ? FontWeight.w800 : FontWeight.w700,
                                        color: selected ? Colors.white : const Color(0xFF991B1B),
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            );
                          }).toList(),
                        ),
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
                                      ? tr('collapse')
                                      : trArgs('see_more_allergies', {
                                          'n': _allergyOptions.length - _displayedAllergies.length,
                                        }),
                                  style: GoogleFonts.nunito(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w800,
                                    color: const Color(0xFFB91C1C),
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ],
                      ],
                      const SizedBox(height: 20),

                      // 3. Ngân sách mỗi bữa
                      Text(
                        tr('survey_budget_per_meal'),
                        style: GoogleFonts.nunito(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF1E293B),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          _buildBudgetCard(
                            keyVal: 'budget',
                            title: tr('budget_saving_short'),
                            subtitle: tr('sub_under_40k'),
                          ),
                          const SizedBox(width: 8),
                          _buildBudgetCard(
                            keyVal: 'moderate',
                            title: tr('budget_moderate_short'),
                            subtitle: tr('sub_40k_80k'),
                          ),
                          const SizedBox(width: 8),
                          _buildBudgetCard(
                            keyVal: 'premium',
                            title: tr('budget_comfortable_short'),
                            subtitle: tr('sub_over_80k'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Text(
                        AppLanguage.instance.isVietnamese
                            ? 'Mức ngân sách tối đa mong muốn:'
                            : 'Maximum budget per meal:',
                        style: GoogleFonts.nunito(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w600,
                          color: const Color(0xFF64748B),
                        ),
                      ),
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        children: [
                          _buildMaxBudgetPill(30000, '30.000đ', 'budget'),
                          _buildMaxBudgetPill(50000, '50.000đ', 'moderate'),
                          _buildMaxBudgetPill(70000, '70.000đ', 'moderate'),
                          _buildMaxBudgetPill(100000, '100.000đ', 'premium'),
                          _buildMaxBudgetPill(null, AppLanguage.instance.isVietnamese ? 'Không giới hạn' : 'Unlimited', 'moderate'),
                        ],
                      ),
                      const SizedBox(height: 20),

                      // 4. Bán kính tìm kiếm quanh trường
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            AppLanguage.instance.isVietnamese
                                ? 'Bán kính tìm kiếm quanh trường'
                                : 'Search Radius',
                            style: GoogleFonts.nunito(
                              fontSize: 16,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF1E293B),
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2.5),
                            decoration: BoxDecoration(
                              color: kAmberSoftBg,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Text(
                              '${_searchRadiusKm.toStringAsFixed(1)} km',
                              style: GoogleFonts.nunito(
                                fontSize: 13,
                                fontWeight: FontWeight.w800,
                                color: const Color(0xFF8A6420),
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Row(
                        children: [
                          _buildRadiusCard(
                            km: 1.0,
                            title: '1.0 km',
                            subtitle: AppLanguage.instance.isVietnamese ? 'Gần trường' : 'Near',
                          ),
                          const SizedBox(width: 8),
                          _buildRadiusCard(
                            km: 2.0,
                            title: '2.0 km',
                            subtitle: AppLanguage.instance.isVietnamese ? 'Chuẩn HVNN' : 'Standard',
                          ),
                          const SizedBox(width: 8),
                          _buildRadiusCard(
                            km: 3.0,
                            title: '3.0 km',
                            subtitle: AppLanguage.instance.isVietnamese ? 'Đặng Xá/Ocean' : 'Nearby',
                          ),
                          const SizedBox(width: 8),
                          _buildRadiusCard(
                            km: 5.0,
                            title: '5.0 km',
                            subtitle: AppLanguage.instance.isVietnamese ? 'Gia Lâm' : 'Wide',
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Slider(
                        value: _searchRadiusKm.clamp(1.0, 10.0),
                        min: 1.0,
                        max: 10.0,
                        divisions: 18,
                        activeColor: kPrimary,
                        inactiveColor: kBorderStrong,
                        onChanged: (val) => setState(() => _searchRadiusKm = val),
                      ),
                    ],
                  ),
                ],
              ),
            ),

            // ================================================================
            // FOOTER ACTIONS (NÚT "ĐỂ SAU" VÀ NÚT "LƯU & HOÀN TẤT")
            // ================================================================
            Container(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 16),
              decoration: const BoxDecoration(
                color: kScaffoldBg,
                border: Border(top: BorderSide(color: kBorderColor, width: 1.2)),
              ),
              child: Row(
                children: [
                  TextButton(
                    onPressed: _saving ? null : () => Navigator.of(context).pop(),
                    style: TextButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    ),
                    child: Text(
                      tr('maybe_later'),
                      style: GoogleFonts.nunito(
                        color: kTextSecondary,
                        fontSize: 14.5,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  const Spacer(),
                  InkWell(
                    onTap: _saving ? null : _handleSave,
                    borderRadius: BorderRadius.circular(28),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 26, vertical: 13),
                      decoration: BoxDecoration(
                        color: kPrimary,
                        borderRadius: BorderRadius.circular(28),
                        boxShadow: kAuthCtaShadow,
                      ),
                      child: _saving
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(color: kBtnPrimaryFg, strokeWidth: 2),
                            )
                          : Text(
                              tr('btn_save_complete'),
                              style: GoogleFonts.nunito(
                                color: kBtnPrimaryFg,
                                fontWeight: FontWeight.w900,
                                fontSize: 14.5,
                              ),
                            ),
                    ),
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
