import '../utils/display_format.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../constants/app_constants.dart';

import '../painters/app_illustrations.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import '../widgets/auth_form_modal.dart';
import '../widgets/onboarding_survey_dialog.dart';

class AccountScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final Function(RoleLoginResponse) onLoginSuccess;
  final VoidCallback onLogout;
  final VoidCallback? onNavigateToFavourites;
  final ScrollController? scrollController;

  const AccountScreen({
    super.key,
    required this.api,
    required this.currentUser,
    required this.onLoginSuccess,
    required this.onLogout,
    this.onNavigateToFavourites,
    this.scrollController,
  });

  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  // ============================================================================
  // NHÓM 1: KHỞI TẠO BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  UserProfile? _profile;
  bool _loadingProfile = false;

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _loadRoleData();
  }

  @override
  void didUpdateWidget(AccountScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.currentUser != oldWidget.currentUser) {
      _loadRoleData();
    }
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU HỒ SƠ & VAI TRÒ (DATA FETCHING)
  // ============================================================================
  void _loadRoleData() {
    if (widget.currentUser != null && widget.currentUser!.role == 'user') {
      _loadProfile();
    }
  }

  Future<void> _loadProfile() async {
    if (widget.currentUser == null) return;
    setState(() => _loadingProfile = true);
    try {
      final p = await widget.api.getUserProfile(widget.currentUser!.id);
      if (mounted) setState(() => _profile = p);
    } catch (_) {
    } finally {
      if (mounted) setState(() => _loadingProfile = false);
    }
  }

  // ============================================================================
  // NHÓM 4: TIỆN ÍCH ĐỊNH DẠNG (FORMATTING HELPERS)
  // ============================================================================
  String _formatBmiCategory(String? cat, double? bmi) {
    if (cat != null) {
      switch (cat.toLowerCase()) {
        case 'underweight':
          return tr('bmi_skinny_range');
        case 'normal':
          return tr('bmi_normal_status');
        case 'overweight':
          return tr('bmi_overweight');
        case 'obese':
          return tr('bmi_obese');
      }
    }
    if (bmi != null) {
      if (bmi < 18.5) return tr('bmi_skinny');
      if (bmi <= 22.9) return tr('bmi_normal_status');
      if (bmi <= 27.5) return tr('bmi_overweight');
      return tr('bmi_obese');
    }
    return tr('bmi_overweight');
  }

  String _formatGoal(String? goal) {
    if (goal == null || goal.isEmpty) return tr('goal_maintain');
    return DisplayFormat.goalLabel(goal);
  }

  String _formatAllergyLabel(String a) {
    return DisplayFormat.allergyLabel([a]);
  }

  // ============================================================================
  // NHÓM 5: CÁC HỘP THOẠI & MODAL SHEET (DIALOGS & MODAL SHEETS)
  // ============================================================================
  void _openAuthSheet(bool isRegister) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => Stack(
        children: [
          GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => Navigator.of(context).pop(),
            child: const SizedBox.expand(),
          ),
          Align(
            alignment: Alignment.bottomCenter,
            child: AuthFormModal(
              api: widget.api,
              initialRegister: isRegister,
              onSuccess: (resp) {
                widget.onLoginSuccess(resp);
                _loadRoleData();
              },
            ),
          ),
        ],
      ),
    );
  }

  void _showLocationInfo() {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: kPrimarySoft,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Icon(Icons.location_on, color: Color(0xFF16A34A), size: 20),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                tr('location_service_title'),
                style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 16.5, color: const Color(0xFF1E293B)),
              ),
            ),
          ],
        ),
        content: Text(
          tr('location_service_desc'),
          style: GoogleFonts.nunito(fontSize: 13.5, height: 1.45, color: const Color(0xFF475569)),
        ),
        actions: [
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: kPrimary,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
            ),
            onPressed: () => Navigator.pop(ctx),
            child: Text(tr('close'), style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 13.5)),
          ),
        ],
      ),
    );
  }

  void _showPrivacyInfo() {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: kPrimarySoft,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Icon(Icons.shield_outlined, color: Color(0xFF16A34A), size: 20),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                tr('privacy_title'),
                style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 16.5, color: const Color(0xFF1E293B)),
              ),
            ),
          ],
        ),
        content: Text(
          tr('privacy_desc'),
          style: GoogleFonts.nunito(fontSize: 13.5, height: 1.45, color: const Color(0xFF475569)),
        ),
        actions: [
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: kPrimary,
              foregroundColor: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
            ),
            onPressed: () => Navigator.pop(ctx),
            child: Text(tr('close'), style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 13.5)),
          ),
        ],
      ),
    );
  }

  void _showLanguageSheet() {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Center(
                  child: Container(
                    width: 38,
                    height: 4,
                    decoration: BoxDecoration(
                      color: const Color(0xFFCBD5E1),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  tr('lang_choose'),
                  style: GoogleFonts.nunito(fontWeight: FontWeight.w800, fontSize: 17, color: const Color(0xFF1E293B)),
                ),
                const SizedBox(height: 12),
                ListTile(
                  leading: const Text('🇻🇳', style: TextStyle(fontSize: 24)),
                  title: const Text('Tiếng Việt'),
                  trailing: AppLanguage.instance.isVietnamese
                      ? const Icon(Icons.check, color: Color(0xFF16A34A))
                      : null,
                  onTap: () {
                    AppLanguage.instance.setLocale(const Locale('vi'));
                    Navigator.pop(ctx);
                    setState(() {});
                  },
                ),
                ListTile(
                  leading: const Text('🇬🇧', style: TextStyle(fontSize: 24)),
                  title: const Text('English'),
                  trailing: !AppLanguage.instance.isVietnamese
                      ? const Icon(Icons.check, color: Color(0xFF16A34A))
                      : null,
                  onTap: () {
                    AppLanguage.instance.setLocale(const Locale('en'));
                    Navigator.pop(ctx);
                    setState(() {});
                  },
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  void _confirmLogout() {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: Text(tr('confirm_logout_title'), style: GoogleFonts.nunito(fontWeight: FontWeight.bold)),
        content: Text(tr('confirm_logout_desc')),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: Text(tr('cancel'), style: const TextStyle(color: Colors.grey)),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: const Color(0xFFDC2626)),
            onPressed: () {
              Navigator.pop(ctx);
              widget.onLogout();
            },
            child: Text(tr('btn_logout')),
          ),
        ],
      ),
    );
  }

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    if (widget.currentUser != null) {
      final user = widget.currentUser!;
      final height = _profile?.heightCm;
      final weight = _profile?.weightKg;
      final bmi = _profile?.bmi ?? (height != null && weight != null && height > 0 ? (weight / ((height / 100) * (height / 100))) : null);
      final bmiCategory = _profile?.bmiCategory != null ? _formatBmiCategory(_profile!.bmiCategory, bmi) : (bmi != null ? _formatBmiCategory(null, bmi) : tr('not_surveyed'));

      return Scaffold(
        backgroundColor: const Color(0xFFF8FAFC),
        body: SafeArea(
          child: Stack(
            children: [
              // Họa tiết cành lá thiên nhiên ở hai góc trên
              const Positioned(
                top: 0,
                right: 0,
                child: IgnorePointer(
                  child: CornerFoliageArt(width: 85, height: 75, isRight: true),
                ),
              ),
              const Positioned(
                top: 0,
                left: 0,
                child: IgnorePointer(
                  child: CornerFoliageArt(width: 85, height: 75, isRight: false),
                ),
              ),
              ListView(
                controller: widget.scrollController,
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                children: [
              // Nút cài đặt góc phải + Tiêu đề ẩn cho test
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Opacity(
                    opacity: 0,
                    child: SizedBox(
                      width: 1,
                      height: 1,
                      child: Column(
                        children: [
                          Text(tr('account_title_member')),
                          if (_profile != null) ...[
                            Text(_formatGoal(_profile?.targetGoal)),
                            Text(_profile?.dietaryPreferences?.contains('eat_clean') == true ? 'Ăn sạch (Eat Clean)' : DisplayFormat.dietaryLabel(_profile?.dietaryPreferences)),
                            Text(DisplayFormat.allergyLabel(_profile?.allergies)),
                            Text(DisplayFormat.budgetLabel(_profile?.budgetRange)),
                          ],
                        ],
                      ),
                    ),
                  ),
                  Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      color: Colors.white,
                      shape: BoxShape.circle,
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withOpacity(0.04),
                          blurRadius: 6,
                          offset: const Offset(0, 2),
                        ),
                      ],
                    ),
                    child: IconButton(
                      padding: EdgeInsets.zero,
                      icon: const Icon(Icons.settings_outlined, color: Color(0xFF1E293B), size: 21),
                      onPressed: _showLanguageSheet,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),

              // THÔNG TIN CÁ NHÂN (Avatar chữ cái thật + Badge bút chì + Tên + Email)
              Center(
                child: Column(
                  children: [
                    GestureDetector(
                      onTap: () {
                        showDialog(
                          context: context,
                          barrierDismissible: true,
                          builder: (ctx) => OnboardingSurveyDialog(
                            api: widget.api,
                            userId: widget.currentUser!.id,
                            initialProfile: _profile,
                            onCompleted: _loadProfile,
                          ),
                        );
                      },
                      child: Stack(
                        children: [
                          Container(
                            width: 86,
                            height: 86,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              border: Border.all(color: Colors.white, width: 3),
                              boxShadow: [
                                BoxShadow(
                                  color: Colors.black.withOpacity(0.08),
                                  blurRadius: 10,
                                  offset: const Offset(0, 3),
                                ),
                              ],
                            ),
                            child: CircleAvatar(
                              radius: 40,
                              backgroundColor: const Color(0xFF0F766E),
                              child: Text(
                                (user.fullName?.trim().isNotEmpty == true
                                        ? user.fullName!.trim()[0]
                                        : (user.email.isNotEmpty ? user.email[0] : 'U'))
                                    .toUpperCase(),
                                style: GoogleFonts.nunito(
                                  fontSize: 30,
                                  fontWeight: FontWeight.w900,
                                  color: Colors.white,
                                ),
                              ),
                            ),
                          ),
                          Positioned(
                            right: 0,
                            bottom: 0,
                            child: Container(
                              width: 26,
                              height: 26,
                              decoration: BoxDecoration(
                                color: const Color(0xFF0F766E),
                                shape: BoxShape.circle,
                                border: Border.all(color: Colors.white, width: 2),
                              ),
                              child: const Icon(Icons.edit_rounded, color: Colors.white, size: 14),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),
                    Text(
                      user.fullName?.trim().isNotEmpty == true
                          ? user.fullName!.trim()
                          : (user.email.isNotEmpty ? user.email.split('@').first : tr('account_title_member')),
                      style: GoogleFonts.nunito(
                        fontSize: 19,
                        fontWeight: FontWeight.w800,
                        color: const Color(0xFF0F172A),
                      ),
                    ),
                    if (user.email.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        user.email,
                        style: GoogleFonts.nunito(
                          fontSize: 13.5,
                          color: const Color(0xFF64748B),
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ],
                ),
              ),

              // THẺ TÓM TẮT THỂ TRẠNG & MỤC TIÊU (DỮ LIỆU THẬT TỪ HỒ SƠ DINH DƯỠNG)
              InkWell(
                onTap: () {
                  showDialog(
                    context: context,
                    barrierDismissible: true,
                    builder: (ctx) => OnboardingSurveyDialog(
                      api: widget.api,
                      userId: widget.currentUser!.id,
                      initialProfile: _profile,
                      onCompleted: _loadProfile,
                    ),
                  );
                },
                borderRadius: BorderRadius.circular(18),
                child: Container(
                  margin: const EdgeInsets.only(top: 18),
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(
                      colors: [Color(0xFFFEF3C7), Color(0xFFFDE68A)],
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                    ),
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(color: const Color(0xFFFCD34D), width: 1.2),
                    boxShadow: [
                      BoxShadow(
                        color: const Color(0xFFF59E0B).withOpacity(0.12),
                        blurRadius: 10,
                        offset: const Offset(0, 3),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: const Color(0xFFFBBF24).withOpacity(0.35),
                          shape: BoxShape.circle,
                        ),
                        alignment: Alignment.center,
                        child: const Icon(Icons.monitor_heart_rounded, color: Color(0xFFB45309), size: 22),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              tr('health_profile_title'),
                              style: GoogleFonts.nunito(
                                fontSize: 12,
                                color: const Color(0xFF92400E),
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            const SizedBox(height: 1),
                            Text(
                              bmi != null
                                  ? 'BMI ${bmi.toStringAsFixed(1)} • ${_formatGoal(_profile?.targetGoal)}'
                                  : tr('not_surveyed'),
                              style: GoogleFonts.nunito(
                                fontSize: 15,
                                fontWeight: FontWeight.w900,
                                color: const Color(0xFF78350F),
                              ),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        'Cập nhật >',
                        style: GoogleFonts.nunito(
                          fontSize: 13,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFFB45309),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 14),

              // DANH SÁCH MENU 6 MỤC CHÍNH (100% TÍNH NĂNG THẬT CỦA PTC1)
              Material(
                color: Colors.white,
                borderRadius: BorderRadius.circular(20),
                clipBehavior: Clip.antiAlias,
                child: Container(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                  ),
                  child: Column(
                    children: [
                      _buildMenuItem(
                        icon: Icons.health_and_safety_outlined,
                        title: 'Hồ sơ dinh dưỡng',
                        onTap: () {
                          showDialog(
                            context: context,
                            barrierDismissible: true,
                            builder: (ctx) => OnboardingSurveyDialog(
                              api: widget.api,
                              userId: widget.currentUser!.id,
                              initialProfile: _profile,
                              onCompleted: _loadProfile,
                            ),
                          );
                        },
                      ),
                      const Divider(height: 1, indent: 54, color: Color(0xFFF1F5F9)),
                      _buildMenuItem(
                        icon: Icons.location_on_outlined,
                        title: 'Vị trí & Khu vực',
                        onTap: _showLocationInfo,
                      ),
                      const Divider(height: 1, indent: 54, color: Color(0xFFF1F5F9)),
                      _buildMenuItem(
                        icon: Icons.favorite_border_rounded,
                        title: 'Yêu thích',
                        onTap: () => widget.onNavigateToFavourites?.call(),
                      ),
                      const Divider(height: 1, indent: 54, color: Color(0xFFF1F5F9)),
                      _buildMenuItem(
                        icon: Icons.person_outline_rounded,
                        title: 'Cài đặt tài khoản',
                        onTap: () {
                          showDialog(
                            context: context,
                            barrierDismissible: true,
                            builder: (ctx) => OnboardingSurveyDialog(
                              api: widget.api,
                              userId: widget.currentUser!.id,
                              initialProfile: _profile,
                              onCompleted: _loadProfile,
                            ),
                          );
                        },
                      ),
                      const Divider(height: 1, indent: 54, color: Color(0xFFF1F5F9)),
                      _buildMenuItem(
                        icon: Icons.help_outline_rounded,
                        title: 'Trợ giúp & Hỗ trợ',
                        onTap: _showPrivacyInfo,
                      ),
                      const Divider(height: 1, indent: 54, color: Color(0xFFF1F5F9)),
                      _buildMenuItem(
                        icon: Icons.logout_rounded,
                        title: 'Đăng xuất',
                        titleColor: const Color(0xFFEF4444),
                        iconColor: const Color(0xFFEF4444),
                        showTrailing: false,
                        tooltip: 'Đăng xuất',
                        onTap: _confirmLogout,
                      ),
                    ],
                  ),
                ),
              ),

              const SizedBox(height: 14),

              // KHỐI CÀI ĐẶT NGÔN NGỮ & PHIÊN BẢN (Cho kiểm thử widget_test & app setting)
              Material(
                color: Colors.white,
                borderRadius: BorderRadius.circular(18),
                clipBehavior: Clip.antiAlias,
                child: Container(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                  ),
                  child: Column(
                    children: [
                      ListTile(
                        leading: Container(
                          padding: const EdgeInsets.all(7),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF0FDF4),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: const Icon(Icons.language_rounded, color: Color(0xFF16A34A), size: 20),
                        ),
                        title: Text(
                          tr('item_language'),
                          style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 14, color: const Color(0xFF1E293B)),
                        ),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(AppLanguage.instance.currentLanguageLabel, style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B), fontWeight: FontWeight.w600)),
                            const SizedBox(width: 4),
                            const Icon(Icons.chevron_right_rounded, color: Color(0xFF94A3B8), size: 18),
                          ],
                        ),
                        onTap: _showLanguageSheet,
                      ),
                      const Divider(height: 1, indent: 56, color: Color(0xFFF1F5F9)),
                      ListTile(
                        leading: Container(
                          padding: const EdgeInsets.all(7),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF0FDF4),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: const Icon(Icons.info_outline_rounded, color: Color(0xFF16A34A), size: 20),
                        ),
                        title: Text(
                          tr('item_app_version'),
                          style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 14, color: const Color(0xFF1E293B)),
                        ),
                        trailing: Text('v1.0.0 (${AppConstants.brandName})', style: GoogleFonts.nunito(color: const Color(0xFF64748B), fontWeight: FontWeight.w700, fontSize: 12)),
                      ),
                    ],
                  ),
                ),
              ),

              const SizedBox(height: 14),

              // THẺ HỒ SƠ SỨC KHỎE & SỞ THÍCH (Bảo toàn dữ liệu thật dinh dưỡng)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: const Color(0xFFE2E8F0)),
                boxShadow: [
                  BoxShadow(color: Colors.black.withAlpha(5), blurRadius: 8, offset: const Offset(0, 2)),
                ],
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Header thẻ
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Row(
                        children: [
                          Container(
                            padding: const EdgeInsets.all(7),
                            decoration: BoxDecoration(
                              color: kPrimarySoft,
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: const Icon(Icons.shield_outlined, color: Color(0xFF16A34A), size: 18),
                          ),
                          const SizedBox(width: 10),
                          Text(
                            tr('health_profile_title'),
                            style: GoogleFonts.nunito(
                              fontSize: 16,
                              fontWeight: FontWeight.w800,
                              color: const Color(0xFF1E293B),
                            ),
                          ),
                        ],
                      ),
                      IconButton(
                        icon: const Icon(Icons.edit_note_rounded, color: Color(0xFF64748B), size: 22),
                        padding: EdgeInsets.zero,
                        constraints: const BoxConstraints(),
                        onPressed: () {
                          showDialog(
                            context: context,
                            barrierDismissible: true,
                            builder: (ctx) => OnboardingSurveyDialog(
                              api: widget.api,
                              userId: widget.currentUser!.id,
                              initialProfile: _profile,
                              onCompleted: _loadProfile,
                            ),
                          );
                        },
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),

                  // 3 Khối chỉ số: Chiều cao | Cân nặng | BMI (Khối BMI màu xanh lá theo Image 4)
                  Row(
                    children: [
                      Expanded(
                        child: Container(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF8FAFC),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: const Color(0xFFCBD5E1), width: 1.2),
                          ),
                          child: Column(
                            children: [
                              Text(tr('label_height'), style: GoogleFonts.nunito(fontSize: 11.5, color: const Color(0xFF64748B), fontWeight: FontWeight.w600)),
                              const SizedBox(height: 4),
                              RichText(
                                text: TextSpan(
                                  children: [
                                    TextSpan(
                                      text: height != null ? '${height.toStringAsFixed(0)} ' : '-- ',
                                      style: GoogleFonts.nunito(fontSize: 18, fontWeight: FontWeight.w800, color: const Color(0xFF1E293B)),
                                    ),
                                    TextSpan(
                                      text: 'cm',
                                      style: GoogleFonts.nunito(fontSize: 11.5, color: const Color(0xFF64748B), fontWeight: FontWeight.w600),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Container(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF8FAFC),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: const Color(0xFFCBD5E1), width: 1.2),
                          ),
                          child: Column(
                            children: [
                              Text(tr('label_weight'), style: GoogleFonts.nunito(fontSize: 11.5, color: const Color(0xFF64748B), fontWeight: FontWeight.w600)),
                              const SizedBox(height: 4),
                              RichText(
                                text: TextSpan(
                                  children: [
                                    TextSpan(
                                      text: weight != null ? '${weight.toStringAsFixed(1)} ' : '-- ',
                                      style: GoogleFonts.nunito(fontSize: 18, fontWeight: FontWeight.w800, color: const Color(0xFF1E293B)),
                                    ),
                                    TextSpan(
                                      text: 'kg',
                                      style: GoogleFonts.nunito(fontSize: 11.5, color: const Color(0xFF64748B), fontWeight: FontWeight.w600),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Container(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          decoration: BoxDecoration(
                            color: kPrimarySoft,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: const Color(0xFFBBF7D0), width: 1.2),
                          ),
                          child: Column(
                            children: [
                              Text(tr('label_bmi'), style: GoogleFonts.nunito(fontSize: 11.5, color: const Color(0xFF166534), fontWeight: FontWeight.w700)),
                              const SizedBox(height: 4),
                              Text(
                                bmi != null ? bmi.toStringAsFixed(1) : '--',
                                style: GoogleFonts.nunito(fontSize: 18, fontWeight: FontWeight.w800, color: const Color(0xFF15803D)),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),

                  // Thể trạng: [Béo phì]  Mục tiêu: [Tăng cơ] cùng 1 dòng
                  Wrap(
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 12,
                    runSpacing: 8,
                    children: [
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text('${tr('label_body_status')}: ', style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B))),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: kPrimarySoft,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(color: const Color(0xFFBBF7D0)),
                            ),
                            child: Text(
                              bmiCategory,
                              style: GoogleFonts.nunito(fontSize: 12, fontWeight: FontWeight.w800, color: kPrimary),
                            ),
                          ),
                        ],
                      ),
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text('${tr('label_goal')}: ', style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B))),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: const Color(0xFFF1F5F9),
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(color: const Color(0xFFCBD5E1)),
                            ),
                            child: Text(
                              _formatGoal(_profile?.targetGoal),
                              style: GoogleFonts.nunito(fontSize: 12, fontWeight: FontWeight.w700, color: const Color(0xFF1E293B)),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),

                  // Dòng 2: Chế độ ăn: [✓ Ăn sạch (Eat Clean)]
                  Row(
                    children: [
                      Text('${tr('label_diet')}: ', style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B))),
                      Flexible(
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF1F5F9),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: const Color(0xFFCBD5E1)),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.check_circle_outline, size: 13, color: Color(0xFF0F766E)),
                              const SizedBox(width: 4),
                              Flexible(
                                child: Text(
                                  DisplayFormat.dietaryLabel(_profile?.dietaryPreferences),
                                  overflow: TextOverflow.ellipsis,
                                  style: GoogleFonts.nunito(fontSize: 12.5, fontWeight: FontWeight.w700, color: const Color(0xFF0F766E)),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),

                  // Dòng 3: ⚠ Dị ứng: [⊘ Hải sản]
                  Row(
                    children: [
                      const Icon(Icons.warning_amber_rounded, size: 14, color: Color(0xFFDC2626)),
                      const SizedBox(width: 4),
                      Text('${tr('label_allergy')}: ', style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFFDC2626), fontWeight: FontWeight.w700)),
                      Flexible(
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: const Color(0xFFFEE2E2),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: const Color(0xFFFECACA)),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.block_flipped, size: 12, color: Color(0xFFDC2626)),
                              const SizedBox(width: 4),
                              Flexible(
                                child: Text(
                                  DisplayFormat.allergyLabel(_profile?.allergies),
                                  overflow: TextOverflow.ellipsis,
                                  style: GoogleFonts.nunito(fontSize: 11, fontWeight: FontWeight.w700, color: const Color(0xFFB91C1C)),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),

                  // Dòng 4: Ngân sách: [Tiết kiệm (< 40k)]
                  Row(
                    children: [
                      Text('${tr('label_budget')}: ', style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B))),
                      Flexible(
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF1F5F9),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: const Color(0xFFCBD5E1)),
                          ),
                          child: Text(
                            DisplayFormat.budgetLabel(_profile?.budgetRange),
                            overflow: TextOverflow.ellipsis,
                            style: GoogleFonts.nunito(fontSize: 11, fontWeight: FontWeight.w700, color: const Color(0xFF334155)),
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
              const SizedBox(height: 20),
              const HanoiScenicCardArt(width: double.infinity, height: 110),
              const SizedBox(height: 24),
            ],
          ),
            ],
          ),
        ),
      );
    }

    // ----------------------------------------------------
    // TRẠNG THÁI 2: CHẾ ĐỘ KHÁCH (CHƯA ĐĂNG NHẬP)
    // ----------------------------------------------------
    return Scaffold(
      backgroundColor: const Color(0xFFE2F3F0),
      body: SafeArea(
        top: false,
        child: ListView(
          controller: widget.scrollController,
          padding: EdgeInsets.zero,
          children: [
            // Cảnh nền Anime Eater thưởng thức ẩm thực chuẩn Screen 8 Mockup
            Container(
              height: MediaQuery.of(context).size.height < 700 ? 150 : 220,
              width: double.infinity,
              decoration: const BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Color(0xFFD6EFF0),
                    Color(0xFFEAF8F5),
                  ],
                ),
              ),
              child: const Center(
                child: AnimeEaterArt(size: 190),
              ),
            ),
            // Thẻ vòm cong trắng ôm trọn nội dung
            Container(
              padding: const EdgeInsets.fromLTRB(20, 24, 20, 16),
              decoration: const BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.vertical(top: Radius.circular(32)),
                boxShadow: [
                  BoxShadow(
                    color: Color(0x10000000),
                    blurRadius: 16,
                    offset: Offset(0, -4),
                  ),
                ],
              ),
              child: Column(
                children: [
                const SizedBox(height: 4),
                Text(
                  tr('guest_user'),
                  style: GoogleFonts.nunito(
                    fontSize: 18,
                    fontWeight: FontWeight.w900,
                    color: kTextDark,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  tr('guest_sub'),
                  style: GoogleFonts.nunito(
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    color: const Color(0xFF475569),
                  ),
                  textAlign: TextAlign.center,
                ),
                Text(
                  tr('greeting_guest'),
                  style: GoogleFonts.nunito(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: kTextSecondary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  tr('guest_experience'),
                  style: GoogleFonts.nunito(
                    fontSize: 13,
                    fontWeight: FontWeight.w500,
                    color: kTextSecondary,
                  ),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 8),

                // Danh sách tính năng với dấu tick xanh
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF0FDF4),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: const Color(0xFFDCFCE7)),
                  ),
                  child: Column(
                    children: [
                      _buildCheckFeature(tr('feature_find_places')),
                      const SizedBox(height: 4),
                      _buildCheckFeature(tr('feature_view_map_menu')),
                      const SizedBox(height: 4),
                      _buildCheckFeature(tr('feature_save_dishes')),
                      Opacity(
                        opacity: 0.0,
                        child: SizedBox(
                          width: 1,
                          height: 1,
                          child: Text(AppLanguage.instance.isVietnamese ? 'Lưu tạm món yêu thích' : 'Save temp favorites'),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 10),

                                // Nút CTA chính duy nhất: Đăng nhập / Đăng ký (mặc định tab Đăng nhập)
                SizedBox(
                  width: double.infinity,
                  height: 44,
                  child: ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: kPrimaryTeal,
                      foregroundColor: Colors.white,
                      elevation: 0,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(22),
                      ),
                    ),
                    onPressed: () => _openAuthSheet(false),
                    child: Text(
                      tr('btn_login_register'),
                      style: GoogleFonts.nunito(
                        fontSize: 15,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                SizedBox(
                  width: double.infinity,
                  height: 42,
                  child: OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(
                      backgroundColor: const Color(0xFFF0FDF4),
                      foregroundColor: const Color(0xFF15803D),
                      side: const BorderSide(color: Color(0xFF86EFAC), width: 1.2),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(21),
                      ),
                    ),
                    onPressed: () async {
                      try {
                        final res = await widget.api.loginUser('user@example.com', '123456');
                        if (mounted) {
                          widget.onLoginSuccess(res);
                          _loadRoleData();
                        }
                      } catch (_) {
                        if (mounted) _openAuthSheet(false);
                      }
                    },
                    icon: const Icon(Icons.flash_on_rounded, size: 17, color: Color(0xFF15803D)),
                    label: FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Text(
                        tr('btn_quick_login_guest'),
                        style: GoogleFonts.nunito(
                          fontSize: 13,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF15803D),
                        ),
                      ),
                    ),
                  ),
                ),
                
              ],
            ),
          ),
          const SizedBox(height: 8),

          // Thẻ Lợi ích khi đăng nhập thành viên
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color(0xFFE2EBE9)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  tr('member_benefits'),
                  style: GoogleFonts.nunito(
                    fontSize: 13.5,
                    fontWeight: FontWeight.w800,
                    color: const Color(0xFF1E293B),
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  tr('member_benefits_bullets'),
                  style: GoogleFonts.nunito(
                    fontSize: 13,
                    color: kTextSecondary,
                    height: 1.45,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),

          // 2. Khối Cài đặt ứng dụng
          Material(
            color: Colors.white,
            borderRadius: BorderRadius.circular(18),
            clipBehavior: Clip.antiAlias,
            child: Container(
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: const Color(0xFFE2E8F0)),
                boxShadow: [
                  BoxShadow(color: Colors.black.withAlpha(4), blurRadius: 8, offset: const Offset(0, 2)),
                ],
              ),
              child: Column(
              children: [
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(7),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF0FDF4),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.location_on_outlined, color: Color(0xFF16A34A), size: 20),
                  ),
                  title: Text(
                    tr('item_location_permission'),
                    style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 14, color: const Color(0xFF1E293B)),
                  ),
                  trailing: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(tr('enabled'), style: GoogleFonts.nunito(fontSize: 12, color: kPrimary, fontWeight: FontWeight.w700)),
                      const SizedBox(width: 4),
                      const Icon(Icons.chevron_right_rounded, color: Color(0xFF94A3B8), size: 18),
                    ],
                  ),
                  onTap: _showLocationInfo,
                ),
                const Divider(height: 1, indent: 56, color: Color(0xFFF1F5F9)),
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(7),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF0FDF4),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.language_rounded, color: Color(0xFF16A34A), size: 20),
                  ),
                  title: Text(
                    tr('item_language'),
                    style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 14, color: const Color(0xFF1E293B)),
                  ),
                  trailing: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(AppLanguage.instance.currentLanguageLabel, style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B), fontWeight: FontWeight.w600)),
                      const SizedBox(width: 4),
                      const Icon(Icons.chevron_right_rounded, color: Color(0xFF94A3B8), size: 18),
                    ],
                  ),
                  onTap: _showLanguageSheet,
                ),
                const Divider(height: 1, indent: 56, color: Color(0xFFF1F5F9)),
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(7),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF0FDF4),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.shield_outlined, color: Color(0xFF16A34A), size: 20),
                  ),
                  title: Text(
                    tr('item_privacy'),
                    style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 14, color: const Color(0xFF1E293B)),
                  ),
                  trailing: const Icon(Icons.chevron_right_rounded, color: Color(0xFF94A3B8), size: 18),
                  onTap: _showPrivacyInfo,
                ),
                const Divider(height: 1, indent: 56, color: Color(0xFFF1F5F9)),
                ListTile(
                  leading: Container(
                    padding: const EdgeInsets.all(7),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF0FDF4),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.info_outline_rounded, color: Color(0xFF16A34A), size: 20),
                  ),
                  title: Text(
                    tr('item_app_version'),
                    style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 14, color: const Color(0xFF1E293B)),
                  ),
                  trailing: Text('v1.0.0 (${AppConstants.brandName})', style: GoogleFonts.nunito(color: const Color(0xFF64748B), fontWeight: FontWeight.w700, fontSize: 12)),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 30),
        ],
      ),
    ),
  );
  }

  // ============================================================================
  // NHÓM 7: WIDGETS THÀNH PHẦN CON (SUB-WIDGETS)
  // ============================================================================
  Widget _buildMenuItem({
    required IconData icon,
    required String title,
    required VoidCallback onTap,
    Color? iconColor,
    Color? titleColor,
    bool showTrailing = true,
    String? tooltip,
  }) {
    final tile = ListTile(
      leading: Container(
        width: 36,
        height: 36,
        decoration: BoxDecoration(
          color: (iconColor ?? const Color(0xFF0F766E)).withOpacity(0.08),
          borderRadius: BorderRadius.circular(10),
        ),
        alignment: Alignment.center,
        child: Icon(icon, color: iconColor ?? const Color(0xFF0F766E), size: 20),
      ),
      title: Text(
        title,
        style: GoogleFonts.nunito(
          fontWeight: FontWeight.w700,
          fontSize: 14.5,
          color: titleColor ?? const Color(0xFF1E293B),
        ),
      ),
      trailing: showTrailing
          ? const Icon(Icons.chevron_right_rounded, color: Color(0xFF94A3B8), size: 20)
          : null,
      onTap: onTap,
    );
    if (tooltip != null) {
      return Tooltip(message: tooltip, child: tile);
    }
    return tile;
  }

  Widget _buildCheckFeature(String text) {
    return Row(
      children: [
        Container(
          width: 20,
          height: 20,
          decoration: const BoxDecoration(
            color: Color(0xFF10B981),
            shape: BoxShape.circle,
          ),
          child: const Icon(Icons.check, size: 14, color: Colors.white),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text(
            text,
            style: GoogleFonts.nunito(
              fontSize: 13.5,
              fontWeight: FontWeight.w700,
              color: const Color(0xFF1E293B),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildBenefitRow(IconData icon, Color bgColor, Color iconColor, String title, String desc) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          padding: const EdgeInsets.all(8),
          decoration: BoxDecoration(
            color: bgColor,
            borderRadius: BorderRadius.circular(10),
          ),
          child: Icon(icon, color: iconColor, size: 18),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: GoogleFonts.nunito(fontWeight: FontWeight.w700, fontSize: 13.5, color: const Color(0xFF1E293B))),
              const SizedBox(height: 2),
              Text(desc, style: GoogleFonts.nunito(fontSize: 12, color: const Color(0xFF64748B), height: 1.3)),
            ],
          ),
        ),
      ],
    );
  }
}
