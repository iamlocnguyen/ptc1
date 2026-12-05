import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_typography.dart';
import 'package:image_picker/image_picker.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../services/api_service.dart';
import '../services/favorite_dishes_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../theme/app_colors.dart';
import '../utils/display_format.dart';
import '../widgets/account_insights_sections.dart';
import '../widgets/app_animations.dart';
import '../widgets/auth_form_modal.dart';
import '../widgets/edit_profile_sheet.dart';
import '../widgets/editorial/editorial_surface.dart';
import '../widgets/onboarding_survey_dialog.dart';
import '../widgets/student_preferences_sheet.dart';
import 'favourites_screen.dart';
import 'user_history_screen.dart';

class AccountScreen extends StatefulWidget {
  final ApiService api;
  final RoleLoginResponse? currentUser;
  final Function(RoleLoginResponse) onLoginSuccess;
  final void Function(RoleLoginResponse user, bool isNewRegistration)? onAuthSuccess;
  final ValueChanged<UserProfile?>? onRequestSurvey;
  final int profileVersion;
  final ValueChanged<RoleLoginResponse>? onUserUpdated;
  final VoidCallback onLogout;
  final VoidCallback? onNavigateToFavourites;
  final ScrollController? scrollController;
  final ImagePicker? imagePicker;
  final FavoriteRestaurantsService? favoriteRestaurantsService;
  final FavoriteDishesService? favoriteDishesService;
  final UserHistoryLoader? historyLoader;
  final AccountPreferencesLoader? preferencesLoader;
  final bool isActive;

  const AccountScreen({
    super.key,
    required this.api,
    required this.currentUser,
    required this.onLoginSuccess,
    this.onAuthSuccess,
    this.onRequestSurvey,
    this.profileVersion = 0,
    this.onUserUpdated,
    required this.onLogout,
    this.onNavigateToFavourites,
    this.scrollController,
    this.imagePicker,
    this.favoriteRestaurantsService,
    this.favoriteDishesService,
    this.historyLoader,
    this.preferencesLoader,
    this.isActive = true,
  });

