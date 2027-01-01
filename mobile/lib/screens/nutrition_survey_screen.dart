import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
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
  String _gender = 'FEMALE'; // 'MALE', 'FEMALE', or 'OTHER'

  String _selectedGoal = 'MAINTAIN_WEIGHT';
  final List<String> _goals = const [
    'MAINTAIN_WEIGHT',
    'LOSE_WEIGHT',
    'GAIN_WEIGHT',
    'HEALTHY_EATING',
  ];

  int _spiceLevel = 4; // 1 to 5 chilies
  String _budget = 'MEDIUM'; // 'LOW', 'MEDIUM', 'HIGH', 'UNLIMITED'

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
              _gender = p.gender!.toUpperCase();
            }
            if (p.targetGoal != null && p.targetGoal!.isNotEmpty) {
              final g = p.targetGoal!.toUpperCase();
              if (g.contains('LOSE') || g.contains('WEIGHT_LOSS') || g.contains('GIẢM')) {
                _selectedGoal = 'LOSE_WEIGHT';
              } else if (g.contains('GAIN') || g.contains('MUSCLE') || g.contains('TĂNG')) {
                _selectedGoal = 'GAIN_WEIGHT';
              } else if (g.contains('HEALTHY') || g.contains('LÀNH')) {
                _selectedGoal = 'HEALTHY_EATING';
              } else {
                _selectedGoal = 'MAINTAIN_WEIGHT';
              }
            }
            if (p.budgetRange != null && p.budgetRange!.isNotEmpty) {
              final b = p.budgetRange!.toUpperCase();
              if (b == 'LOW' || b.contains('BUDGET') || b.contains('TIẾT KIỆM')) {
                _budget = 'LOW';
              } else if (b == 'HIGH' || b == 'UNLIMITED' || b.contains('PREMIUM') || b.contains('CAO CẤP')) {
                _budget = 'UNLIMITED';
              } else {
                _budget = 'MEDIUM';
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
                          'Chọn món hợp gu',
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
                          'Cùng chúng tôi tìm hiểu một chút nhé ♡',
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
                  _buildSectionHeader('Thông tin cơ bản'),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.straighten_rounded,
                          title: 'Chiều cao\n(cm)',
                          value: '$_height',
                          onTap: () => _editNumber('Chiều cao (cm)', _height, (v) => setState(() => _height = v), min: 50, max: 260),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.scale_rounded,
                          title: 'Cân nặng\n(kg)',
                          value: '$_weight',
                          onTap: () => _editNumber('Cân nặng (kg)', _weight, (v) => setState(() => _weight = v), min: 10, max: 300),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.cake_outlined,
                          title: 'Tuổi\n ',
                          value: '$_age',
                          onTap: () => _editNumber('Tuổi', _age, (v) => setState(() => _age = v), min: 5, max: 120),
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
                  _buildSectionHeader('Mục tiêu dinh dưỡng'),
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
                  _buildSectionHeader('Khẩu vị cay'),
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
                  _buildSectionHeader('Ngân sách'),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(child: _buildBudgetChip('LOW', 'Tiết kiệm', '🪙')),
                      const SizedBox(width: 8),
                      Expanded(child: _buildBudgetChip('MEDIUM', 'Tầm trung', '🪙🪙')),
                      const SizedBox(width: 8),
                      Expanded(child: _buildBudgetChip('UNLIMITED', 'Cao cấp', '🪙🪙🪙')),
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
                            'Tiếp tục',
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
            'Giới tính\n ',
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
                onTap: () => setState(() => _gender = 'MALE'),
                child: Text(
                  '♂',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    color: _gender == 'MALE' ? kBadgeBlue : kBorderStrong,
                  ),
                ),
              ),
              const SizedBox(width: 6),
              GestureDetector(
                onTap: () => setState(() => _gender = 'FEMALE'),
                child: Text(
                  '♀',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    color: _gender == 'FEMALE' ? kTerracotta : kBorderStrong,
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
          content: Text('Đã lưu thể trạng: $_height cm, $_weight kg, ${DisplayFormat.goalLabel(_selectedGoal)}'),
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
          title: Text('Nhập $title', style: appFont(fontSize: 18, fontWeight: FontWeight.bold)),
          content: TextField(
            controller: ctrl,
            keyboardType: TextInputType.number,
            autofocus: true,
            decoration: InputDecoration(
              hintText: 'Nhập $title',
              errorText: errorMsg,
            ),
            onChanged: (raw) {
              final trimmed = raw.trim();
              final val = int.tryParse(trimmed);
              setDialogState(() {
                if (trimmed.isEmpty || val == null || val < min || val > max) {
                  errorMsg = 'Vui lòng nhập từ $min đến $max';
                } else {
                  errorMsg = null;
                }
              });
            },
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Hủy'),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: kPrimaryTeal),
              onPressed: () {
                final val = int.tryParse(ctrl.text.trim());
                if (val == null || val < min || val > max) {
                  setDialogState(() {
                    errorMsg = 'Vui lòng nhập từ $min đến $max';
                  });
                  return;
                }
                onSaved(val);
                Navigator.pop(ctx);
              },
              child: const Text('Lưu'),
            ),
          ],
        ),
      ),
    );
  }
}
