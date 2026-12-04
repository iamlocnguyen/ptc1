import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../utils/display_format.dart';
import '../theme/app_colors.dart';
import '../widgets/app_animations.dart';

/// Screen 4 trong thiết kế: Màn hình Khảo Sát Thể Trạng & Dinh Dưỡng
/// "Khám phá vị ngon phù hợp với bạn! Cùng chúng tôi tìm hiểu một chút nhé ♡"
class NutritionSurveyScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final VoidCallback? onCompleted;

  const NutritionSurveyScreen({
    super.key,
    required this.api,
    this.currentUser,
    this.onCompleted,
  });

  @override
  State<NutritionSurveyScreen> createState() => _NutritionSurveyScreenState();
}

class _NutritionSurveyScreenState extends State<NutritionSurveyScreen> {
  // ============================================================================
  // NHÓM 1: KHỞI TẠO BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  int _height = 165;
  int _weight = 58;
  int _age = 25;
  String _gender = 'female'; // 'male' or 'female'

  String _selectedGoal = 'maintain';
  final List<String> _goals = const [
    'maintain',
    'lose_weight',
    'gain_muscle',
    'eat_healthy',
  ];

  int _spiceLevel = 4; // 1 to 5 chilies
  String _budget = 'moderate'; // 'budget', 'moderate', 'premium'

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET & TẢI HỒ SƠ (LIFECYCLE & DATA FETCHING)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _loadExistingProfile();
  }

  Future<void> _loadExistingProfile() async {
    if (widget.currentUser != null) {
      try {
        final p = await widget.api.getUserProfile(widget.currentUser!.id);
        if (mounted) {
          setState(() {
            if (p.heightCm != null && p.heightCm! > 0) {
              _height = p.heightCm!.round();
            }
            if (p.weightKg != null && p.weightKg! > 0) {
              _weight = p.weightKg!.round();
            }
            if (p.birthYear != null) {
              _age = DateTime.now().year - p.birthYear!;
            }
            if (p.gender != null && p.gender!.isNotEmpty) {
              _gender = p.gender!;
            }
            if (p.targetGoal != null && p.targetGoal!.isNotEmpty) {
              final g = p.targetGoal!.toLowerCase();
              if (g.contains('lose') || g.contains('weight_loss') || g.contains('giảm')) {
                _selectedGoal = 'lose_weight';
              } else if (g.contains('gain') || g.contains('muscle') || g.contains('tăng')) {
                _selectedGoal = 'gain_muscle';
              } else if (g.contains('healthy') || g.contains('lành')) {
                _selectedGoal = 'eat_healthy';
              } else {
                _selectedGoal = 'maintain';
              }
            }
            if (p.budgetRange != null && p.budgetRange!.isNotEmpty) {
              final b = p.budgetRange!.toLowerCase();
              if (b.contains('budget') || b.contains('tiết kiệm')) {
                _budget = 'budget';
              } else if (b.contains('premium') || b.contains('cao cấp')) {
                _budget = 'premium';
              } else {
                _budget = 'moderate';
              }
            }
            if (p.spicyTolerance != null) {
              if (p.spicyTolerance == 'none') {
                _spiceLevel = 1;
              } else if (p.spicyTolerance == 'mild') {
                _spiceLevel = 2;
              } else if (p.spicyTolerance == 'hot') {
                _spiceLevel = 4;
              } else {
                _spiceLevel = 3;
              }
            }
          });
        }
      } catch (_) {}
    }
  }

  // ============================================================================
  // NHÓM 4: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: Column(
          children: [
            // TOP BAR: Nút Quay Lại + Pagination Dots (4 dots, dot 2 active)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  IconButton(
                    icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 20, color: kTextDark),
                    onPressed: () => Navigator.of(context).maybePop(),
                  ),
                  const Spacer(),
                  Row(
                    children: List.generate(4, (index) {
                      final isActive = index == 1; // Màn 2/4 đang active theo mockup
                      return AnimatedContainer(
                        duration: context.motion(const Duration(milliseconds: 220)),
                        curve: AppAnimationConfig.entranceCurve,
                        margin: const EdgeInsets.symmetric(horizontal: 3),
                        width: isActive ? 20 : 6,
                        height: 6,
                        decoration: BoxDecoration(
                          color: isActive ? kPrimary : kBorderStrong,
                          borderRadius: BorderRadius.circular(3),
                        ),
                      );
                    }),
                  ),
                  const Spacer(),
                  const SizedBox(width: 40), // Balance back button
                ],
              ),
            ),

            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 4),
                children: [
                  // TIÊU ĐỀ & PHỤ ĐỀ
                  StaggeredFadeSlide(
                    index: 0,
                    child: Column(
                      children: [
                        Text(
                          tr('survey_title'),
                          textAlign: TextAlign.center,
                          style: appFont(
                            fontSize: 22,
                            fontWeight: FontWeight.w700,
                            color: kTextDark,
                            height: 1.2,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          tr('survey_subtitle_heart'),
                          textAlign: TextAlign.center,
                          style: appFont(
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                            color: kTextSecondary,
                          ),
                        ),
                        const SizedBox(height: 10),
                        // MINH HỌA ANIME CHIBI GIRL SALAD
                        const Center(
                          child: FloatingIdleMotion(
                            offsetY: 3.5,
                            minScale: 0.99,
                            maxScale: 1.03,
                            child: AnimeHealthyGirlArt(size: 140),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 16),

                  // 1. THÔNG TIN CƠ BẢN (4 Ô CARD)
                  _buildSectionHeader(tr('survey_basic_info')),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.straighten_rounded,
                          title: tr('survey_height_multiline'),
                          value: '$_height',
                          onTap: () => _editNumber(tr('survey_height_cm'), _height, (v) => setState(() => _height = v), min: 50, max: 260),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.scale_rounded,
                          title: tr('survey_weight_multiline'),
                          value: '$_weight',
                          onTap: () => _editNumber(tr('survey_weight_kg'), _weight, (v) => setState(() => _weight = v), min: 10, max: 300),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.cake_outlined,
                          title: tr('survey_age_multiline'),
                          value: '$_age',
                          onTap: () => _editNumber(tr('survey_age'), _age, (v) => setState(() => _age = v), min: 5, max: 120),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildGenderCard(),
                      ),
                    ],
                  ),
                  const SizedBox(height: 18),

                  // 2. MỤC TIÊU DINH DƯỠNG
                  _buildSectionHeader(tr('survey_nutrition_goal')),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _goals.map((goalCode) {
                      final isSelected = _selectedGoal == goalCode;
                      return AnimatedChipScale(
                        selected: isSelected,
                        child: GestureDetector(
                          onTap: () => setState(() => _selectedGoal = goalCode),
                          child: AnimatedContainer(
                            duration: context.motion(const Duration(milliseconds: 180)),
                            curve: AppAnimationConfig.entranceCurve,
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                            decoration: BoxDecoration(
                              color: isSelected ? kPrimary : kSurfaceWhite,
                              borderRadius: BorderRadius.circular(20),
                              border: Border.all(
                                color: isSelected ? kPrimary : kBorderColor,
                                width: 1.2,
                              ),
                            ),
                            child: Text(
                              DisplayFormat.goalLabel(goalCode),
                              style: appFont(
                                fontSize: 13,
                                fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
                                color: isSelected ? kBtnPrimaryFg : kTextBody,
                              ),
                            ),
                          ),
                        ),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 18),

                  // 3. KHẨU VỊ CAY
                  _buildSectionHeader(tr('survey_spicy_taste')),
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                    decoration: BoxDecoration(
                      color: kSurfaceWhite,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: kBorderColor),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceAround,
                      children: List.generate(5, (index) {
                        final level = index + 1;
                        final isHot = level <= _spiceLevel;
                        return GestureDetector(
                          onTap: () => setState(() => _spiceLevel = level),
                          child: AnimatedScale(
                            scale: isHot ? 1.12 : 1.0,
                            duration: context.motion(const Duration(milliseconds: 180)),
                            curve: Curves.easeOutBack,
                            child: AnimatedContainer(
                              duration: context.motion(const Duration(milliseconds: 200)),
                              padding: const EdgeInsets.all(6),
                              child: Icon(
                                Icons.local_fire_department_rounded,
                                size: 28,
                                color: isHot ? kBadgeRed : kBorderStrong,
                              ),
                            ),
                          ),
                        );
                      }),
                    ),
                  ),
                  const SizedBox(height: 18),

                  // 4. NGÂN SÁCH
                  _buildSectionHeader(tr('survey_budget')),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(child: _buildBudgetChip('budget', tr('budget_saving_short'), '🪙')),
                      const SizedBox(width: 8),
                      Expanded(child: _buildBudgetChip('moderate', tr('budget_tier_moderate_title'), '🪙🪙')),
                      const SizedBox(width: 8),
                      Expanded(child: _buildBudgetChip('premium', tr('budget_tier_premium_title'), '🪙🪙🪙')),
                    ],
                  ),
                  const SizedBox(height: 24),
                ],
              ),
            ),

            // NÚT "Tiếp tục ➔"
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
              child: StaggeredFadeSlide(
                index: 1,
                child: PressableScale(
                  child: SizedBox(
                    width: double.infinity,
                    height: 52,
                    child: ElevatedButton(
                      onPressed: _submitSurvey,
                      style: ElevatedButton.styleFrom(
                        backgroundColor: kBtnPrimaryBg,
                        foregroundColor: kBtnPrimaryFg,
                        elevation: 0,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(28),
                        ),
                      ),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Text(
                            tr('btn_continue'),
                            style: appFont(
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(width: 8),
                          const Icon(Icons.arrow_forward_rounded, size: 20),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 5: WIDGETS THÀNH PHẦN CON (METRIC CARDS & CHIPS)
  // ============================================================================
  Widget _buildSectionHeader(String title) {
    return Text(
      title,
      style: appFont(
        fontSize: 15,
        fontWeight: FontWeight.w700,
        color: kTextDark,
      ),
    );
  }

  Widget _buildMetricCard({
    required IconData icon,
    required String title,
    required String value,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
        decoration: BoxDecoration(
          color: kSurfaceWhite,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: kBorderColor),
        ),
        child: Column(
          children: [
            Icon(icon, size: 18, color: kTextSecondary),
            const SizedBox(height: 4),
            Text(
              title,
              textAlign: TextAlign.center,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: kTextSecondary,
                height: 1.1,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              value,
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildGenderCard() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 10),
      decoration: BoxDecoration(
        color: kSurfaceWhite,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: kBorderColor),
      ),
      child: Column(
        children: [
          const Icon(Icons.wc_rounded, size: 18, color: kTextSecondary),
          const SizedBox(height: 4),
          Text(
            tr('survey_gender'),
            textAlign: TextAlign.center,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: kTextSecondary,
              height: 1.1,
            ),
          ),
          const SizedBox(height: 4),
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              GestureDetector(
                onTap: () => setState(() => _gender = 'male'),
                child: Text(
                  '♂',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    color: _gender == 'male' ? kBadgeBlue : kBorderStrong,
                  ),
                ),
              ),
              const SizedBox(width: 6),
              GestureDetector(
                onTap: () => setState(() => _gender = 'female'),
                child: Text(
                  '♀',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    color: _gender == 'female' ? kTerracotta : kBorderStrong,
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildBudgetChip(String keyVal, String label, String icon) {
    final isSelected = _budget == keyVal;
    return AnimatedChipScale(
      selected: isSelected,
      child: GestureDetector(
        onTap: () => setState(() => _budget = keyVal),
        child: AnimatedContainer(
          duration: context.motion(const Duration(milliseconds: 180)),
          curve: AppAnimationConfig.entranceCurve,
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: BoxDecoration(
            color: isSelected ? kPrimary : kSurfaceWhite,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: isSelected ? kPrimary : kBorderColor,
              width: 1.2,
            ),
          ),
          child: Column(
            children: [
              Text(icon, style: const TextStyle(fontSize: 14)),
              const SizedBox(height: 4),
              Text(
                label,
                style: appFont(
                  fontSize: 12,
                  fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
                  color: isSelected ? kBtnPrimaryFg : kTextBody,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ============================================================================
  // NHÓM 3: GỬI KẾT QUẢ KHẢO SÁT & DIALOG CHỈNH SỬA (MUTATION & EDIT DIALOG)
  // ============================================================================
  Future<void> _submitSurvey() async {
    if (widget.currentUser != null) {
      final goalCode = _selectedGoal;

      String spicyCode = 'medium';
      if (_spiceLevel <= 1) {
        spicyCode = 'none';
      } else if (_spiceLevel == 2) {
        spicyCode = 'mild';
      } else if (_spiceLevel >= 4) {
        spicyCode = 'hot';
      }

      final budgetCode = _budget;

      try {
        await widget.api.updateUserProfile(widget.currentUser!.id, {
          'height_cm': _height.toDouble(),
          'weight_kg': _weight.toDouble(),
          'gender': _gender,
          'birth_year': DateTime.now().year - _age,
          'target_goal': goalCode,
          'spicy_tolerance': spicyCode,
          'budget_range': budgetCode,
          'complete_onboarding': true,
        });
      } catch (_) {}
    }

    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(trArgs('survey_saved_body', {
            'h': _height,
            'w': _weight,
            'goal': DisplayFormat.goalLabel(_selectedGoal),
          })),
          backgroundColor: kPrimaryTeal,
        ),
      );
      widget.onCompleted?.call();
      Navigator.of(context).maybePop();
    }
  }

  void _editNumber(String title, int current, Function(int) onSaved, {int min = 1, int max = 300}) {
    final ctrl = TextEditingController(text: '$current');
    String? errorMsg;
    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: Text(trArgs('enter_prefix', {'title': title}), style: appFont(fontSize: 18, fontWeight: FontWeight.bold)),
          content: TextField(
            controller: ctrl,
            keyboardType: TextInputType.number,
            autofocus: true,
            decoration: InputDecoration(
              hintText: trArgs('enter_prefix', {'title': title}),
              errorText: errorMsg,
            ),
            onChanged: (raw) {
              final trimmed = raw.trim();
              final val = int.tryParse(trimmed);
              setDialogState(() {
                if (trimmed.isEmpty || val == null || val < min || val > max) {
                  errorMsg = trArgs('invalid_value_range', {'min': '$min', 'max': '$max'});
                } else {
                  errorMsg = null;
                }
              });
            },
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(tr('cancel')),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: kPrimaryTeal),
              onPressed: () {
                final val = int.tryParse(ctrl.text.trim());
                if (val == null || val < min || val > max) {
                  setDialogState(() {
                    errorMsg = trArgs('invalid_value_range', {'min': '$min', 'max': '$max'});
                  });
                  return;
                }
                onSaved(val);
                Navigator.pop(ctx);
              },
              child: Text(tr('save_btn')),
            ),
          ],
        ),
      ),
    );
  }
}