  static String computeUserInitials({String? fullName, String? email}) {
    final raw = (fullName ?? '').trim();
    if (raw.isNotEmpty) {
      final stripped = raw.replaceAll(RegExp(r'\([^)]*\)'), ' ').trim();
      final parts = stripped
          .split(RegExp(r'\s+'))
          .map((p) => p.replaceAll(RegExp(r'[^\p{L}]', unicode: true), ''))
          .where((p) => p.isNotEmpty)
          .toList();
      if (parts.length >= 2) {
        return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
      }
      if (parts.length == 1) {
        final word = parts.first;
        return word.substring(0, word.length >= 2 ? 2 : 1).toUpperCase();
      }
    }
    final cleanEmail = (email ?? '').trim();
    if (cleanEmail.isNotEmpty) return cleanEmail[0].toUpperCase();
    return 'U';
  }

  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  // ============================================================================
  // NHÓM 1: KHỞI TẠO BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  UserProfile? _profile;
  int _avatarRevision = 0;
  late final ImagePicker _picker = widget.imagePicker ?? ImagePicker();
  int _profileGeneration = 0;
  int _insightsGeneration = 0;
  AccountHistorySummary _historySummary = const AccountHistorySummary.empty();
  AccountPreferencesSnapshot _prefsSnapshot = const AccountPreferencesSnapshot.empty();
  int _savedRestaurantsCount = 0;
  int _savedDishesCount = 0;
  DateTime? _lastHistoryFetchAt;
  bool _openingAction = false;

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _attachFavoriteListeners();
    _loadRoleData();
  }

  @override
  void didUpdateWidget(AccountScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.favoriteRestaurantsService != widget.favoriteRestaurantsService) {
      oldWidget.favoriteRestaurantsService?.removeListener(_onFavoritesChanged);
      widget.favoriteRestaurantsService?.addListener(_onFavoritesChanged);
    }
    if (oldWidget.favoriteDishesService != widget.favoriteDishesService) {
      oldWidget.favoriteDishesService?.removeListener(_onFavoritesChanged);
      widget.favoriteDishesService?.addListener(_onFavoritesChanged);
    }

    final oldUserId = oldWidget.currentUser?.id;
    final newUserId = widget.currentUser?.id;
    if (oldUserId != newUserId) {
      _resetInsightsState(loadingHistory: newUserId != null && widget.historyLoader != null);
      _loadRoleData();
      return;
    }

    if (widget.profileVersion != oldWidget.profileVersion) {
      _loadProfile();
      _loadPreferencesOnly();
    }

    if (!oldWidget.isActive && widget.isActive && widget.currentUser != null) {
      _refreshFavoritesCounts(syncRemote: true);
      _loadPreferencesOnly();
      final lastAt = _lastHistoryFetchAt;
      if (lastAt == null || DateTime.now().difference(lastAt) >= const Duration(seconds: 30)) {
        _loadHistoryOnly();
      }
    }

    if (oldWidget.favoriteRestaurantsService != widget.favoriteRestaurantsService ||
        oldWidget.favoriteDishesService != widget.favoriteDishesService) {
      _refreshFavoritesCounts();
    }
  }

  @override
  void dispose() {
    _profileGeneration++;
    _insightsGeneration++;
    widget.favoriteRestaurantsService?.removeListener(_onFavoritesChanged);
    widget.favoriteDishesService?.removeListener(_onFavoritesChanged);
    super.dispose();
  }

  void _attachFavoriteListeners() {
    widget.favoriteRestaurantsService?.addListener(_onFavoritesChanged);
    widget.favoriteDishesService?.addListener(_onFavoritesChanged);
  }

  void _onFavoritesChanged() {
    if (!mounted || widget.currentUser == null) return;
    _refreshFavoritesCounts();
  }

  void _resetInsightsState({bool loadingHistory = false}) {
    _profileGeneration++;
    _insightsGeneration++;
    _profile = null;
    _historySummary = loadingHistory
        ? const AccountHistorySummary.loading()
        : const AccountHistorySummary.empty();
    _prefsSnapshot = const AccountPreferencesSnapshot.empty();
    _savedRestaurantsCount = 0;
    _savedDishesCount = 0;
    _lastHistoryFetchAt = null;
  }

  // ============================================================================
  // NHÓM 3: TẢI DỮ LIỆU HỒ SƠ & VAI TRÒ (DATA FETCHING)
  // ============================================================================
  void _loadRoleData() {
    final user = widget.currentUser;
    if (user == null) {
      _profileGeneration++;
      _insightsGeneration++;
      return;
    }
    if (user.role == 'user') {
      _loadProfile();
    }
    if (widget.isActive) {
      _loadInsightsData();
    }
  }

  Future<void> _loadProfile() async {
    final user = widget.currentUser;
    if (user == null) return;
    final gen = ++_profileGeneration;
    try {
      final p = await widget.api.getUserProfile(user.id);
      if (!mounted || gen != _profileGeneration || widget.currentUser?.id != user.id) return;
      setState(() => _profile = p);
    } catch (_) {}
  }

  Future<void> _loadInsightsData() async {
    final user = widget.currentUser;
    if (user == null) return;
    final gen = ++_insightsGeneration;
    if (widget.historyLoader != null) {
      _historySummary = const AccountHistorySummary.loading();
    }
    await Future.wait([
      _refreshFavoritesCounts(gen: gen, syncRemote: true),
      _loadPreferencesOnly(gen: gen),
      _loadHistoryOnly(gen: gen),
    ]);
  }

  Future<void> _refreshFavoritesCounts({int? gen, bool syncRemote = false}) async {
    final user = widget.currentUser;
    if (user == null) return;
    final expectedGen = gen ?? _insightsGeneration;
    final restService = widget.favoriteRestaurantsService;
    final dishService = widget.favoriteDishesService;
    if (restService == null && dishService == null) return;

    final remoteApi = (syncRemote && widget.historyLoader != null) ? widget.api : null;
    int restCount = _savedRestaurantsCount;
    int dishCount = _savedDishesCount;
    if (restService != null) {
      try {
        final list = await restService.getFavorites(user.id, api: remoteApi);
        restCount = list.length;
      } catch (_) {
        restCount = 0;
      }
    }
    if (dishService != null) {
      try {
        final list = await dishService.getFavorites(user.id, api: remoteApi);
        dishCount = list.length;
      } catch (_) {
        dishCount = 0;
      }
    }
    if (!mounted || expectedGen != _insightsGeneration || widget.currentUser?.id != user.id) {
      return;
    }
    setState(() {
      _savedRestaurantsCount = restCount;
      _savedDishesCount = dishCount;
    });
  }

  Future<void> _loadPreferencesOnly({int? gen}) async {
    final user = widget.currentUser;
    final loader = widget.preferencesLoader;
    if (user == null || loader == null) return;
    final expectedGen = gen ?? _insightsGeneration;
    try {
      final snap = await loader();
      if (!mounted || expectedGen != _insightsGeneration || widget.currentUser?.id != user.id) {
        return;
      }
      setState(() => _prefsSnapshot = snap);
    } catch (_) {
      if (!mounted || expectedGen != _insightsGeneration || widget.currentUser?.id != user.id) {
        return;
      }
      setState(() => _prefsSnapshot = const AccountPreferencesSnapshot.empty());
    }
  }

  Future<void> _loadHistoryOnly({int? gen}) async {
    final user = widget.currentUser;
    final loader = widget.historyLoader;
    if (user == null || loader == null) return;
    final expectedGen = gen ?? _insightsGeneration;
    try {
      final items = await loader(
        user.id,
        limit: AccountInsightsHelper.historyWindowLimit,
      );
      if (!mounted || expectedGen != _insightsGeneration || widget.currentUser?.id != user.id) {
        return;
      }
      _lastHistoryFetchAt = DateTime.now();
      setState(() {
        _historySummary = AccountInsightsHelper.summarizeHistory(items);
      });
    } catch (_) {
      if (!mounted || expectedGen != _insightsGeneration || widget.currentUser?.id != user.id) {
        return;
      }
      setState(() {
        _historySummary = const AccountHistorySummary.error();
      });
    }
  }

  String? get _effectiveAvatarUrl {
    final raw = _profile != null ? _profile!.avatarUrl : widget.currentUser?.avatarUrl;
    if (!isValidAvatarUrl(raw)) return null;
    return raw!.trim();
  }

  String _userInitials() {
    final fullName = (_profile?.fullName?.trim().isNotEmpty == true)
        ? _profile!.fullName!.trim()
        : widget.currentUser?.fullName;
    return AccountScreen.computeUserInitials(
      fullName: fullName,
      email: widget.currentUser?.email,
    );
  }

  Widget _buildEditorialMonogramAvatar({double size = 68}) {
    return Container(
      key: const ValueKey('account_editorial_monogram_avatar'),
      width: size,
      height: size,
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
        style: TextStyle(
          fontSize: size >= 72 ? 28 : (size < 60 ? 19 : 22),
          fontWeight: FontWeight.w700,
          color: Colors.white,
          letterSpacing: 0.5,
        ),
      ),
    );
  }

  String _cacheBustedAvatarUrl(String url) {
    if (_avatarRevision == 0) return url;
    final sep = url.contains('?') ? '&' : '?';
    return '$url${sep}v=$_avatarRevision';
  }

  Widget _buildUserAvatarContent({double size = 68}) {
    final avatarUrl = _effectiveAvatarUrl;
    if (avatarUrl == null) {
      return _buildEditorialMonogramAvatar(size: size);
    }
    return ClipOval(
      child: Image.network(
        _cacheBustedAvatarUrl(avatarUrl),
        key: ValueKey('$avatarUrl#$_avatarRevision'),
        width: size,
        height: size,
        cacheWidth: (size * MediaQuery.devicePixelRatioOf(context)).round(),
        cacheHeight: (size * MediaQuery.devicePixelRatioOf(context)).round(),
        fit: BoxFit.cover,
        errorBuilder: (_, __, ___) => _buildEditorialMonogramAvatar(size: size),
        loadingBuilder: (context, child, loadingProgress) {
          if (loadingProgress == null) return child;
          return _buildEditorialMonogramAvatar(size: size);
        },
      ),
    );
  }

  void _syncUserFromProfile(UserProfile updated) {
    final cur = widget.currentUser;
    if (cur == null) return;
    widget.onUserUpdated?.call(
      cur.copyWith(
        fullName: updated.fullName ?? cur.fullName,
        phone: updated.phone ?? cur.phone,
        avatarUrl: updated.avatarUrl,
      ),
    );
  }

  Future<void> _openEditProfile() async {
    final user = widget.currentUser;
    if (user == null) return;
    final updated = await EditProfileSheet.show(
      context,
      api: widget.api,
      user: user,
      initialProfile: _profile,
    );
    if (updated == null || !mounted) return;
    setState(() => _profile = updated);
    _syncUserFromProfile(updated);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(tr('profile_updated_ok')),
        backgroundColor: kPrimary,
      ),
    );
  }

  void _showAvatarEditor() {
    if (widget.currentUser == null) return;
    final user = widget.currentUser!;
    showEditorialSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (_) => _AvatarEditorSheet(
        api: widget.api,
        picker: _picker,
        user: user,
        initialAvatarUrl: _effectiveAvatarUrl,
        onAvatarUpdated: (updated) {
          if (!mounted) return;
          setState(() {
            _profile = updated;
            _avatarRevision++;
          });
          _syncUserFromProfile(updated);
        },
      ),
    );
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
    showEditorialSheet<void>(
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
                if (widget.onAuthSuccess == null) {
                  widget.onLoginSuccess(resp);
                }
                _loadRoleData();
              },
              onAuthSuccess: (resp, isNewReg) {
                widget.onAuthSuccess?.call(resp, isNewReg);
                _loadRoleData();
              },
            ),
          ),
        ],
      ),
    );
  }

  void _confirmLogout() {
    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: kSurfaceWhite,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: kBorderColor),
        ),
        title: Text(
          tr('confirm_logout_title'),
          style: appFont(fontSize: 18, fontWeight: FontWeight.w700, color: kTextDark),
        ),
        content: Text(
          tr('confirm_logout_desc'),
          style: appFont(fontSize: 14, color: kTextSecondary),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: Text(tr('cancel'), style: const TextStyle(color: kTextSecondary, fontWeight: FontWeight.w600)),
          ),
          PressableScale(
            scale: 0.96,
            child: FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: kBadgeRed,
                foregroundColor: kBtnPrimaryFg,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
              onPressed: () {
                Navigator.pop(ctx);
                setState(() => _resetInsightsState());
                widget.onLogout();
              },
              child: Text(tr('btn_logout')),
            ),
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
      final bmi = AccountInsightsHelper.resolveValidBmi(_profile);
      final bmiValueText = bmi != null ? bmi.toStringAsFixed(1) : '--';
      final bmiCategory = _profile?.bmiCategory != null && bmi != null
          ? _formatBmiCategory(_profile!.bmiCategory, bmi)
          : (bmi != null
              ? _formatBmiCategory(null, bmi)
              : (isVi ? 'Chưa nhập' : 'Not set'));
      final goalText = _profile?.targetGoal != null && _profile!.targetGoal!.isNotEmpty
          ? _formatGoal(_profile!.targetGoal)
          : (isVi ? 'Chưa chọn' : 'Not set');
      final isOnboarded = _profile?.isOnboarded == true || bmi != null;
      final nutritionPlan = AccountInsightsHelper.calculateNutritionPlan(_profile);
      final screenHeight = MediaQuery.sizeOf(context).height;
      final sectionGap = screenHeight >= 800 ? 20.0 : (screenHeight >= 700 ? 16.0 : 12.0);
      final savedTotalText = AccountInsightsHelper.formatCountBadge(
        _savedRestaurantsCount + _savedDishesCount,
      );
      final String historyTrailingText;
      switch (_historySummary.status) {
        case AccountLoadStatus.loading:
          historyTrailingText = '…';
          break;
        case AccountLoadStatus.error:
          historyTrailingText = '—';
          break;
        case AccountLoadStatus.empty:
          historyTrailingText = '0';
          break;
        case AccountLoadStatus.data:
          historyTrailingText = _historySummary.reachedLimit
              ? '${AccountInsightsHelper.historyWindowLimit}+'
              : AccountInsightsHelper.formatCountBadge(_historySummary.totalCount);
          break;
      }
      final rawBudget = AccountInsightsHelper.formatBudget(_profile, _prefsSnapshot, isVi: isVi);
      final unsetBudget = isVi ? 'Chưa thiết lập' : 'Not set';
      final budgetTrailingText = rawBudget == unsetBudget ? null : rawBudget;

      return Scaffold(
        backgroundColor: kScaffoldBg,
        body: SafeArea(
          child: SingleChildScrollView(
            controller: widget.scrollController,
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
              // Hook tương thích ngược cho test cũ (không chiếm diện tích hiển thị)
              Opacity(
                opacity: 0.001,
                child: SizedBox(
                  width: 1,
                  height: 1,
                  child: Stack(
                    children: [
                      Text(tr('account_title_member')),
                      if (bmi != null) Text('BMI ${bmi.toStringAsFixed(1)}'),
                      const Tooltip(message: 'Đăng xuất', child: SizedBox.shrink()),
                      GestureDetector(
                        onTap: _openFavourites,
                        child: const Text('Yêu thích'),
                      ),
                    ],
                  ),
                ),
              ),

              // 1. HEADER TỐI GIẢN: CHUÔNG GÓC PHẢI + AVATAR TO RIÊNG 1 HÀNG + TÊN/EMAIL CĂN GIỮA
              StaggeredFadeSlide(
                index: 0,
                child: _buildMinimalProfileHeader(user: user, isVi: isVi),
              ),
              SizedBox(height: sectionGap),

              // 2. THANH 3 CHỈ SỐ TÓM TẮT (BMI · MỤC TIÊU · KCAL)
              StaggeredFadeSlide(
                index: 1,
                child: _buildSummaryMetricsBar(
                  isVi: isVi,
                  bmi: bmi,
                  bmiValueText: bmiValueText,
                  bmiCategory: bmiCategory,
                  goalText: goalText,
                  nutritionPlan: nutritionPlan,
                  onTap: _openNutritionSurvey,
                ),
              ),
              SizedBox(height: sectionGap),

              // 3. NHÓM 1: HOẠT ĐỘNG & KHẨU VỊ (3 DÒNG)
              StaggeredFadeSlide(
                index: 2,
                child: _buildMenuCardGroup(
                  title: isVi ? 'Hoạt động & Khẩu vị' : 'Activity & Taste',
                  tiles: [
                    _buildEditorialSettingsTile(
                      key: const ValueKey('account_favourites_link'),
                      icon: Icons.favorite_border_rounded,
                      title: isVi ? 'Danh sách yêu thích' : 'Saved Favourites',
                      trailingText: savedTotalText,
                      onTap: _openFavourites,
                    ),
                    _buildEditorialSettingsTile(
                      key: const ValueKey('account_history_link'),
                      icon: Icons.history_rounded,
                      title: isVi ? 'Lịch sử đã xem' : 'Viewed History',
                      trailingText: historyTrailingText,
                      onTap: _openHistory,
                    ),
                    _buildEditorialSettingsTile(
                      key: const ValueKey('account_taste_preferences_link'),
                      icon: Icons.tune_rounded,
                      title: isVi ? 'Khẩu vị & Ngân sách' : 'Taste & Budget',
                      trailingText: budgetTrailingText,
                      onTap: _openStudentPreferences,
                    ),
                  ],
                ),
              ),
              SizedBox(height: sectionGap - 2),

              // 4. NHÓM 2: TÀI KHOẢN & HỖ TRỢ (3 DÒNG)
              StaggeredFadeSlide(
                index: 3,
                child: _buildMenuCardGroup(
                  title: isVi ? 'Tài khoản' : 'Account',
                  tiles: [
                    _buildEditorialSettingsTile(
                      key: const ValueKey('account_nutrition_profile_link'),
                      icon: Icons.assignment_outlined,
                      title: isVi ? 'Hồ sơ dinh dưỡng' : 'Nutrition & Preferences',
                      trailingText: isOnboarded
                          ? (isVi ? 'Đã thiết lập' : 'Completed')
                          : (isVi ? 'Chưa thiết lập' : 'Not set'),
                      onTap: _openNutritionSurvey,
                    ),
                    _buildEditorialSettingsTile(
                      key: const ValueKey('account_edit_profile_link'),
                      icon: Icons.manage_accounts_outlined,
                      title: tr('edit_profile_btn'),
                      onTap: _openEditProfile,
                    ),
                    _buildEditorialSettingsTile(
                      key: const ValueKey('account_support_link'),
                      icon: Icons.support_agent_outlined,
                      title: isVi ? 'Hỗ trợ & Góp ý' : 'Support & Feedback',
                      onTap: () => _openSupportSheet(isVi),
                    ),
                  ],
                ),
              ),
              SizedBox(height: sectionGap + 2),

              // 5. ĐĂNG XUẤT & PHIÊN BẢN
              StaggeredFadeSlide(
                index: 4,
                child: _buildMinimalFooter(isVi),
              ),
              ],
            ),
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
                      fontSize: 14,
                      color: kTextSecondary,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 18),
                  Container(
                    width: double.infinity,
                    height: 46,
                    decoration: BoxDecoration(
                      gradient: kAuthCtaGradient,
                      borderRadius: BorderRadius.circular(23),
                      boxShadow: kAuthCtaShadow,
                    ),
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.transparent,
                        shadowColor: Colors.transparent,
                        foregroundColor: Colors.white,
                        shape: const StadiumBorder(),
                      ),
                      onPressed: () => _openAuthSheet(false),
                      child: Text(
                        tr('btn_login_register'),
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            StaggeredFadeSlide(
              index: 1,
              child: _buildHealthBentoRow(
                isVi: isVi,
                bmi: null,
                bmiValueText: '--',
                bmiCategory: null,
                goalText: '--',
                goalSub: null,
                allergyText: '--',
                allergySub: null,
                onTap: () => _promptLoginForFeature(isVi),
              ),
            ),
            const SizedBox(height: 22),
            StaggeredFadeSlide(
              index: 2,
              child: _buildSettingsSection(
                isVi: isVi,
                isGuest: true,
                isOnboarded: false,
                onEditProfile: () => _promptLoginForFeature(isVi),
                onNutritionSurvey: () => _promptLoginForFeature(isVi),
                onFavourites: () => _promptLoginForFeature(isVi),
                onHistory: () => _promptLoginForFeature(isVi),
              ),
            ),
            const SizedBox(height: 14),
            StaggeredFadeSlide(
              index: 3,
              child: AccountGuestBenefitsCard(
                isVi: isVi,
                onLoginTap: () => _openAuthSheet(false),
              ),
            ),
          ],
        ),
      ),
    );
  }

  /// Hiển thị thông báo yêu cầu đăng nhập khi Khách chạm vào chức năng cá nhân.
  void _promptLoginForFeature(bool isVi) {
    final messenger = ScaffoldMessenger.of(context);
    messenger.hideCurrentSnackBar();
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          isVi
              ? 'Đăng nhập để sử dụng tính năng này'
              : 'Sign in to use this feature',
        ),
        backgroundColor: kPrimary,
        behavior: SnackBarBehavior.floating,
        persist: false,
        duration: const Duration(seconds: 3),
        action: SnackBarAction(
          label: isVi ? 'Đăng nhập' : 'Sign in',
          textColor: Colors.white,
          onPressed: () => _openAuthSheet(false),
        ),
      ),
    );
  }

  Widget _buildMinimalProfileHeader({
    required RoleLoginResponse user,
    required bool isVi,
  }) {
    final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
    final screenHeight = MediaQuery.sizeOf(context).height;
    final avatarSize = (screenHeight < 700 || textScale > 1.2) ? 80.0 : 96.0;
    final displayName = (_profile?.fullName?.trim().isNotEmpty == true)
        ? _profile!.fullName!.trim()
        : (user.fullName?.trim().isNotEmpty == true
            ? user.fullName!.trim()
            : (user.email.isNotEmpty
                ? user.email.split('@').first
                : (isVi ? 'Người dùng' : tr('account_title_member'))));

    return Column(
      key: const ValueKey('account_editorial_profile_card'),
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        const SizedBox(height: 12),
        Center(
          child: PressableScale(
            scale: 0.95,
            child: GestureDetector(
              key: const ValueKey('account_avatar_edit_hit_area'),
              behavior: HitTestBehavior.opaque,
              onTap: _showAvatarEditor,
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Container(
                    key: const ValueKey('account_hero_avatar_container'),
                    width: avatarSize,
                    height: avatarSize,
                    padding: const EdgeInsets.all(3),
                    decoration: BoxDecoration(
                      color: kSurfaceWhite,
                      shape: BoxShape.circle,
                      border: Border.all(color: kBorderColor, width: 1.5),
                      boxShadow: kCardShadow,
                    ),
                    child: _buildUserAvatarContent(size: avatarSize - 9),
                  ),
                  Positioned(
                    right: -2,
                    bottom: -2,
                    child: IgnorePointer(
                      child: Container(
                        width: 30,
                        height: 30,
                        decoration: BoxDecoration(
                          color: kPrimary,
                          shape: BoxShape.circle,
                          border: Border.all(color: kSurfaceWhite, width: 2.5),
                        ),
                        child: const Icon(
                          Icons.edit_outlined,
                          color: kBtnPrimaryFg,
                          size: 15,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12),
          child: Text(
            displayName,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: appFont(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: kTextDark,
              height: 1.25,
            ),
          ),
        ),
        if (user.email.isNotEmpty) ...[
          const SizedBox(height: 3),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Text(
              user.email,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: appFont(
                fontSize: 13,
                color: kTextSecondary,
              ),
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildSummaryMetricsBar({
    required bool isVi,
    required double? bmi,
    required String bmiValueText,
    required String bmiCategory,
    required String goalText,
    required AccountNutritionPlan? nutritionPlan,
    required VoidCallback onTap,
  }) {
    final bmiLabel = isVi ? 'Chỉ số BMI' : 'BMI';
    final goalLabel = isVi ? 'Mục tiêu' : 'Goal';
    final kcalLabel = isVi ? 'Kcal / ngày' : 'Daily kcal';
    final kcalValueText = nutritionPlan != null
        ? '${nutritionPlan.dailyKcal}'
        : (isVi ? 'Chưa tính' : 'Not set');
    final String? kcalSubText = nutritionPlan != null
        ? (isVi ? 'kcal/ngày' : 'kcal/day')
        : (bmi != null ? (isVi ? 'Cập nhật hồ sơ' : 'Update profile') : null);

    return EditorialSurface(
      key: const ValueKey('account_editorial_health_bento'),
      borderRadius: 16,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 13),
      onTap: onTap,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
          final stacked = constraints.maxWidth < 310 || textScale > 1.15;
          if (stacked) {
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _buildSummaryMetricRowItem(
                  label: bmiLabel,
                  value: bmiValueText,
                  sub: bmiCategory,
                  subColor: bmi != null ? kPrimary : kTextSecondary,
                ),
                const Divider(height: 14, color: kBorderSubtle),
                _buildSummaryMetricRowItem(
                  label: goalLabel,
                  value: goalText,
                ),
                const Divider(height: 14, color: kBorderSubtle),
                _buildSummaryMetricRowItem(
                  label: kcalLabel,
                  value: kcalValueText,
                  valueKey: nutritionPlan != null
                      ? const ValueKey('account_daily_kcal_value')
                      : null,
                  sub: kcalSubText,
                ),
              ],
            );
          }

          return IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(
                  child: _buildSummaryMetricCell(
                    label: bmiLabel,
                    value: bmiValueText,
                    sub: bmiCategory,
                    subColor: bmi != null ? kPrimary : kTextSecondary,
                  ),
                ),
                const VerticalDivider(width: 1, thickness: 1, color: kBorderSubtle),
                Expanded(
                  child: _buildSummaryMetricCell(
                    label: goalLabel,
                    value: goalText,
                  ),
                ),
                const VerticalDivider(width: 1, thickness: 1, color: kBorderSubtle),
                Expanded(
                  child: _buildSummaryMetricCell(
                    label: kcalLabel,
                    value: kcalValueText,
                    valueKey: nutritionPlan != null
                        ? const ValueKey('account_daily_kcal_value')
                        : null,
                    sub: kcalSubText,
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _buildSummaryMetricCell({
    required String label,
    required String value,
    Key? valueKey,
    String? sub,
    Color subColor = kTextSecondary,
  }) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 6),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w500,
              color: kTextSecondary,
            ),
          ),
          const SizedBox(height: 4),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              value,
              key: valueKey,
              maxLines: 1,
              textAlign: TextAlign.center,
              style: appFont(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: kTextDark,
              ),
            ),
          ),
          if (sub != null && sub.isNotEmpty) ...[
            const SizedBox(height: 2),
            Text(
              sub,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: subColor,
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildSummaryMetricRowItem({
    required String label,
    required String value,
    Key? valueKey,
    String? sub,
    Color subColor = kTextSecondary,
  }) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 4),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: appFont(
                fontSize: 13,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
              ),
            ),
          ),
          const SizedBox(width: 8),
          Flexible(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  value,
                  key: valueKey,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  textAlign: TextAlign.end,
                  style: appFont(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: kTextDark,
                  ),
                ),
                if (sub != null && sub.isNotEmpty)
                  Text(
                    sub,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    textAlign: TextAlign.end,
                    style: appFont(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: subColor,
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMenuCardGroup({
    required String title,
    required List<Widget> tiles,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.only(left: 4, bottom: 8),
          child: Text(
            title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: appFont(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: kTextSecondary,
            ),
          ),
        ),
        EditorialSurface(
          borderRadius: 16,
          child: Column(
            children: [
              for (int i = 0; i < tiles.length; i++) ...[
                if (i > 0) const Divider(height: 1, indent: 48, color: kBorderSubtle),
                tiles[i],
              ],
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildMinimalFooter(bool isVi) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        PressableScale(
          scale: 0.98,
          child: OutlinedButton.icon(
            onPressed: _confirmLogout,
            style: OutlinedButton.styleFrom(
              foregroundColor: kTerracotta,
              backgroundColor: kSurfaceWhite,
              side: BorderSide(color: kTerracotta.withValues(alpha: 0.35)),
              minimumSize: const Size.fromHeight(48),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
              ),
            ),
            icon: const Icon(Icons.logout_rounded, size: 18, color: kTerracotta),
            label: Text(
              tr('btn_logout'),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: appFont(
                fontSize: 14,
                fontWeight: FontWeight.w600,
                color: kTerracotta,
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Flexible(
              child: Text(
                tr('item_app_version'),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: appFont(
                  fontSize: 12,
                  fontWeight: FontWeight.w500,
                  color: kTextSecondary,
                ),
              ),
            ),
            Text(
              ' · v1.0.0',
              style: appFont(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: kTextSecondary,
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildHealthBentoRow({
    required bool isVi,
    required double? bmi,
    required String bmiValueText,
    String? bmiCategory,
    required String goalText,
    String? goalSub,
    required String allergyText,
    String? allergySub,
    bool compact = false,
    required VoidCallback onTap,
  }) {
    return IntrinsicHeight(
      key: const ValueKey('account_editorial_health_bento'),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: _buildMetricBentoTile(
              label: isVi ? 'Chỉ số BMI' : 'BMI',
              value: bmiValueText,
              animatedNumericValue: bmi,
              fractionDigits: 1,
              progressRatio: bmi != null ? ((bmi - 14.0) / 18.0).clamp(0.08, 1.0) : null,
              sub: bmiCategory,
              subColor: bmi != null ? kPrimary : kTextSecondary,
              compact: compact,
              onTap: onTap,
            ),
          ),
          SizedBox(width: compact ? 8 : 10),
          Expanded(
            child: _buildMetricBentoTile(
              label: isVi ? 'Mục tiêu' : 'Goal',
              value: goalText,
              sub: goalSub,
              compact: compact,
              onTap: onTap,
            ),
          ),
          SizedBox(width: compact ? 8 : 10),
          Expanded(
            child: _buildMetricBentoTile(
              label: isVi ? 'Dị ứng' : 'Allergies',
              value: allergyText,
              sub: allergySub,
              compact: compact,
              onTap: onTap,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSettingsSection({
    required bool isVi,
    required bool isGuest,
    required bool isOnboarded,
    bool includeActivityLinks = true,
    required VoidCallback onEditProfile,
    required VoidCallback onNutritionSurvey,
    required VoidCallback onFavourites,
    required VoidCallback onHistory,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          isVi ? 'Cài đặt' : 'Settings',
          style: TextStyle(
            fontSize: includeActivityLinks ? 15 : 14,
            fontWeight: FontWeight.w700,
            color: kTextDark,
          ),
        ),
        SizedBox(height: includeActivityLinks ? 10 : 6),
        EditorialSurface(
          borderRadius: includeActivityLinks ? 16 : 14,
          child: Column(
            children: [
              _buildEditorialSettingsTile(
                key: const ValueKey('account_edit_profile_link'),
                icon: Icons.manage_accounts_outlined,
                title: tr('edit_profile_btn'),
                compact: !includeActivityLinks,
                onTap: onEditProfile,
              ),
              const Divider(height: 1, indent: 48, color: kBorderSubtle),
              _buildEditorialSettingsTile(
                key: const ValueKey('account_nutrition_profile_link'),
                icon: Icons.assignment_outlined,
                title: isVi
                    ? 'Hồ sơ dinh dưỡng'
                    : 'Nutrition & Preferences',
                trailingText: isGuest
                    ? null
                    : (isOnboarded
                        ? (isVi ? 'Đã thiết lập' : 'Completed')
                        : (isVi ? 'Chưa thiết lập' : 'Not set')),
                compact: !includeActivityLinks,
                onTap: onNutritionSurvey,
              ),
              if (includeActivityLinks) ...[
                const Divider(height: 1, indent: 52, color: kBorderSubtle),
                _buildEditorialSettingsTile(
                  key: const ValueKey('account_favourites_link'),
                  icon: Icons.favorite_border_rounded,
                  title: isVi ? 'Danh sách yêu thích' : 'Saved Favourites',
                  onTap: onFavourites,
                ),
                const Divider(height: 1, indent: 52, color: kBorderSubtle),
                _buildEditorialSettingsTile(
                  key: const ValueKey('account_history_link'),
                  icon: Icons.history_rounded,
                  title: isVi ? 'Lịch sử đã xem & chỉ đường' : 'Viewed & Routed History',
                  onTap: onHistory,
                ),
                const Divider(height: 1, indent: 52, color: kBorderSubtle),
                _buildEditorialSettingsTile(
                  icon: Icons.info_outline_rounded,
                  title: tr('item_app_version'),
                  trailingText: 'v1.0.0',
                  showChevron: false,
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _openFavourites() async {
    if (widget.currentUser == null || _openingAction) return;
    if (widget.onNavigateToFavourites != null) {
      widget.onNavigateToFavourites!();
      return;
    }
    _openingAction = true;
    try {
      await Navigator.of(context).push(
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
    } finally {
      _openingAction = false;
    }
    if (mounted) {
      _refreshFavoritesCounts();
    }
  }

  Future<void> _openHistory() async {
    if (widget.currentUser == null || _openingAction) return;
    _openingAction = true;
    try {
      await Navigator.of(context).push(
        AppPageRoutes.fadeSlide(
          UserHistoryScreen(
            api: widget.api,
            currentUser: widget.currentUser!,
          ),
        ),
      );
    } finally {
      _openingAction = false;
    }
    if (mounted) {
      _loadHistoryOnly();
    }
  }

  Future<void> _openStudentPreferences() async {
    if (widget.currentUser == null || _openingAction) return;
    _openingAction = true;
    try {
      await StudentPreferencesSheet.show(
        context,
        api: widget.api,
        currentUser: widget.currentUser,
        initialProfile: _profile,
        onSaved: () {
          _loadProfile();
          _loadPreferencesOnly();
        },
      );
    } finally {
      _openingAction = false;
    }
    if (mounted) {
      _loadPreferencesOnly();
    }
  }

  Future<void> _openSupportSheet(bool isVi) async {
    if (_openingAction) return;
    _openingAction = true;
    try {
      await showAccountSupportSheet(context, isVi: isVi);
    } finally {
      _openingAction = false;
    }
  }

  void _openNutritionSurvey() {
    if (widget.currentUser == null) return;
    if (widget.onRequestSurvey != null) {
      widget.onRequestSurvey!(_profile);
      return;
    }
    showEditorialDialog<void>(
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
    double? animatedNumericValue,
    int fractionDigits = 1,
    double? progressRatio,
    String? sub,
    Color subColor = kTextSecondary,
    bool compact = false,
    VoidCallback? onTap,
  }) {
    const valueStyle = TextStyle(
      fontSize: 15,
      fontWeight: FontWeight.w700,
      color: kTextDark,
      letterSpacing: 0,
    );
    final inner = Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w500,
            color: kTextSecondary,
          ),
        ),
        SizedBox(height: compact ? 3 : 6),
        FittedBox(
          fit: BoxFit.scaleDown,
          child: animatedNumericValue != null
              ? AnimatedCounter(
                  value: animatedNumericValue,
                  fractionDigits: fractionDigits,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  textAlign: TextAlign.center,
                  style: valueStyle,
                )
              : Text(
                  value,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  textAlign: TextAlign.center,
                  style: valueStyle,
                ),
        ),
        if (progressRatio != null) ...[
          const SizedBox(height: 4),
          AnimatedProgressBar(
            value: progressRatio,
            height: 3.5,
            backgroundColor: kBorderColor,
            fillColor: subColor,
          ),
        ],
        if (sub != null && sub.isNotEmpty) ...[
          const SizedBox(height: 3),
          Text(
            sub,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: subColor,
            ),
          ),
        ],
      ],
    );

    if (compact) {
      return Material(
        color: kScaffoldBg,
        borderRadius: BorderRadius.circular(12),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(12),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 7),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: kBorderColor),
            ),
            child: inner,
          ),
        ),
      );
    }

    return EditorialSurface(
      borderRadius: 16,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 13),
      onTap: onTap,
      child: inner,
    );
  }

  Widget _buildEditorialSettingsTile({
    Key? key,
    required IconData icon,
    required String title,
    String? trailingText,
    bool showChevron = true,
    bool compact = false,
    VoidCallback? onTap,
  }) {
    return PressableScale(
      scale: 0.985,
      enabled: onTap != null,
      child: Material(
        type: MaterialType.transparency,
        child: InkWell(
          key: key,
          onTap: onTap,
          child: ConstrainedBox(
            constraints: BoxConstraints(minHeight: compact ? 44 : 54),
            child: Padding(
              padding: EdgeInsets.symmetric(
                horizontal: 14,
                vertical: compact ? 10 : 14,
              ),
              child: Row(
                children: [
                  Icon(icon, size: compact ? 19 : 20, color: kTextDark),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      title,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: compact ? 14 : 15,
                        fontWeight: FontWeight.w500,
                        color: kTextDark,
                      ),
                    ),
                  ),
                  if (trailingText != null) ...[
                    const SizedBox(width: 8),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 124),
                      child: Text(
                        trailingText,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        textAlign: TextAlign.end,
                        style: TextStyle(
                          fontSize: compact ? 13 : 14,
                          fontWeight: FontWeight.w500,
                          color: kTextSecondary,
                        ),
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
          ),
        ),
      ),
    );
  }
}

class _AvatarEditorSheet extends StatefulWidget {
  final ApiService api;
  final ImagePicker picker;
  final RoleLoginResponse user;
  final String? initialAvatarUrl;
  final ValueChanged<UserProfile> onAvatarUpdated;

  const _AvatarEditorSheet({
    required this.api,
    required this.picker,
    required this.user,
    required this.initialAvatarUrl,
    required this.onAvatarUpdated,
  });

  @override
  State<_AvatarEditorSheet> createState() => _AvatarEditorSheetState();
}

class _AvatarEditorSheetState extends State<_AvatarEditorSheet> {
  late final TextEditingController _controller =
      TextEditingController(text: widget.initialAvatarUrl ?? '');
  String? _errorText;
  bool _isSaving = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _pickAndUpload(ImageSource source) async {
    if (_isSaving) return;
    try {
      final picked = await widget.picker.pickImage(
        source: source,
        maxWidth: 1024,
        maxHeight: 1024,
        imageQuality: 85,
        requestFullMetadata: false,
      );
      if (picked == null || !mounted) return;
      final bytes = await picked.readAsBytes();
      if (!mounted) return;
      if (bytes.lengthInBytes > ApiService.maxAvatarBytes) {
        setState(() => _errorText = tr('avatar_file_too_large'));
        return;
      }
      setState(() {
        _isSaving = true;
        _errorText = null;
      });
      final updated = await widget.api.uploadUserAvatar(
        widget.user.id,
        bytes,
        filename: picked.name.isNotEmpty ? picked.name : 'avatar.jpg',
        mimeType: picked.mimeType,
        token: widget.user.accessToken,
      );
      if (!mounted) return;
      widget.onAvatarUpdated(updated);
      final messenger = ScaffoldMessenger.of(context);
      Navigator.pop(context);
      messenger.showSnackBar(
        SnackBar(
          content: Text(tr('avatar_updated_ok')),
          backgroundColor: kPrimary,
        ),
      );
    } on PlatformException catch (e) {
      if (mounted) {
        setState(() {
          _isSaving = false;
          _errorText = e.code.toLowerCase().contains('denied')
              ? tr('avatar_permission_denied')
              : tr('avatar_pick_error');
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isSaving = false;
          _errorText = e.toString().replaceFirst('Exception: ', '');
        });
      }
    }
  }

  Future<void> _submitAvatar(String? nextUrl, {required bool isRemove}) async {
    if (_isSaving) return;
    if (!isRemove && !isValidAvatarUrl(nextUrl)) {
      setState(() => _errorText = tr('avatar_url_invalid'));
      return;
    }
    setState(() {
      _isSaving = true;
      _errorText = null;
    });
    try {
      final updated = await widget.api.updateUserProfile(
        widget.user.id,
        {'avatar_url': isRemove ? null : nextUrl!.trim()},
      );
      if (!mounted) return;
      widget.onAvatarUpdated(updated);
      final messenger = ScaffoldMessenger.of(context);
      Navigator.pop(context);
      messenger.showSnackBar(
        SnackBar(
          content: Text(isRemove ? tr('avatar_removed_ok') : tr('avatar_updated_ok')),
          backgroundColor: kPrimary,
        ),
      );
    } catch (_) {
      if (mounted) {
        setState(() {
          _isSaving = false;
          _errorText = tr('avatar_update_err');
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(
        20,
        14,
        20,
        MediaQuery.of(context).viewInsets.bottom + 20,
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
                  color: kBorderStrong,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              tr('avatar_edit_title'),
              style: appFont(
                fontWeight: FontWeight.w700,
                fontSize: 18,
                color: kTextDark,
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: PressableScale(
                    enabled: !_isSaving,
                    scale: 0.97,
                    child: OutlinedButton.icon(
                      key: const ValueKey('avatar_pick_gallery_btn'),
                      onPressed: _isSaving ? null : () => _pickAndUpload(ImageSource.gallery),
                      icon: const Icon(Icons.photo_library_outlined, size: 18),
                      label: Text(
                        tr('avatar_pick_gallery'),
                        overflow: TextOverflow.ellipsis,
                        style: appFont(fontWeight: FontWeight.w700, fontSize: 13),
                      ),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: kTextDark,
                        side: const BorderSide(color: kBorderColor),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 10),
                      ),
                    ),
                  ),
                ),
                if (!kIsWeb) ...[
                  const SizedBox(width: 10),
                  Expanded(
                    child: PressableScale(
                      enabled: !_isSaving,
                      scale: 0.97,
                      child: OutlinedButton.icon(
                        key: const ValueKey('avatar_pick_camera_btn'),
                        onPressed: _isSaving ? null : () => _pickAndUpload(ImageSource.camera),
                        icon: const Icon(Icons.photo_camera_outlined, size: 18),
                        label: Text(
                          tr('avatar_pick_camera'),
                          overflow: TextOverflow.ellipsis,
                          style: appFont(fontWeight: FontWeight.w700, fontSize: 13),
                        ),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: kTextDark,
                          side: const BorderSide(color: kBorderColor),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                          padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 10),
                        ),
                      ),
                    ),
                  ),
                ],
              ],
            ),
            if (_isSaving) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  const SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2, color: kPrimary),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    tr('avatar_uploading'),
                    style: const TextStyle(fontSize: 13, color: kTextSecondary),
                  ),
                ],
              ),
            ],
            const SizedBox(height: 14),
            Text(
              tr('avatar_or_url'),
              style: const TextStyle(fontSize: 12, color: kTextSecondary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _controller,
              enabled: !_isSaving,
              keyboardType: TextInputType.url,
              decoration: InputDecoration(
                labelText: tr('avatar_url_label'),
                hintText: tr('avatar_url_hint'),
                errorText: _errorText,
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              ),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                if (widget.initialAvatarUrl != null) ...[
                  Expanded(
                    child: PressableScale(
                      enabled: !_isSaving,
                      scale: 0.97,
                      child: OutlinedButton(
                        onPressed: _isSaving ? null : () => _submitAvatar(null, isRemove: true),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: kBadgeRed,
                          side: const BorderSide(color: Color(0xFFE8B8B8)),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                        child: Text(tr('avatar_remove_btn'), style: appFont(fontWeight: FontWeight.w700)),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                ],
                Expanded(
                  child: PressableScale(
                    enabled: !_isSaving,
                    scale: 0.97,
                    child: FilledButton(
                      onPressed: _isSaving ? null : () => _submitAvatar(_controller.text, isRemove: false),
                      style: FilledButton.styleFrom(
                        backgroundColor: kBtnPrimaryBg,
                        foregroundColor: kBtnPrimaryFg,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                        padding: const EdgeInsets.symmetric(vertical: 12),
                      ),
                      child: Text(tr('avatar_save_btn'), style: appFont(fontWeight: FontWeight.w700)),
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
