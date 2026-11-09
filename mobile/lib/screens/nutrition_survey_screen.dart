import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../utils/display_format.dart';
import '../theme/app_colors.dart';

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
  int _height = 165;
  int _weight = 58;
  int _age = 25;
  String _gender = 'female'; // 'male' or 'female'

  String _selectedGoal = 'Duy trì vóc dáng';
  final List<String> _goals = [
    'Duy trì vóc dáng',
    'Giảm cân',
    'Tăng cơ',
    'Ăn lành mạnh',
  ];

  int _spiceLevel = 4; // 1 to 5 chilies
  String _budget = 'Tầm trung'; // 'Tiết kiệm', 'Tầm trung', 'Cao cấp'

  @override
  void initState() {
    super.initState();
    _loadExistingProfile();
  }

  Future<void> _loadExistingProfile() async {
    if (widget.currentUser != null) {
      try {
        final p = await widget.api.getUserProfile(widget.currentUser!.id);
        if (p != null && mounted) {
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
            if (p.targetGoal != null) {
              _selectedGoal = DisplayFormat.goalLabel(p.targetGoal);
            }
            if (p.budgetRange != null) {
              final b = DisplayFormat.budgetLabel(p.budgetRange);
              if (b.contains('Tiết kiệm')) {
                _budget = 'Tiết kiệm';
              } else if (b.contains('Cao cấp')) {
                _budget = 'Cao cấp';
              } else {
                _budget = 'Tầm trung';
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF7FAF9),
      body: SafeArea(
        child: Column(
          children: [
            // TOP BAR: Nút Quay Lại + Pagination Dots (4 dots, dot 2 active)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  IconButton(
                    icon: const Icon(Icons.arrow_back_ios_new_rounded, size: 20, color: Color(0xFF1E293B)),
                    onPressed: () => Navigator.of(context).maybePop(),
                  ),
                  const Spacer(),
                  Row(
                    children: List.generate(4, (index) {
                      final isActive = index == 1; // Màn 2/4 đang active theo mockup
                      return Container(
                        margin: const EdgeInsets.symmetric(horizontal: 3),
                        width: isActive ? 20 : 6,
                        height: 6,
                        decoration: BoxDecoration(
                          color: isActive ? kPrimaryTeal : const Color(0xFFCBD5E1),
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
                  Text(
                    tr('survey_title'),
                    textAlign: TextAlign.center,
                    style: GoogleFonts.nunito(
                      fontSize: 22,
                      fontWeight: FontWeight.w900,
                      color: const Color(0xFF0F2423),
                      height: 1.2,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Cùng chúng tôi tìm hiểu một chút nhé ♡',
                    textAlign: TextAlign.center,
                    style: GoogleFonts.nunito(
                      fontSize: 13.5,
                      fontWeight: FontWeight.w600,
                      color: const Color(0xFF64748B),
                    ),
                  ),
                  const SizedBox(height: 10),

                  // MINH HỌA ANIME CHIBI GIRL SALAD
                  const Center(
                    child: AnimeHealthyGirlArt(size: 140),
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
                          onTap: () => _editNumber('Chiều cao (cm)', _height, (v) => setState(() => _height = v)),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.scale_rounded,
                          title: 'Cân nặng\n(kg)',
                          value: '$_weight',
                          onTap: () => _editNumber('Cân nặng (kg)', _weight, (v) => setState(() => _weight = v)),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: _buildMetricCard(
                          icon: Icons.cake_outlined,
                          title: 'Tuổi\n ',
                          value: '$_age',
                          onTap: () => _editNumber('Tuổi', _age, (v) => setState(() => _age = v)),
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
                    children: _goals.map((goal) {
                      final isSelected = _selectedGoal == goal;
                      return GestureDetector(
                        onTap: () => setState(() => _selectedGoal = goal),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                          decoration: BoxDecoration(
                            color: isSelected ? const Color(0xFFD6EEEC) : Colors.white,
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(
                              color: isSelected ? kPrimaryTeal : const Color(0xFFE2EBE9),
                              width: 1.2,
                            ),
                          ),
                          child: Text(
                            goal,
                            style: GoogleFonts.nunito(
                              fontSize: 12.5,
                              fontWeight: isSelected ? FontWeight.w800 : FontWeight.w600,
                              color: isSelected ? kPrimaryTeal : const Color(0xFF334155),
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
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: const Color(0xFFE2EBE9)),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceAround,
                      children: List.generate(5, (index) {
                        final level = index + 1;
                        final isHot = level <= _spiceLevel;
                        return GestureDetector(
                          onTap: () => setState(() => _spiceLevel = level),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 200),
                            padding: const EdgeInsets.all(6),
                            child: Icon(
                              Icons.local_fire_department_rounded,
                              size: 28,
                              color: isHot ? const Color(0xFFEF4444) : const Color(0xFFCBD5E1),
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
                      Expanded(child: _buildBudgetChip('Tiết kiệm', '🪙')),
                      const SizedBox(width: 8),
                      Expanded(child: _buildBudgetChip('Tầm trung', '🪙🪙')),
                      const SizedBox(width: 8),
                      Expanded(child: _buildBudgetChip('Cao cấp', '🪙🪙🪙')),
                    ],
                  ),
                  const SizedBox(height: 24),
                ],
              ),
            ),

            // NÚT "Tiếp tục ➔"
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
              child: SizedBox(
                width: double.infinity,
                height: 52,
                child: ElevatedButton(
                  onPressed: _submitSurvey,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: kPrimaryTeal,
                    foregroundColor: Colors.white,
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
                        style: GoogleFonts.nunito(
                          fontSize: 16.5,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      const SizedBox(width: 8),
                      const Icon(Icons.arrow_forward_rounded, size: 20),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSectionHeader(String title) {
    return Text(
      title,
      style: GoogleFonts.nunito(
        fontSize: 14.5,
        fontWeight: FontWeight.w800,
        color: const Color(0xFF1E293B),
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
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: const Color(0xFFE2EBE9)),
        ),
        child: Column(
          children: [
            Icon(icon, size: 18, color: const Color(0xFF64748B)),
            const SizedBox(height: 4),
            Text(
              title,
              textAlign: TextAlign.center,
              style: GoogleFonts.nunito(
                fontSize: 10.5,
                fontWeight: FontWeight.w600,
                color: const Color(0xFF64748B),
                height: 1.1,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              value,
              style: GoogleFonts.nunito(
                fontSize: 16,
                fontWeight: FontWeight.w900,
                color: const Color(0xFF0F2423),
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
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFE2EBE9)),
      ),
      child: Column(
        children: [
          const Icon(Icons.wc_rounded, size: 18, color: Color(0xFF64748B)),
          const SizedBox(height: 4),
          Text(
            tr('survey_gender'),
            textAlign: TextAlign.center,
            style: GoogleFonts.nunito(
              fontSize: 10.5,
              fontWeight: FontWeight.w600,
              color: const Color(0xFF64748B),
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
                    fontSize: 17,
                    fontWeight: FontWeight.w900,
                    color: _gender == 'male' ? const Color(0xFF0284C7) : const Color(0xFFCBD5E1),
                  ),
                ),
              ),
              const SizedBox(width: 6),
              GestureDetector(
                onTap: () => setState(() => _gender = 'female'),
                child: Text(
                  '♀',
                  style: TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w900,
                    color: _gender == 'female' ? const Color(0xFFEC4899) : const Color(0xFFCBD5E1),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildBudgetChip(String label, String icon) {
    final isSelected = _budget == label;
    return GestureDetector(
      onTap: () => setState(() => _budget = label),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(
          color: isSelected ? const Color(0xFFD6EEEC) : Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: isSelected ? kPrimaryTeal : const Color(0xFFE2EBE9),
            width: 1.2,
          ),
        ),
        child: Column(
          children: [
            Text(icon, style: const TextStyle(fontSize: 14)),
            const SizedBox(height: 4),
            Text(
              label,
              style: GoogleFonts.nunito(
                fontSize: 12,
                fontWeight: isSelected ? FontWeight.w800 : FontWeight.w600,
                color: isSelected ? kPrimaryTeal : const Color(0xFF334155),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _submitSurvey() async {
    if (widget.currentUser != null) {
      String goalCode = 'maintain';
      if (_selectedGoal.contains('Giảm')) goalCode = 'lose_weight';
      if (_selectedGoal.contains('Tăng')) goalCode = 'gain_muscle';
      if (_selectedGoal.contains('lành mạnh')) goalCode = 'eat_healthy';

      String spicyCode = 'medium';
      if (_spiceLevel <= 1) spicyCode = 'none';
      else if (_spiceLevel == 2) spicyCode = 'mild';
      else if (_spiceLevel >= 4) spicyCode = 'hot';

      String budgetCode = 'moderate';
      if (_budget.contains('Tiết kiệm')) budgetCode = 'budget';
      if (_budget.contains('Cao cấp')) budgetCode = 'premium';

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
          content: Text('Đã lưu thể trạng: $_height cm, $_weight kg, $_selectedGoal'),
          backgroundColor: kPrimaryTeal,
        ),
      );
      widget.onCompleted?.call();
      Navigator.of(context).maybePop();
    }
  }

  void _editNumber(String title, int current, Function(int) onSaved) {
    final ctrl = TextEditingController(text: '$current');
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Nhập $title', style: GoogleFonts.nunito(fontWeight: FontWeight.bold)),
        content: TextField(
          controller: ctrl,
          keyboardType: TextInputType.number,
          decoration: InputDecoration(hintText: 'Nhập $title'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Hủy'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: kPrimaryTeal),
            onPressed: () {
              final val = int.tryParse(ctrl.text);
              if (val != null) onSaved(val);
              Navigator.pop(ctx);
            },
            child: const Text('Lưu'),
          ),
        ],
      ),
    );
  }
}
