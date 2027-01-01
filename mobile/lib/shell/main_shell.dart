import 'package:flutter/material.dart';
import 'dart:async';
import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../constants/app_constants.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import '../screens/account_screen.dart';
import '../screens/explore_screen.dart';
import '../screens/favourites_screen.dart';
import '../screens/home_screen.dart';
import '../screens/map_screen.dart';
import '../services/api_service.dart';
import '../services/favorite_dishes_service.dart';
import '../services/favorite_restaurants_service.dart';
import '../services/network_status.dart';
import '../services/preference_tracker.dart';
import '../widgets/search_history_block.dart';
import '../theme/app_colors.dart';
import '../widgets/account_insights_sections.dart';
import '../widgets/app_animations.dart';
import '../widgets/auth_form_modal.dart';
import '../widgets/onboarding_survey_dialog.dart';
import '../widgets/student_preferences_sheet.dart';

class MainShell extends StatefulWidget {
  final ApiService apiService;
  final int initialIndex;

  const MainShell({
    super.key,
    required this.apiService,
    this.initialIndex = 0,
  });

  @override
  State<MainShell> createState() => _MainShellState();
}

class _MainShellState extends State<MainShell>
    with SingleTickerProviderStateMixin {
  static const int _kMapTab = 2;

  // ============================================================================
  // NHÓM 1: KHỞI TẠO CONTROLLERS & BIẾN TRẠNG THÁI (STATE VARIABLES)
  // ============================================================================
  late int _currentIndex;
  RoleLoginResponse? _currentUser;
  bool _surveyOpening = false;
  int _profileVersion = 0;
  bool _retryingNetwork = false;
  int _networkRetryVersion = 0;
  bool _isInitialBootLoading = true;
  Timer? _bootTimeoutTimer;

  late final AnimationController _tabFadeController = AnimationController(
    vsync: this,
    duration: AppAnimationConfig.tabSwitchDuration,
    value: 1.0,
  );
  late final Animation<double> _tabOpacity = CurvedAnimation(
    parent: _tabFadeController,
    curve: Curves.easeOutCubic,
  );
  late final Animation<Offset> _tabSlide = Tween<Offset>(
    begin: const Offset(0.0, 0.015),
    end: Offset.zero,
  ).animate(_tabOpacity);

  final ScrollController _homeScrollController = ScrollController();
  final ScrollController _exploreScrollController = ScrollController();
  final ScrollController _accountScrollController = ScrollController();

  // Hỗ trợ chuyển toạ độ từ Tab Bản đồ sang Tab Gần đây
  double? _targetLat;
  double? _targetLon;
  Restaurant? _targetRestaurant;
  int _routeRequestId = 0;

  void _onNavigateToMap(double lat, double lon, [Restaurant? restaurant]) {
    setState(() {
      _targetLat = lat;
      _targetLon = lon;
      _targetRestaurant = restaurant;
      _routeRequestId++;
      _currentIndex = 2;
    });
    // Đóng toàn bộ các route phủ (SearchScreen, RestaurantDetailScreen...) để về thẳng MainShell
    Navigator.of(context).popUntil((route) => route.isFirst);
  }

  static const _secureStorageKey = 'ptc1_mobile_auth_session';
  final _secureStorage = const FlutterSecureStorage();

  // ============================================================================
  // NHÓM 2: VÒNG ĐỜI WIDGET (LIFECYCLE)
  // ============================================================================
  @override
  void initState() {
    super.initState();
    _currentIndex = widget.initialIndex.clamp(0, 3);
    ApiService.onUnauthorized = _handleSessionExpired;
    _bootTimeoutTimer = Timer(const Duration(seconds: 8), _finishInitialBootLoading);
    NetworkStatus.instance.isOffline.addListener(_onNetworkStatusChangedForBoot);
    _restoreSavedSession();
  }

  void _onNetworkStatusChangedForBoot() {
    if (NetworkStatus.instance.isOffline.value) {
      _finishInitialBootLoading();
      return;
    }
    final user = _currentUser;
    if (user != null) {
      unawaited(FavoriteRestaurantsService().syncPending(user.id, widget.apiService));
      unawaited(FavoriteDishesService().syncPending(user.id, widget.apiService));
    }
  }

  void _finishInitialBootLoading() {
    _bootTimeoutTimer?.cancel();
    _bootTimeoutTimer = null;
    if (!_isInitialBootLoading || !mounted) return;
    setState(() => _isInitialBootLoading = false);
  }

  Future<void> _retryNetworkConnection() async {
    if (_retryingNetwork) return;
    setState(() => _retryingNetwork = true);
    final startedAt = DateTime.now();
    var connected = false;
    try {
      await widget.apiService.getRestaurants(limit: 1);
      connected = true;
      NetworkStatus.instance.markOnline();
      if (mounted) {
        setState(() => _networkRetryVersion++);
      }
    } catch (_) {
      // Vẫn mất mạng -> giữ màn hình thông báo kết nối
    } finally {
      if (!connected) {
        final elapsedMs = DateTime.now().difference(startedAt).inMilliseconds;
        if (elapsedMs < 400) {
          await Future.delayed(Duration(milliseconds: 400 - elapsedMs));
        }
      }
      if (mounted) {
        setState(() => _retryingNetwork = false);
      }
    }
  }

  /// Xử lý khi backend trả HTTP 401 hết phiên.
  /// Chỉ mở modal đăng nhập khi người dùng thực sự đang đăng nhập (tránh bật modal đột ngột ở chế độ Khách).
  void _handleSessionExpired() {
    if (!mounted) return;
    final hadActiveUser = _currentUser != null;
    if (!hadActiveUser) return;
    _onLogout(notifyServer: false);
    Navigator.of(context).popUntil((route) => route.isFirst);
    _openAuthModal();
  }

  // ============================================================================
  // NHÓM 3: QUẢN LÝ PHIÊN ĐĂNG NHẬP & PHIÊN LƯU TRỮ (SESSION MANAGEMENT)
  // ============================================================================
  /// Khôi phục phiên đăng nhập đã lưu trong SecureStorage khi khởi động.
  /// Nếu phiên đã hết hạn (> 7 ngày), xóa phiên âm thầm và giữ người dùng ở màn hình Khách thay vì ép mở Đăng nhập.
  Future<void> _restoreSavedSession() async {
    try {
      final raw = await _secureStorage.read(key: _secureStorageKey);
      if (raw != null && raw.isNotEmpty) {
        final Map<String, dynamic> data = jsonDecode(raw);
        final user = RoleLoginResponse.fromJson(data);

        // Phiên hết hạn khi khởi động -> xóa sạch để app mở vào Trang chủ chế độ Khách.
        if (user.expiresAt != null && DateTime.now().isAfter(user.expiresAt!)) {
          await _secureStorage.delete(key: _secureStorageKey);
          return;
        }

        // Gia hạn thêm 7 ngày kể từ lần mở app này (Sliding Session)
        final refreshedUser = user.copyWith(
          expiresAt: DateTime.now().add(const Duration(days: 7)),
        );
        // Verify restored session against backend before committing active user state.
        final isStillValid = await widget.apiService.verifySession(token: refreshedUser.sessionId);
        if (!isStillValid) {
          await _secureStorage.delete(key: _secureStorageKey);
          return;
        }
        _secureStorage.write(
          key: _secureStorageKey,
          value: jsonEncode(refreshedUser.toJson()),
        ).ignore();

        ApiService.currentUserNotifier.value = refreshedUser;
        if (mounted) {
          setState(() {
            _currentUser = refreshedUser;
          });
        }
        PreferenceTracker.instance.switchUser(refreshedUser.id).ignore();
        SearchHistoryManager.switchUser(refreshedUser.id).ignore();
      }
    } catch (e) {
      debugPrint('Error restoring secure storage session: $e');
    }
  }

  Future<AccountPreferencesSnapshot> _loadAccountPreferencesSnapshot() async {
    final results = await Future.wait<dynamic>([
      StudentPreferencesSheet.getSavedRadius(),
      StudentPreferencesSheet.getSavedMaxBudget(),
      StudentPreferencesSheet.getSavedBudgetMealMax(),
      StudentPreferencesSheet.getSavedFavoriteTags(),
    ]);
    return AccountPreferencesSnapshot(
      radiusKm: results[0] as double?,
      maxBudget: results[1] as double?,
      budgetMealMax: results[2] as double?,
      favoriteTags: results[3] as List<String>,
    );
  }

  @override
  void dispose() {
    _bootTimeoutTimer?.cancel();
    NetworkStatus.instance.isOffline.removeListener(_onNetworkStatusChangedForBoot);
    _tabFadeController.dispose();
    _homeScrollController.dispose();
    _exploreScrollController.dispose();
    _accountScrollController.dispose();
    super.dispose();
  }

  // ============================================================================
  // NHÓM 4: ĐIỀU HƯỚNG TAB & CUỘN TRANG (NAVIGATION & SCROLLING)
  // ============================================================================
  void _scrollToTop(ScrollController controller) {
    if (controller.hasClients && controller.offset > 0) {
      controller.animateTo(
        0,
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeOut,
      );
    }
  }

  void _onTabTapped(int index) {
    if (_currentIndex == index) {
      if (index == 0) {
        _scrollToTop(_homeScrollController);
      } else if (index == 1) {
        _scrollToTop(_exploreScrollController);
      } else if (index == 3) {
        _scrollToTop(_accountScrollController);
      }
    } else {
      setState(() {
        _currentIndex = index;
      });
      final animate = !AppAnimationConfig.shouldDisableAnimations(context) &&
          index != _kMapTab;
      if (animate) {
        _tabFadeController.forward(from: 0.0);
      } else {
        _tabFadeController.value = 1.0;
      }
    }
  }

  Future<void> _onLoginSuccess(
    RoleLoginResponse user, {
    bool isNewRegistration = false,
  }) async {
    // Đặt hạn phiên an toàn 7 ngày cho thực khách mobile
    final userWithExpiry = user.copyWith(
      expiresAt: user.expiresAt ?? DateTime.now().add(const Duration(days: 7)),
    );
    ApiService.currentUserNotifier.value = userWithExpiry;
    setState(() {
      _currentUser = userWithExpiry;
    });
    PreferenceTracker.instance.switchUser(userWithExpiry.id).ignore();
    SearchHistoryManager.switchUser(userWithExpiry.id).ignore();
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('${'Chào mừng'} ${userWithExpiry.fullName ?? userWithExpiry.email}!'),
          backgroundColor: kPrimary,
        ),
      );
      if (isNewRegistration) {
        unawaited(_showOnboardingSurvey(userWithExpiry));
      }
    }
    try {
      await _secureStorage.write(
        key: _secureStorageKey,
        value: jsonEncode(userWithExpiry.toJson()),
      );
    } catch (e) {
      debugPrint('Error saving session to secure storage: $e');
    }
  }

  Future<void> _showOnboardingSurvey(
    RoleLoginResponse user, {
    UserProfile? initialProfile,
  }) async {
    if (_surveyOpening || !mounted) return;
    _surveyOpening = true;
    try {
      await showEditorialDialog<void>(
        context: context,
        barrierDismissible: true,
        builder: (_) => OnboardingSurveyDialog(
          api: widget.apiService,
          userId: user.id,
          initialProfile: initialProfile,
          onCompleted: () {
            if (mounted) {
              setState(() => _profileVersion++);
            }
          },
        ),
      );
    } finally {
      _surveyOpening = false;
    }
  }

  Future<void> _onUserUpdated(RoleLoginResponse updatedUser) async {
    setState(() {
      _currentUser = updatedUser;
    });
    ApiService.currentUserNotifier.value = updatedUser;
    try {
      await _secureStorage.write(
        key: _secureStorageKey,
        value: jsonEncode(updatedUser.toJson()),
      );
    } catch (e) {
      debugPrint('Error updating session in secure storage: $e');
    }
  }

  Future<void> _onLogout({bool notifyServer = true}) async {
    final activeToken = _currentUser?.sessionId;
    if (notifyServer && activeToken != null && activeToken.isNotEmpty) {
      unawaited(widget.apiService.logoutSession(token: activeToken));
    }
    // Dọn sạch RAM cache yêu thích & quán đã xem, chuyển ngữ cảnh PreferenceTracker về guest để chống rò rỉ dữ liệu giữa tài khoản
    FavoriteRestaurantsService().clearCache();
    FavoriteDishesService().clearCache();
    setState(() {
      _currentUser = null;
    });
    ApiService.currentUserNotifier.value = null;
    PreferenceTracker.instance.switchUser(null).ignore();
    SearchHistoryManager.switchUser(null).ignore();
    try {
      await _secureStorage.delete(key: _secureStorageKey);
    } catch (e) {
      debugPrint('Error deleting session from secure storage: $e');
    }
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Đã đăng xuất tài khoản.')),
      );
    }
  }

  void _openAuthModal({bool isRegister = false, bool showSkip = false, VoidCallback? onSuccess}) {
    showEditorialSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => Stack(
        children: [
          GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => Navigator.of(ctx).pop(),
            child: const SizedBox.expand(),
          ),
          Align(
            alignment: Alignment.bottomCenter,
            child: AuthFormModal(
              api: widget.apiService,
              initialRegister: isRegister,
              showSkip: showSkip,
              onSuccess: (_) {},
              onAuthSuccess: (res, isNewReg) {
                _onLoginSuccess(res, isNewRegistration: isNewReg);
                onSuccess?.call();
              },
            ),
          ),
        ],
      ),
    );
  }

  // ============================================================================
  // NHÓM 5: GIAO DIỆN CHÍNH & THANH ĐIỀU HƯỚNG DƯỚI (MAIN SHELL BUILD)
  // ============================================================================
  void _openFavouritesScreen() {
    Navigator.of(context).push(
      AppPageRoutes.fadeSlide(
        FavouritesScreen(
          key: ValueKey('fav_${_currentUser?.id}'),
          api: widget.apiService,
          currentUser: _currentUser,
          onRequireLogin: () => _openAuthModal(isRegister: false, showSkip: true),
          onExplore: () {
            Navigator.of(context).pop();
            setState(() => _currentIndex = 1);
          },
          onNavigateToMap: (lat, lon, [restaurant]) {
            Navigator.of(context).pop();
            _onNavigateToMap(lat, lon, restaurant);
          },
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final tabs = [
      // TAB 0: Trang chủ (Screen 2)
      HomeScreen(
        key: ValueKey('home_${_currentUser?.id}'),
        api: widget.apiService,
        currentUser: _currentUser,
        profileVersion: _profileVersion,
        scrollController: _homeScrollController,
        onInitialLoadComplete: _finishInitialBootLoading,
        onRequireLogin: () => _openAuthModal(isRegister: false, showSkip: true),
        onNavigateToExplore: () => setState(() => _currentIndex = 1),
        onNavigateToMap: _onNavigateToMap,
        onNavigateToAccount: () => setState(() => _currentIndex = 3),
      ),

      // TAB 1: Khám phá (Screen 5)
      ExploreScreen(
        key: ValueKey('explore_${_currentUser?.id}'),
        api: widget.apiService,
        currentUser: _currentUser,
        profileVersion: _profileVersion,
        scrollController: _exploreScrollController,
        onRequireLogin: () => _openAuthModal(isRegister: false, showSkip: true),
        onNavigateToMap: _onNavigateToMap,
        onNavigateToAccount: () => setState(() => _currentIndex = 3),
      ),

      // TAB 2: Bản đồ (Screen 3)
      MapScreen(
        key: const ValueKey('map_screen'),
        api: widget.apiService,
        initialLat: _targetLat,
        initialLon: _targetLon,
        initialRestaurant: _targetRestaurant,
        routeRequestId: _routeRequestId,
        currentUser: _currentUser,
        onRequireLogin: () {
          _openAuthModal(isRegister: false, showSkip: true);
        },
      ),

      // TAB 3: Cá nhân (Screen 8)
      AccountScreen(
        key: ValueKey('acc_${_currentUser?.id}'),
        api: widget.apiService,
        currentUser: _currentUser,
        scrollController: _accountScrollController,
        favoriteRestaurantsService: FavoriteRestaurantsService(),
        favoriteDishesService: FavoriteDishesService(),
        historyLoader: (userId, {int limit = 50}) =>
            widget.apiService.getUserHistory(userId: userId, limit: limit),
        preferencesLoader: _loadAccountPreferencesSnapshot,
        isActive: _currentIndex == 3,
        onLoginSuccess: _onLoginSuccess,
        onAuthSuccess: (res, isNewReg) =>
            _onLoginSuccess(res, isNewRegistration: isNewReg),
        onRequestSurvey: (profile) {
          if (_currentUser != null) {
            _showOnboardingSurvey(_currentUser!, initialProfile: profile);
          }
        },
        profileVersion: _profileVersion,
        onPreferencesChanged: () {
          if (mounted) {
            setState(() => _profileVersion++);
          }
        },
        onUserUpdated: _onUserUpdated,
        onLogout: _onLogout,
        onNavigateToFavourites: _openFavouritesScreen,
      ),
    ];

    final scaffold = Scaffold(
      body: ValueListenableBuilder<bool>(
        valueListenable: NetworkStatus.instance.isOffline,
        builder: (context, offline, _) {
          return Stack(
            children: [
              Offstage(
                offstage: offline,
                child: IndexedStack(
                  key: ValueKey('main_tabs_$_networkRetryVersion'),
                  index: _currentIndex,
                  children: [
                    for (int i = 0; i < tabs.length; i++)
                      Builder(
                        builder: (_) {
                          final active = i == _currentIndex;
                          final animateTab = active && i != _kMapTab;
                          return HeroMode(
                            enabled: active,
                            child: TickerMode(
                              enabled: active,
                              child: FadeTransition(
                                opacity: animateTab ? _tabOpacity : kAlwaysCompleteAnimation,
                                child: SlideTransition(
                                  position: animateTab
                                      ? _tabSlide
                                      : const AlwaysStoppedAnimation<Offset>(Offset.zero),
                                  child: tabs[i],
                                ),
                              ),
                            ),
                          );
                        },
                      ),
                  ],
                ),
              ),
              Opacity(
                opacity: 0.0,
                child: SizedBox(
                  width: 1,
                  height: 1,
                  child: Stack(
                    children: [
                      const Icon(Icons.favorite_border_rounded),
                      Text(AppLanguage.instance.isVietnamese ? 'Đã lưu' : 'Saved'),
                      Text(AppLanguage.instance.isVietnamese ? 'Yêu thích' : 'Favourites'),
                    ],
                  ),
                ),
              ),
              if (offline)
                SizedBox.expand(
                  child: ColoredBox(
                    color: Theme.of(context).scaffoldBackgroundColor,
                    child: Center(
                      child: Padding(
                        padding: const EdgeInsets.all(24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.wifi_off_rounded, size: 48, color: kTextMuted),
                            const SizedBox(height: 12),
                            const Text(
                              'Không có kết nối mạng',
                              style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: kTextDark),
                            ),
                            const SizedBox(height: 6),
                            const Text(
                              'Vui lòng kiểm tra kết nối và thử lại.',
                              textAlign: TextAlign.center,
                              style: TextStyle(fontSize: 13.5, color: kTextSecondary),
                            ),
                            const SizedBox(height: 16),
                            FilledButton(
                              style: FilledButton.styleFrom(backgroundColor: kPrimary),
                              onPressed: _retryingNetwork ? null : _retryNetworkConnection,
                              child: Text(_retryingNetwork ? 'Đang thử lại...' : 'Thử lại'),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          );
        },
      ),
      bottomNavigationBar: Container(
        decoration: const BoxDecoration(
          color: kSurfaceWhite,
          border: Border(
            top: BorderSide(color: kBorderColor, width: 1.0),
          ),
          boxShadow: [
            BoxShadow(
              color: Color(0x0A18181B),
              blurRadius: 14,
              offset: Offset(0, -3),
            ),
          ],
        ),
        child: SafeArea(
          top: false,
          child: SizedBox(
            height: 56,
            child: LayoutBuilder(
              builder: (context, constraints) {
                // Tránh RenderFlex overflow trên khung hình khởi tạo/thu nhỏ cực bé của Flutter Web (vd: w=0.4, h=0.6).
                if (constraints.maxHeight < 40 || constraints.maxWidth < 40) {
                  return const SizedBox.shrink();
                }
                const tabCount = 4;
                const barWidth = 28.0;
                final cellWidth = constraints.maxWidth / tabCount;
                final indicatorDuration = AppAnimationConfig.scaled(
                  context,
                  AppAnimationConfig.indicatorDuration,
                );
                return Stack(
                  children: [
                    AnimatedPositioned(
                      key: const ValueKey('nav_sliding_indicator'),
                      duration: indicatorDuration,
                      curve: Curves.easeOutCubic,
                      left: cellWidth * _currentIndex + (cellWidth - barWidth) / 2,
                      top: 0,
                      width: barWidth,
                      height: 3.0,
                      child: const DecoratedBox(
                        decoration: BoxDecoration(
                          color: kPrimary,
                          borderRadius: BorderRadius.vertical(bottom: Radius.circular(3)),
                        ),
                      ),
                    ),
                    Row(
                      children: [
                        for (final (idx, icon, activeIcon, label) in [
                          (0, Icons.home_outlined, Icons.home_rounded, 'Trang chủ'),
                          (1, Icons.explore_outlined, Icons.explore_rounded, 'Khám phá'),
                          (2, Icons.map_outlined, Icons.map_rounded, 'Bản đồ'),
                          (3, Icons.person_outline_rounded, Icons.person_rounded, 'Cá nhân'),
                        ])
                          Expanded(
                            child: InkWell(
                              onTap: () => _onTabTapped(idx),
                              child: Column(
                                mainAxisAlignment: MainAxisAlignment.center,
                                mainAxisSize: MainAxisSize.max,
                                children: [
                                  IconTheme(
                                    data: IconThemeData(
                                      size: 22,
                                      color: _currentIndex == idx ? kPrimary : const Color(0xFF8A8A8E),
                                    ),
                                    child: AnimatedNavIcon(
                                      icon: _currentIndex == idx ? activeIcon : icon,
                                      isActive: _currentIndex == idx,
                                    ),
                                  ),
                                  const SizedBox(height: 1),
                                  Text(
                                    label,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: TextStyle(
                                      fontSize: 12,
                                      height: 1.15,
                                      letterSpacing: 0,
                                      fontWeight: _currentIndex == idx ? FontWeight.w700 : FontWeight.w500,
                                      color: _currentIndex == idx ? kPrimary : const Color(0xFF8A8A8E),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                      ],
                    ),
                  ],
                );
              },
            ),
          ),
        ),
      ),
    );

    if (!_isInitialBootLoading) {
      return scaffold;
    }

    return Stack(
      children: [
        scaffold,
        Positioned.fill(
          child: Material(
            color: kScaffoldBg,
            child: SafeArea(
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 72,
                      height: 72,
                      decoration: BoxDecoration(
                        color: kAmberSoftBg,
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: kAmberGold.withValues(alpha: 0.35),
                        ),
                      ),
                      child: const Icon(
                        Icons.restaurant_menu_rounded,
                        size: 34,
                        color: kPrimary,
                      ),
                    ),
                    const SizedBox(height: 16),
                    const Text(
                      AppConstants.brandName,
                      style: TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w800,
                        color: kTextDark,
                        letterSpacing: 0.2,
                      ),
                    ),
                    const SizedBox(height: 20),
                    const SizedBox(
                      width: 24,
                      height: 24,
                      child: CircularProgressIndicator(
                        strokeWidth: 2.5,
                        color: kPrimary,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Text(
                      AppLanguage.instance.isVietnamese
                          ? 'Đang tải dữ liệu, vui lòng chờ chút...'
                          : 'Loading data, please wait...',
                      style: const TextStyle(
                        fontSize: 13,
                        color: kTextSecondary,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }
}
