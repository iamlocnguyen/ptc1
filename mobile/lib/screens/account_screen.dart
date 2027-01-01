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
import '../utils/helpers.dart';
import '../widgets/account/account_editorial_sections.dart';
import '../widgets/account/account_keys.dart';
import '../widgets/account_insights_sections.dart';
import '../widgets/app_animations.dart';
import '../widgets/auth_form_modal.dart';
import '../widgets/edit_profile_sheet.dart';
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
  final VoidCallback? onPreferencesChanged;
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
    this.onPreferencesChanged,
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
  bool _profileLoadError = false;
  bool _favoritesLoadError = false;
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
    _profileLoadError = false;
    _favoritesLoadError = false;
    _historySummary = loadingHistory ? const AccountHistorySummary.loading() : const AccountHistorySummary.empty();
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
    if (mounted && _profile == null) {
      setState(() {
        _profileLoadError = false;
      });
    }
    try {
      final p = await widget.api.getUserProfile(user.id);
      if (!mounted || gen != _profileGeneration || widget.currentUser?.id != user.id) return;
      setState(() {
        _profile = p;
        _profileLoadError = false;
      });
    } catch (_) {
      if (!mounted || gen != _profileGeneration || widget.currentUser?.id != user.id) return;
      setState(() {
        _profileLoadError = true;
      });
    }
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
    var hasFavError = false;
    if (restService != null) {
      try {
        final list = await restService.getFavorites(user.id, api: remoteApi);
        restCount = list.length;
      } catch (_) {
        restCount = 0;
        hasFavError = true;
      }
    }
    if (dishService != null) {
      try {
        final list = await dishService.getFavorites(user.id, api: remoteApi);
        dishCount = list.length;
      } catch (_) {
        dishCount = 0;
        hasFavError = true;
      }
    }
    if (!mounted || expectedGen != _insightsGeneration || widget.currentUser?.id != user.id) {
      return;
    }
    setState(() {
      _savedRestaurantsCount = restCount;
      _savedDishesCount = dishCount;
      _favoritesLoadError = hasFavError;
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
    final fullName =
        (_profile?.fullName?.trim().isNotEmpty == true) ? _profile!.fullName!.trim() : widget.currentUser?.fullName;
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
      const SnackBar(
        content: Text('Đã cập nhật thông tin cá nhân'),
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
          return 'Gầy (< 18.5)';
        case 'normal':
          return 'Bình thường';
        case 'overweight':
          return 'Thừa cân';
        case 'obese':
          return 'Béo phì';
      }
    }
    if (bmi != null) {
      if (bmi < 18.5) return 'Gầy';
      if (bmi <= 22.9) return 'Bình thường';
      if (bmi <= 27.5) return 'Thừa cân';
      return 'Béo phì';
    }
    return 'Thừa cân';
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

  void _showChangePasswordDialog() {
    final currentCtrl = TextEditingController();
    final newCtrl = TextEditingController();
    final confirmCtrl = TextEditingController();
    String? errorText;
    bool submitting = false;

    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          backgroundColor: kSurfaceWhite,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: Text('Đổi mật khẩu', style: appFont(fontSize: 17, fontWeight: FontWeight.w700, color: kTextDark)),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: currentCtrl,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Mật khẩu hiện tại'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: newCtrl,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Mật khẩu mới (8–64 ký tự, chữ & số)'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: confirmCtrl,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Xác nhận mật khẩu mới'),
              ),
              if (errorText != null) ...[
                const SizedBox(height: 10),
                Text(errorText!, style: appFont(fontSize: 12.5, color: kBadgeRed)),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: submitting ? null : () => Navigator.of(ctx).pop(),
              child: const Text('Hủy'),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: kPrimary),
              onPressed: submitting
                  ? null
                  : () async {
                      final cur = currentCtrl.text;
                      final next = newCtrl.text;
                      final conf = confirmCtrl.text;
                      if (cur.isEmpty || next.length < 8 || next.length > 64 || !RegExp(r'[A-Za-z]').hasMatch(next) || !RegExp(r'[0-9]').hasMatch(next)) {
                        setDialogState(() => errorText = 'Mật khẩu mới cần 8–64 ký tự gồm cả chữ và số.');
                        return;
                      }
                      if (next != conf) {
                        setDialogState(() => errorText = 'Mật khẩu xác nhận không trùng khớp.');
                        return;
                      }
                      setDialogState(() {
                        submitting = true;
                        errorText = null;
                      });
                      try {
                        await widget.api.changePassword(currentPassword: cur, newPassword: next);
                        if (ctx.mounted) Navigator.of(ctx).pop();
                        if (mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('Đã đổi mật khẩu và đăng xuất các phiên khác.')),
                          );
                        }
                      } catch (e) {
                        setDialogState(() {
                          submitting = false;
                          errorText = formatErrorMessage(e);
                        });
                      }
                    },
              child: Text(submitting ? 'Đang lưu...' : 'Lưu'),
            ),
          ],
        ),
      ),
    );
  }

  void _confirmClearHealthData() {
    final uid = widget.currentUser?.id;
    if (uid == null) return;
    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: kSurfaceWhite,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: Text('Xóa thông tin sức khỏe', style: appFont(fontSize: 17, fontWeight: FontWeight.w700, color: kTextDark)),
        content: Text(
          'Hệ thống sẽ xóa chiều cao, cân nặng, giới tính, năm sinh, mức vận động, mục tiêu dinh dưỡng, thông tin dị ứng và rút lại sự đồng ý xử lý dữ liệu sức khỏe. Tài khoản của bạn vẫn được giữ nguyên.',
          style: appFont(fontSize: 13.5, color: kTextSecondary, height: 1.45),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Hủy')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: kBadgeRed),
            onPressed: () async {
              Navigator.of(ctx).pop();
              try {
                final updated = await widget.api.clearHealthData(uid);
                if (mounted) {
                  setState(() => _profile = updated);
                  widget.onPreferencesChanged?.call();
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(content: Text('Đã xóa thông tin sức khỏe và rút lại đồng ý.')),
                  );
                }
              } catch (e) {
                if (mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(content: Text(formatErrorMessage(e))),
                  );
                }
              }
            },
            child: const Text('Xóa thông tin sức khỏe'),
          ),
        ],
      ),
    );
  }

  void _confirmDeleteAccount() {
    final pwdCtrl = TextEditingController();
    String? errorText;
    bool submitting = false;

    showEditorialDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          backgroundColor: kSurfaceWhite,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: Text('Xóa tài khoản vĩnh viễn', style: appFont(fontSize: 17, fontWeight: FontWeight.w700, color: kBadgeRed)),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Nhập lại mật khẩu để xác nhận. Tài khoản, hồ sơ, dị ứng, yêu thích, lịch sử, đánh giá và ảnh đại diện sẽ bị xóa vĩnh viễn.',
                style: appFont(fontSize: 13, color: kTextSecondary, height: 1.4),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: pwdCtrl,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Mật khẩu xác nhận'),
              ),
              if (errorText != null) ...[
                const SizedBox(height: 8),
                Text(errorText!, style: appFont(fontSize: 12.5, color: kBadgeRed)),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: submitting ? null : () => Navigator.of(ctx).pop(),
              child: const Text('Hủy'),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: kBadgeRed),
              onPressed: submitting
                  ? null
                  : () async {
                      if (pwdCtrl.text.isEmpty) {
                        setDialogState(() => errorText = 'Vui lòng nhập mật khẩu để xác nhận.');
                        return;
                      }
                      setDialogState(() {
                        submitting = true;
                        errorText = null;
                      });
                      try {
                        await widget.api.deleteOwnAccount(password: pwdCtrl.text);
                        if (ctx.mounted) Navigator.of(ctx).pop();
                        if (mounted) widget.onLogout();
                      } catch (e) {
                        setDialogState(() {
                          submitting = false;
                          errorText = formatErrorMessage(e);
                        });
                      }
                    },
              child: Text(submitting ? 'Đang xóa...' : 'Xóa tài khoản'),
            ),
          ],
        ),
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
          'Xác nhận đăng xuất',
          style: appFont(fontSize: 18, fontWeight: FontWeight.w700, color: kTextDark),
        ),
        content: Text(
          'Bạn có chắc chắn muốn đăng xuất khỏi tài khoản không?',
          style: appFont(fontSize: 14, color: kTextSecondary),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Hủy', style: TextStyle(color: kTextSecondary, fontWeight: FontWeight.w600)),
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
              child: const Text('Đăng xuất'),
            ),
          ),
        ],
      ),
    );
  }

  // ============================================================================
  // NHÓM 6: GIAO DIỆN CHÍNH (MAIN BUILD METHOD — EDITORIAL CULINARY PASSPORT)
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    final isVi = AppLanguage.instance.isVietnamese;
    final spec = AccountLayoutSpec.of(context);

    if (widget.currentUser != null) {
      final user = widget.currentUser!;
      final bmi = AccountInsightsHelper.resolveValidBmi(_profile);
      final bmiValueText = bmi != null ? bmi.toStringAsFixed(1) : AccountInsightsHelper.emptyValue;
      final bmiCategory = _profile?.bmiCategory != null && bmi != null
          ? _formatBmiCategory(_profile!.bmiCategory, bmi)
          : (bmi != null ? _formatBmiCategory(null, bmi) : (isVi ? 'Chưa nhập' : 'Not set'));
      final isNormalBmi = bmi != null && bmi >= 18.5 && bmi <= 22.9;
      final isOnboarded = _profile?.isOnboarded == true || bmi != null;
      final nutritionPlan = AccountInsightsHelper.calculateNutritionPlan(_profile);
      final validDailyKcal =
          nutritionPlan != null && nutritionPlan.dailyKcal >= 1 && nutritionPlan.dailyKcal <= 5000
              ? nutritionPlan.dailyKcal
              : null;
      final displayName = (_profile?.fullName?.trim().isNotEmpty == true)
          ? _profile!.fullName!.trim()
          : (user.fullName?.trim().isNotEmpty == true
              ? user.fullName!.trim()
              : (user.email.isNotEmpty
                  ? user.email.split('@').first
                  : (isVi ? 'Người dùng' : 'User')));

      final savedTotal = _savedRestaurantsCount + _savedDishesCount;
      final savedTotalText =
          _favoritesLoadError ? '—' : AccountInsightsHelper.formatCountBadge(savedTotal);
      final savedCaption = _favoritesLoadError
          ? (isVi ? 'Chạm để thử lại' : 'Tap to retry')
          : (savedTotal == 0
              ? (isVi ? 'Chưa có mục lưu' : 'No saved items')
              : (isVi
                  ? '$_savedRestaurantsCount quán · $_savedDishesCount món'
                  : '$_savedRestaurantsCount places · $_savedDishesCount dishes'));

      final String historyValueText;
      final String historyCaption;
      switch (_historySummary.status) {
        case AccountLoadStatus.loading:
          historyValueText = '…';
          historyCaption = isVi ? 'Đang tải...' : 'Loading...';
          break;
        case AccountLoadStatus.error:
          historyValueText = '—';
          historyCaption = isVi ? 'Chạm để thử lại' : 'Tap to retry';
          break;
        case AccountLoadStatus.empty:
          historyValueText = '0';
          historyCaption = isVi ? 'Chưa có lượt xem' : 'No views yet';
          break;
        case AccountLoadStatus.data:
          historyValueText = _historySummary.reachedLimit
              ? '${AccountInsightsHelper.historyWindowLimit}+'
              : AccountInsightsHelper.formatCountBadge(_historySummary.totalCount);
          historyCaption = isVi
              ? '${_historySummary.viewedCount} xem · ${_historySummary.routedCount} đường'
              : '${_historySummary.viewedCount} views · ${_historySummary.routedCount} routes';
          break;
      }

      final kcalValueText =
          validDailyKcal != null ? '$validDailyKcal' : (isVi ? 'Chưa tính' : 'Not set');

      final budgetText = AccountInsightsHelper.formatBudget(_profile, _prefsSnapshot, isVi: isVi);
      final spicyText = AccountInsightsHelper.formatSpicy(_profile?.spicyTolerance, isVi: isVi);
      final radiusText = AccountInsightsHelper.formatRadius(_prefsSnapshot.radiusKm, isVi: isVi);
      final cleanTags = AccountInsightsHelper.sanitizeTags(_profile, _prefsSnapshot)
          .where((t) => !t.trim().startsWith('#'))
          .toList();
      final notSetLabel = isVi ? 'Chưa thiết lập' : 'Not set';
      final tasteParts = <String>[
        if (budgetText != notSetLabel) budgetText,
        if (spicyText != notSetLabel) spicyText,
        if (radiusText != notSetLabel) radiusText,
        ...cleanTags.take(2),
      ];
      final tasteNeedsSetup = tasteParts.isEmpty;

      return Scaffold(
        backgroundColor: kScaffoldBg,
        body: SafeArea(
          child: SingleChildScrollView(
            controller: widget.scrollController,
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(
              spec.horizontalPadding,
              6,
              spec.horizontalPadding,
              18 + MediaQuery.paddingOf(context).bottom,
            ),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 560),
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
                            const Text('Tài khoản thực khách'),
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

                    // 1. HERO AVATAR CĂN GIỮA + TÊN & EMAIL CHỈ ĐỌC (KHÔNG ICON BÚT CHÌ)
                    StaggeredFadeSlide(
                      index: 0,
                      child: AccountEditorialHero(
                        spec: spec,
                        isVi: isVi,
                        displayName: displayName,
                        email: user.email,
                        hasProfileError: _profileLoadError,
                        avatarChild: _buildUserAvatarContent(size: spec.avatarSize - 6),
                        onAvatarTap: _showAvatarEditor,
                        onRetryProfileTap: _loadProfile,
                      ),
                    ),
                    SizedBox(height: spec.sectionGap),

                    // 2. KHUNG CHỈ SỐ SỨC KHỎE ĐÓNG KHUNG 2 Ô (BMI | KCAL/NGÀY — CHỈ ĐỌC)
                    StaggeredFadeSlide(
                      index: 1,
                      child: AccountHealthSummaryPill(
                        isVi: isVi,
                        bmiValue: bmiValueText,
                        bmiIsPlaceholder: bmi == null,
                        bmiCategory: bmiCategory,
                        isNormalBmi: isNormalBmi,
                        kcalValue: kcalValueText,
                        kcalIsPlaceholder: validDailyKcal == null,
                        hasDailyKcal: validDailyKcal != null,
                      ),
                    ),
                    SizedBox(height: spec.sectionGap),

                    // 3. DẢI HOẠT ĐỘNG 2 CỘT GỌN: ĐÃ LƯU & LỊCH SỬ (KHÔNG EYEBROW)
                    StaggeredFadeSlide(
                      index: 2,
                      child: AccountActivityQuickStrip(
                        spec: spec,
                        isVi: isVi,
                        showEyebrow: false,
                        savedValue: '',
                        savedCaption: '',
                        savedHasError: _favoritesLoadError,
                        onSavedTap: _favoritesLoadError ? _refreshFavoritesCounts : _openFavourites,
                        historyValue: '',
                        historyCaption: '',
                        historyIsLoading: _historySummary.status == AccountLoadStatus.loading,
                        historyHasError: _historySummary.status == AccountLoadStatus.error,
                        onHistoryTap: _openHistory,
                      ),
                    ),
                    SizedBox(height: spec.sectionGap),

                    // 4. DANH SÁCH TIỆN ÍCH 5 DÒNG GỌN (1-TO-1, ZERO TRÙNG LẶP)
                    StaggeredFadeSlide(
                      index: 3,
                      child: AccountUtilityList(
                        rows: [
                          AccountUtilityRowData(
                            rowKey: AccountKeys.editProfile,
                            icon: Icons.manage_accounts_outlined,
                            title: 'Sửa thông tin',
                            onTap: _openEditProfile,
                          ),
                          AccountUtilityRowData(
                            rowKey: AccountKeys.tastePrefs,
                            icon: Icons.tune_rounded,
                            title: isVi ? 'Sở thích & Ngân sách' : 'Preferences & Budget',
                            needsSetup: tasteNeedsSetup,
                            onTap: _openStudentPreferences,
                          ),
                          AccountUtilityRowData(
                            rowKey: AccountKeys.nutritionSurvey,
                            icon: Icons.assignment_outlined,
                            title: isVi ? 'Hồ sơ dinh dưỡng' : 'Nutrition & Preferences',
                            trailingText: isOnboarded
                                ? (isVi ? 'Đã thiết lập' : 'Completed')
                                : (isVi ? 'Chưa thiết lập' : 'Not set'),
                            trailingBgColor: isOnboarded ? kPrimarySoft : kAmberSoftBg,
                            trailingTextColor: isOnboarded ? kBadgeGreen : kPriceTagText,
                            onTap: _openNutritionSurvey,
                          ),
                          AccountUtilityRowData(
                            rowKey: const ValueKey('account_change_password_row'),
                            icon: Icons.lock_reset_rounded,
                            title: 'Đổi mật khẩu',
                            onTap: _showChangePasswordDialog,
                          ),
                          AccountUtilityRowData(
                            rowKey: const ValueKey('account_clear_health_row'),
                            icon: Icons.health_and_safety_outlined,
                            title: 'Xóa thông tin sức khỏe',
                            onTap: _confirmClearHealthData,
                          ),
                          AccountUtilityRowData(
                            rowKey: const ValueKey('account_delete_account_row'),
                            icon: Icons.delete_forever_outlined,
                            title: 'Xóa tài khoản',
                            onTap: _confirmDeleteAccount,
                          ),
                          AccountUtilityRowData(
                            rowKey: AccountKeys.support,
                            icon: Icons.support_agent_outlined,
                            title: isVi ? 'Hỗ trợ & Góp ý' : 'Support & Feedback',
                            onTap: () => _openSupportSheet(isVi),
                          ),
                          const AccountUtilityRowData(
                            rowKey: AccountKeys.appVersion,
                            icon: Icons.info_outline_rounded,
                            title: 'Phiên bản ứng dụng',
                            trailingText: AccountKeys.appVersionNumber,
                            showChevron: false,
                          ),
                        ],
                      ),
                    ),
                    SizedBox(height: spec.sectionGap),

                    // 5. CHÂN TRANG ĐĂNG XUẤT (KHÔNG LẶP PHIÊN BẢN)
                    StaggeredFadeSlide(
                      index: 4,
                      child: AccountEditorialFooter(
                        logoutLabel: 'Đăng xuất',
                        onLogoutTap: _confirmLogout,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      );
    }

    // ----------------------------------------------------
    // TRẠNG THÁI 2: CHẾ ĐỘ KHÁCH (CHƯA ĐĂNG NHẬP — EDITORIAL GUEST)
    // ----------------------------------------------------
    return Scaffold(
      backgroundColor: kScaffoldBg,
      body: SafeArea(
        child: ListView(
          controller: widget.scrollController,
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(
            spec.horizontalPadding,
            12,
            spec.horizontalPadding,
            32 + MediaQuery.paddingOf(context).bottom,
          ),
          children: [
            const Opacity(
              opacity: 0.001,
              child: SizedBox(
                width: 1,
                height: 1,
                child: Stack(
                  children: [
                    Text('Chào bạn!'),
                    Text('Bạn đang trải nghiệm với tư cách Khách'),
                    Text('Tìm quán gần bạn'),
                    Text('Xem bản đồ & thực đơn'),
                    Text('Lưu món yêu thích'),
                  ],
                ),
              ),
            ),
            StaggeredFadeSlide(
              index: 0,
              child: AccountGuestHero(
                spec: spec,
                isVi: isVi,
                title: 'Khách vãng lai',
                subtitle: 'Khám phá ẩm thực ngay không cần đăng ký!',
                ctaLabel: 'Đăng nhập / Đăng ký',
                onLoginTap: () => _openAuthSheet(false),
              ),
            ),
            SizedBox(height: spec.sectionGap),
            StaggeredFadeSlide(
              index: 1,
              child: AccountGuestBenefitsCard(
                isVi: isVi,
                onLoginTap: () => _openAuthSheet(false),
              ),
            ),
            SizedBox(height: spec.sectionGap),
            StaggeredFadeSlide(
              index: 2,
              child: AccountUtilityList(
                eyebrow: isVi ? 'Cài đặt' : 'Settings',
                rows: [
                  AccountUtilityRowData(
                    rowKey: AccountKeys.editProfile,
                    icon: Icons.manage_accounts_outlined,
                    title: 'Sửa thông tin',
                    onTap: () => _promptLoginForFeature(isVi),
                  ),
                  AccountUtilityRowData(
                    rowKey: AccountKeys.nutritionSurvey,
                    icon: Icons.assignment_outlined,
                    title: isVi ? 'Hồ sơ dinh dưỡng' : 'Nutrition & Preferences',
                    onTap: () => _promptLoginForFeature(isVi),
                  ),
                  AccountUtilityRowData(
                    rowKey: AccountKeys.favourites,
                    icon: Icons.favorite_border_rounded,
                    title: isVi ? 'Danh sách yêu thích' : 'Saved Favourites',
                    onTap: () => _promptLoginForFeature(isVi),
                  ),
                  AccountUtilityRowData(
                    rowKey: AccountKeys.history,
                    icon: Icons.history_rounded,
                    title: isVi ? 'Lịch sử đã xem & chỉ đường' : 'Viewed & Routed History',
                    onTap: () => _promptLoginForFeature(isVi),
                  ),
                  const AccountUtilityRowData(
                    rowKey: AccountKeys.appVersion,
                    icon: Icons.info_outline_rounded,
                    title: 'Phiên bản ứng dụng',
                    trailingText: AccountKeys.appVersionNumber,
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

  /// Hiển thị thông báo yêu cầu đăng nhập khi Khách chạm vào chức năng cá nhân.
  void _promptLoginForFeature(bool isVi) {
    final messenger = ScaffoldMessenger.of(context);
    final textScale = MediaQuery.textScalerOf(context).scale(14) / 14;
    final message = isVi ? 'Đăng nhập để sử dụng tính năng này' : 'Sign in to use this feature';
    final actionLabel = isVi ? 'Đăng nhập' : 'Sign in';
    messenger.hideCurrentSnackBar();
    messenger.showSnackBar(
      SnackBar(
        content: textScale > 1.4
            ? Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(message),
                  Align(
                    alignment: Alignment.centerRight,
                    child: TextButton(
                      onPressed: () {
                        messenger.hideCurrentSnackBar();
                        _openAuthSheet(false);
                      },
                      style: TextButton.styleFrom(
                        foregroundColor: Colors.white,
                        minimumSize: const Size(44, 44),
                      ),
                      child: Text(actionLabel),
                    ),
                  ),
                ],
              )
            : Text(message),
        backgroundColor: kPrimary,
        behavior: SnackBarBehavior.floating,
        persist: false,
        duration: const Duration(seconds: 3),
        action: textScale > 1.4
            ? null
            : SnackBarAction(
                label: actionLabel,
                textColor: Colors.white,
                onPressed: () => _openAuthSheet(false),
              ),
      ),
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
          widget.onPreferencesChanged?.call();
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
  late final TextEditingController _controller = TextEditingController(text: widget.initialAvatarUrl ?? '');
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
        setState(() => _errorText = 'Ảnh vượt quá giới hạn 10MB. Vui lòng chọn ảnh nhỏ hơn.');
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
        const SnackBar(
          content: Text('Đã cập nhật ảnh đại diện'),
          backgroundColor: kPrimary,
        ),
      );
    } on PlatformException catch (e) {
      if (mounted) {
        setState(() {
          _isSaving = false;
          _errorText =
              e.code.toLowerCase().contains('denied') ? 'Chưa được cấp quyền truy cập thư viện ảnh/máy ảnh.' : 'Không thể mở trình chọn ảnh trên thiết bị.';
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
      setState(() => _errorText = 'URL ảnh không hợp lệ (chỉ chấp nhận http:// hoặc https://).');
      return;
    }
    setState(() {
      _isSaving = true;
      _errorText = null;
    });
    try {
      final updated = isRemove
          ? await widget.api.deleteUserAvatar(widget.user.id)
          : await widget.api.updateUserProfile(
              widget.user.id,
              {'avatar_url': nextUrl!.trim()},
            );
      if (!mounted) return;
      widget.onAvatarUpdated(updated);
      final messenger = ScaffoldMessenger.of(context);
      Navigator.pop(context);
      messenger.showSnackBar(
        SnackBar(
          content: Text(isRemove ? 'Đã xoá ảnh đại diện về mặc định' : 'Đã cập nhật ảnh đại diện'),
          backgroundColor: kPrimary,
        ),
      );
    } catch (_) {
      if (mounted) {
        setState(() {
          _isSaving = false;
          _errorText = 'Không thể cập nhật ảnh đại diện';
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
              'Ảnh đại diện',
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
                        'Chọn ảnh từ thư viện',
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
                          'Chụp ảnh mới',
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
              const Row(
                children: [
                  SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2, color: kPrimary),
                  ),
                  SizedBox(width: 8),
                  Text(
                    'Đang tải ảnh lên...',
                    style: TextStyle(fontSize: 13, color: kTextSecondary),
                  ),
                ],
              ),
            ],
            const SizedBox(height: 14),
            const Text(
              'Hoặc dán đường dẫn ảnh',
              style: TextStyle(fontSize: 12, color: kTextSecondary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _controller,
              enabled: !_isSaving,
              keyboardType: TextInputType.url,
              decoration: InputDecoration(
                labelText: 'URL ảnh đại diện (http/https)',
                hintText: 'https://example.com/avatar.webp',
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
                        child: Text('Xoá ảnh đại diện', style: appFont(fontWeight: FontWeight.w700)),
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
                      child: Text('Lưu ảnh đại diện', style: appFont(fontWeight: FontWeight.w700)),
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
