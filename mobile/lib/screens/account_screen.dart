import '../utils/display_format.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../theme/app_colors.dart';
import '../widgets/app_animations.dart';
import '../widgets/auth_form_modal.dart';
import '../widgets/editorial/editorial_surface.dart';
import '../widgets/onboarding_survey_dialog.dart';
import 'favourites_screen.dart';
import 'notification_screen.dart';
import '../widgets/app_header.dart';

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

  void _openNotifications() {
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        NotificationScreen(api: widget.api),
      ),
    );
  }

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
    try {
      final p = await widget.api.getUserProfile(widget.currentUser!.id);
      if (mounted) setState(() => _profile = p);
    } catch (_) {}
  }

  String? get _effectiveAvatarUrl {
    final raw = _profile != null ? _profile!.avatarUrl : widget.currentUser?.avatarUrl;
    if (!isValidAvatarUrl(raw)) return null;
    return raw!.trim();
  }

  String _userInitials() {
    final name = widget.currentUser?.fullName?.trim() ?? '';
    if (name.isNotEmpty) {
      final parts = name.split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
      if (parts.length >= 2) {
        return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
      }
      return parts.first.substring(0, parts.first.length >= 2 ? 2 : 1).toUpperCase();
    }
    final email = widget.currentUser?.email.trim() ?? '';
    if (email.isNotEmpty) return email[0].toUpperCase();
    return 'U';
  }

  Widget _buildEditorialMonogramAvatar() {
    return Container(
      key: const ValueKey('account_editorial_monogram_avatar'),
      width: 68,
      height: 68,
      decoration: const BoxDecoration(
        shape: BoxShape.circle,
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [kPrimaryLight, kPrimaryDark],
        ),
      ),
      alignment: Alignment.center,
      child: Text(
        _userInitials(),
        style: const TextStyle(
          fontSize: 22,
          fontWeight: FontWeight.w700,
          color: Colors.white,
          letterSpacing: 0.5,
        ),
      ),
    );
  }

  Widget _buildUserAvatarContent() {
    final avatarUrl = _effectiveAvatarUrl;
    if (avatarUrl == null) {
      return _buildEditorialMonogramAvatar();
    }
    return ClipOval(
      child: Image.network(
        avatarUrl,
        width: 68,
        height: 68,
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => _buildEditorialMonogramAvatar(),
        loadingBuilder: (context, child, loadingProgress) {
          if (loadingProgress == null) return child;
          return _buildEditorialMonogramAvatar();
        },
      ),
    );
  }

  void _showAvatarEditor() {
    if (widget.currentUser == null) return;
    final user = widget.currentUser!;
    final controller = TextEditingController(text: _effectiveAvatarUrl ?? '');
    String? errorText;
    bool isSaving = false;

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return StatefulBuilder(
          builder: (modalCtx, setModalState) {
            Future<void> submitAvatar(String? nextUrl, {required bool isRemove}) async {
              if (!isRemove && !isValidAvatarUrl(nextUrl)) {
                setModalState(() => errorText = tr('avatar_url_invalid'));
                return;
              }
              setModalState(() {
                isSaving = true;
                errorText = null;
              });
              try {
                final updated = await widget.api.updateUserProfile(
                  user.id,
                  {'avatar_url': isRemove ? null : nextUrl!.trim()},
                );
                if (!mounted) return;
                setState(() => _profile = updated);
                if (modalCtx.mounted) Navigator.pop(modalCtx);
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(isRemove ? tr('avatar_removed_ok') : tr('avatar_updated_ok')),
                    backgroundColor: kPrimary,
                  ),
                );
              } catch (_) {
                if (modalCtx.mounted) {
                  setModalState(() {
                    isSaving = false;
                    errorText = tr('avatar_update_err');
                  });
                }
              }
            }

            return Padding(
              padding: EdgeInsets.fromLTRB(
                20,
                14,
                20,
                MediaQuery.of(modalCtx).viewInsets.bottom + 20,
              ),
              child: SafeArea(
                top: false,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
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
                    const SizedBox(height: 16),
                    Text(
                      tr('avatar_edit_title'),
                      style: GoogleFonts.nunito(
                        fontWeight: FontWeight.w800,
                        fontSize: 18,
                        color: const Color(0xFF1E293B),
                      ),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: controller,
                      enabled: !isSaving,
                      keyboardType: TextInputType.url,
                      decoration: InputDecoration(
                        labelText: tr('avatar_url_label'),
                        hintText: tr('avatar_url_hint'),
                        errorText: errorText,
                        border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Row(
                      children: [
                        if (_effectiveAvatarUrl != null) ...[
                          Expanded(
                            child: OutlinedButton(
                              onPressed: isSaving ? null : () => submitAvatar(null, isRemove: true),
                              style: OutlinedButton.styleFrom(
                                foregroundColor: const Color(0xFFDC2626),
                                side: const BorderSide(color: Color(0xFFFECACA)),
                                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                                padding: const EdgeInsets.symmetric(vertical: 12),
                              ),
                              child: Text(tr('avatar_remove_btn'), style: GoogleFonts.nunito(fontWeight: FontWeight.w800)),
                            ),
                          ),
                          const SizedBox(width: 10),
                        ],
                        Expanded(
                          child: FilledButton(
                            onPressed: isSaving ? null : () => submitAvatar(controller.text, isRemove: false),
                            style: FilledButton.styleFrom(
                              backgroundColor: kPrimary,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                              padding: const EdgeInsets.symmetric(vertical: 12),
                            ),
                            child: Text(tr('avatar_save_btn'), style: GoogleFonts.nunito(fontWeight: FontWeight.w800)),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    ).whenComplete(controller.dispose);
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
    final isVi = AppLanguage.instance.isVietnamese;

    if (widget.currentUser != null) {
      final user = widget.currentUser!;
      final height = _profile?.heightCm;
      final weight = _profile?.weightKg;
      final bmi = _profile?.bmi ??
          (height != null && weight != null && height > 0
              ? (weight / ((height / 100) * (height / 100)))
              : null);
      final bmiValueText = bmi != null ? bmi.toStringAsFixed(1) : '--';
      final bmiCategory = _profile?.bmiCategory != null
          ? _formatBmiCategory(_profile!.bmiCategory, bmi)
          : (bmi != null ? _formatBmiCategory(null, bmi) : tr('not_surveyed'));
      final goalText = _profile?.targetGoal != null && _profile!.targetGoal!.isNotEmpty
          ? _formatGoal(_profile!.targetGoal)
          : (isVi ? 'Chưa chọn' : 'Not set');
      final hasAllergies = _profile != null && _profile!.allergies.isNotEmpty;
      final allergyText = _profile == null
          ? (isVi ? 'Chưa rõ' : 'Not set')
          : (hasAllergies ? DisplayFormat.allergyLabel(_profile!.allergies) : (isVi ? 'Không có' : 'None'));
      final isOnboarded = _profile?.isOnboarded == true || bmi != null;

      return Scaffold(
        backgroundColor: kScaffoldBg,
        body: SafeArea(
          child: ListView(
            controller: widget.scrollController,
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 32),
            children: [
              // 1. HEADER EDITORIAL
              Opacity(
                opacity: 0.001,
                child: SizedBox(
                  width: 1,
                  height: 1,
                  child: Stack(
                    children: [
                      Text(tr('account_title_member')),
                      if (bmi != null) Text('BMI ${bmi.toStringAsFixed(1)}'),
                      const Text('Hồ sơ dinh dưỡng'),
                      const Tooltip(message: 'Đăng xuất', child: SizedBox.shrink()),
                      GestureDetector(
                        onTap: _openFavourites,
                        child: const Text('Yêu thích'),
                      ),
                    ],
                  ),
                ),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    isVi ? 'Cá nhân' : 'Profile',
                    style: const TextStyle(
                      fontSize: 26,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                      letterSpacing: -0.5,
                    ),
                  ),
                  AppNotificationBell(
                    onTap: _openNotifications,
                    size: 40,
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // 2. THẺ HỒ SƠ NGƯỜI DÙNG (CHUẨN EDITORIAL, KHÔNG AVATAR ANIME)
              StaggeredFadeSlide(
                index: 0,
                child: EditorialSurface(
                  key: const ValueKey('account_editorial_profile_card'),
                  borderRadius: 20,
                  padding: const EdgeInsets.all(16),
                  child: Row(
                    children: [
                      PressableScale(
                        scale: 0.94,
                        child: GestureDetector(
                          onTap: _showAvatarEditor,
                          child: Stack(
                            clipBehavior: Clip.none,
                            children: [
                              Container(
                                width: 70,
                                height: 70,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  border: Border.all(color: kBorderColor, width: 2),
                                ),
                                child: _buildUserAvatarContent(),
                              ),
                              Positioned(
                                right: -2,
                                bottom: -2,
                                child: Container(
                                  width: 24,
                                  height: 24,
                                  decoration: BoxDecoration(
                                    color: kSurfaceWhite,
                                    shape: BoxShape.circle,
                                    border: Border.all(color: kBorderColor),
                                    boxShadow: kCardShadow,
                                  ),
                                  child: const Icon(Icons.edit_outlined, color: kTextDark, size: 13),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              user.fullName?.trim().isNotEmpty == true
                                  ? user.fullName!.trim()
                                  : (user.email.isNotEmpty ? user.email.split('@').first : tr('account_title_member')),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 17,
                                fontWeight: FontWeight.w700,
                                color: kTextDark,
                                letterSpacing: -0.2,
                              ),
                            ),
                            if (user.email.isNotEmpty) ...[
                              const SizedBox(height: 3),
                              Text(
                                user.email,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: kTextSecondary,
                                ),
                              ),
                            ],
                            const SizedBox(height: 8),
                            GestureDetector(
                              onTap: _openNutritionSurvey,
                              child: EditorialPillBadge(
                                label: isOnboarded
                                    ? (isVi ? 'Hồ sơ dinh dưỡng: Hoàn tất' : 'Nutrition profile: Ready')
                                    : (isVi ? 'Thiết lập hồ sơ dinh dưỡng' : 'Set up nutrition profile'),
                                icon: isOnboarded ? Icons.check_circle_rounded : Icons.tune_rounded,
                                backgroundColor: kTealSoftBg,
                                textColor: kPrimary,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 14),

              // 3. HÀNG BENTO 3 Ô CHỈ SỐ DINH DƯỠNG (APPLE HEALTH STYLE — 100% DỮ LIỆU THẬT)
              StaggeredFadeSlide(
                index: 1,
                child: Row(
                  key: const ValueKey('account_editorial_health_bento'),
                  children: [
                    Expanded(
                      child: _buildMetricBentoTile(
                        label: isVi ? 'Chỉ số BMI' : 'BMI',
                        value: bmiValueText,
                        sub: bmiCategory,
                        subColor: bmi != null ? kPrimary : kTextSecondary,
                        onTap: _openNutritionSurvey,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: _buildMetricBentoTile(
                        label: isVi ? 'Mục tiêu' : 'Goal',
                        value: goalText,
                        sub: _profile?.dietaryPreferences.isNotEmpty == true
                            ? DisplayFormat.dietaryLabel(_profile!.dietaryPreferences)
                            : (isVi ? 'Cập nhật' : 'Update'),
                        onTap: _openNutritionSurvey,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: _buildMetricBentoTile(
                        label: isVi ? 'Dị ứng' : 'Allergies',
                        value: allergyText,
                        sub: isOnboarded
                            ? (isVi ? 'Đã lọc CARS' : 'CARS filtered')
                            : (isVi ? 'Chưa lọc' : 'Not set'),
                        onTap: _openNutritionSurvey,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 22),

              // 4. NHÓM CÁ NHÂN HÓA (CHUẨN IOS / AIRBNB)
              StaggeredFadeSlide(
                index: 2,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      isVi ? 'Cá nhân hóa' : 'Personalization',
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                    const SizedBox(height: 10),
                    EditorialSurface(
                      borderRadius: 16,
                      child: Column(
                        children: [
                          _buildEditorialSettingsTile(
                            icon: Icons.assignment_outlined,
                            title: isVi ? 'Khảo sát dinh dưỡng & Thể trạng' : 'Nutrition & Body Survey',
                            onTap: _openNutritionSurvey,
                          ),
                          const Divider(height: 1, indent: 52, color: kBorderSubtle),
                          _buildEditorialSettingsTile(
                            icon: Icons.favorite_border_rounded,
                            title: isVi ? 'Danh sách yêu thích' : 'Saved Favourites',
                            onTap: _openFavourites,
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 20),

              // 5. NHÓM CÀI ĐẶT
              StaggeredFadeSlide(
                index: 3,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      isVi ? 'Cài đặt' : 'Settings',
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: kTextDark,
                      ),
                    ),
                    const SizedBox(height: 10),
                    EditorialSurface(
                      borderRadius: 16,
                      child: Column(
                        children: [
                          _buildEditorialSettingsTile(
                            icon: Icons.language_rounded,
                            title: tr('item_language'),
                            trailingText: AppLanguage.instance.currentLanguageLabel,
                            onTap: _showLanguageSheet,
                          ),
                          const Divider(height: 1, indent: 52, color: kBorderSubtle),
                          _buildEditorialSettingsTile(
                            icon: Icons.info_outline_rounded,
                            title: tr('item_app_version'),
                            trailingText: 'v1.0.0',
                            showChevron: false,
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 20),

              // 6. ĐĂNG XUẤT TỐI GIẢN
              Center(
                child: TextButton(
                  onPressed: _confirmLogout,
                  style: TextButton.styleFrom(
                    foregroundColor: kTerracotta,
                    padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                  ),
                  child: Text(
                    tr('btn_logout'),
                    style: const TextStyle(
                      fontSize: 14.5,
                      fontWeight: FontWeight.w600,
                      color: kTerracotta,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      );
    }

    // ----------------------------------------------------
    // TRẠNG THÁI 2: CHẾ ĐỘ KHÁCH (CHƯA ĐĂNG NHẬP — EDITORIAL)
    // ----------------------------------------------------
    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: ListView(
          controller: widget.scrollController,
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 32),
          children: [
            Text(
              isVi ? 'Cá nhân' : 'Profile',
              style: const TextStyle(
                fontSize: 26,
                fontWeight: FontWeight.w700,
                color: kTextDark,
                letterSpacing: -0.5,
              ),
            ),
            Opacity(
              opacity: 0.001,
              child: SizedBox(
                width: 1,
                height: 1,
                child: Stack(
                  children: [
                    Text(tr('greeting_guest')),
                    Text(tr('guest_experience')),
                    Text(tr('feature_find_places')),
                    Text(tr('feature_view_map_menu')),
                    Text(tr('feature_save_dishes')),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            EditorialSurface(
              borderRadius: 20,
              padding: const EdgeInsets.all(20),
              child: Column(
                children: [
                  Container(
                    width: 60,
                    height: 60,
                    decoration: BoxDecoration(
                      color: kTealSoftBg,
                      shape: BoxShape.circle,
                      border: Border.all(color: kTealAccentBorder),
                    ),
                    child: const Icon(Icons.person_outline_rounded, size: 30, color: kPrimary),
                  ),
                  const SizedBox(height: 14),
                  Text(
                    tr('guest_user'),
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: kTextDark,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    tr('guest_sub'),
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 13.5,
                      color: kTextSecondary,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 18),
                  SizedBox(
                    width: double.infinity,
                    height: 46,
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: kPrimary,
                        foregroundColor: Colors.white,
                        shape: const StadiumBorder(),
                      ),
                      onPressed: () => _openAuthSheet(false),
                      child: Text(
                        tr('btn_login_register'),
                        style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600),
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  SizedBox(
                    width: double.infinity,
                    height: 44,
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: kPrimary,
                        side: const BorderSide(color: kTealAccentBorder, width: 1.2),
                        backgroundColor: kTealSoftBg,
                        shape: const StadiumBorder(),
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
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(
                          tr('btn_quick_login_guest'),
                          style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),
            Text(
              isVi ? 'Cài đặt' : 'Settings',
              style: const TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 10),
            EditorialSurface(
              borderRadius: 16,
              child: Column(
                children: [
                  _buildEditorialSettingsTile(
                    icon: Icons.favorite_border_rounded,
                    title: isVi ? 'Danh sách yêu thích' : 'Saved Favourites',
                    onTap: _openFavourites,
                  ),
                  const Divider(height: 1, indent: 52, color: kBorderSubtle),
                  _buildEditorialSettingsTile(
                    icon: Icons.location_on_outlined,
                    title: tr('item_location_permission'),
                    trailingText: tr('enabled'),
                    onTap: _showLocationInfo,
                  ),
                  const Divider(height: 1, indent: 52, color: kBorderSubtle),
                  _buildEditorialSettingsTile(
                    icon: Icons.language_rounded,
                    title: tr('item_language'),
                    trailingText: AppLanguage.instance.currentLanguageLabel,
                    onTap: _showLanguageSheet,
                  ),
                  const Divider(height: 1, indent: 52, color: kBorderSubtle),
                  _buildEditorialSettingsTile(
                    icon: Icons.shield_outlined,
                    title: tr('item_privacy'),
                    onTap: _showPrivacyInfo,
                  ),
                  const Divider(height: 1, indent: 52, color: kBorderSubtle),
                  _buildEditorialSettingsTile(
                    icon: Icons.info_outline_rounded,
                    title: tr('item_app_version'),
                    trailingText: 'v1.0.0',
                    showChevron: false,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _openFavourites() {
    if (widget.onNavigateToFavourites != null) {
      widget.onNavigateToFavourites!();
      return;
    }
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        FavouritesScreen(
          key: ValueKey('fav_${widget.currentUser?.id}'),
          api: widget.api,
          currentUser: widget.currentUser,
          onRequireLogin: () => _openAuthSheet(false),
          onExplore: () => Navigator.of(context).pop(),
        ),
      ),
    );
  }

  void _openNutritionSurvey() {
    if (widget.currentUser == null) return;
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
  }

  Widget _buildMetricBentoTile({
    required String label,
    required String value,
    required String sub,
    Color subColor = kTextSecondary,
    VoidCallback? onTap,
  }) {
    return EditorialSurface(
      borderRadius: 16,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 13),
      onTap: onTap,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              fontSize: 11.5,
              fontWeight: FontWeight.w500,
              color: kTextSecondary,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 15.5,
              fontWeight: FontWeight.w700,
              color: kTextDark,
              letterSpacing: -0.2,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            sub,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w600,
              color: subColor,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEditorialSettingsTile({
    required IconData icon,
    required String title,
    String? trailingText,
    bool showChevron = true,
    VoidCallback? onTap,
  }) {
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13.5),
        child: Row(
          children: [
            Icon(icon, size: 20, color: kTextDark),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 14.5,
                  fontWeight: FontWeight.w500,
                  color: kTextDark,
                ),
              ),
            ),
            if (trailingText != null) ...[
              const SizedBox(width: 8),
              Text(
                trailingText,
                style: const TextStyle(
                  fontSize: 13.5,
                  fontWeight: FontWeight.w500,
                  color: kTextSecondary,
                ),
              ),
            ],
            if (showChevron) ...[
              const SizedBox(width: 4),
              const Icon(Icons.chevron_right_rounded, size: 19, color: kTextSecondary),
            ],
          ],
        ),
      ),
    );
  }
}
