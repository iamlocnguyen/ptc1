import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../constants/app_constants.dart';
import '../models/models.dart';
import '../services/notification_service.dart';
import '../theme/app_colors.dart';
import 'app_animations.dart';

// ============================================================================
// NHÓM 1: APP USER AVATAR WIDGET
// ============================================================================
/// Component Avatar người dùng dùng chung toàn app:
/// - Đã đăng nhập: Hiện chữ cái đầu của tên (ưu tiên fullName, nếu không có thì email)
/// - Khách (chưa đăng nhập): Hiện icon người (Icons.person_rounded)
class AppUserAvatar extends StatelessWidget {
  final RoleLoginResponse? currentUser;
  final VoidCallback? onTap;
  final double size;

  const AppUserAvatar({
    super.key,
    this.currentUser,
    this.onTap,
    this.size = 38,
  });

  @override
  Widget build(BuildContext context) {
    final bool isLoggedIn = currentUser != null;
    String initial = '';
    if (isLoggedIn) {
      if (currentUser!.fullName?.trim().isNotEmpty == true) {
        initial = currentUser!.fullName!.trim()[0].toUpperCase();
      } else if (currentUser!.email.trim().isNotEmpty) {
        initial = currentUser!.email.trim()[0].toUpperCase();
      } else {
        initial = 'U';
      }
    }

    return PressableScale(
      scale: 0.93,
      enabled: onTap != null,
      child: GestureDetector(
        onTap: onTap,
        child: AnimatedContainer(
          duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 220)),
          curve: AppAnimationConfig.entranceCurve,
          width: size,
          height: size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: isLoggedIn ? kPrimarySoft : Colors.white.withValues(alpha: 0.9),
            border: Border.all(
              color: isLoggedIn ? kPrimary.withValues(alpha: 0.4) : const Color(0xFFCBD5E1),
              width: 1.2,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.04),
                blurRadius: 6,
                offset: const Offset(0, 2),
              ),
            ],
          ),
          alignment: Alignment.center,
          child: AnimatedSwitcher(
            duration: context.motion(const Duration(milliseconds: 200)),
            switchInCurve: AppAnimationConfig.switchInCurve,
            switchOutCurve: AppAnimationConfig.switchOutCurve,
            child: isLoggedIn
                ? Text(
                    initial,
                    key: ValueKey<String>('avatar_$initial'),
                    style: GoogleFonts.nunito(
                      fontSize: size * 0.42,
                      fontWeight: FontWeight.w800,
                      color: kPrimary,
                    ),
                  )
                : Icon(
                    Icons.person_rounded,
                    key: const ValueKey<String>('avatar_guest'),
                    color: kPrimary,
                    size: size * 0.52,
                  ),
          ),
        ),
      ),
    );
  }
}

// ============================================================================
// NHÓM 2: APP NOTIFICATION BELL WIDGET
// ============================================================================
/// Nút Chuông thông báo dùng chung toàn app:
/// Cùng kích thước và hiệu ứng với Avatar
class AppNotificationBell extends StatelessWidget {
  final VoidCallback? onTap;
  final bool? hasNotification;
  final double size;

  const AppNotificationBell({
    super.key,
    this.onTap,
    this.hasNotification,
    this.size = 38,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: NotificationService(),
      builder: (context, _) {
        final bool showBadge = hasNotification ?? (NotificationService().unreadCount > 0);
        return PressableScale(
          scale: 0.93,
          enabled: onTap != null,
          child: GestureDetector(
            onTap: onTap,
            child: Container(
              width: size,
              height: size,
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.9),
                shape: BoxShape.circle,
                border: Border.all(color: const Color(0xFFCBD5E1), width: 1.2),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.04),
                    blurRadius: 6,
                    offset: const Offset(0, 2),
                  ),
                ],
              ),
              child: Stack(
                alignment: Alignment.center,
                children: [
                  const Icon(Icons.notifications_none_rounded, color: Color(0xFF334155), size: 20),
                  if (showBadge)
                    Positioned(
                      top: 8,
                      right: 8,
                      child: PulseBadge(
                        active: showBadge,
                        child: Container(
                          width: 8,
                          height: 8,
                          decoration: const BoxDecoration(
                            color: Color(0xFFEA580C),
                            shape: BoxShape.circle,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

// ============================================================================
// NHÓM 3: APP HEADER ACTIONS (AVATAR & NOTIFICATION ROW)
// ============================================================================
/// Cụm Action Buttons góc phải Header: Avatar (chuông thông báo ẩn mặc định)
class AppHeaderActions extends StatelessWidget {
  final RoleLoginResponse? currentUser;
  final VoidCallback? onNotificationTap;
  final VoidCallback? onAvatarTap;
  final bool hasNotification;
  final bool showNotification;

  const AppHeaderActions({
    super.key,
    this.currentUser,
    this.onNotificationTap,
    this.onAvatarTap,
    this.hasNotification = true,
    this.showNotification = false,
  });

  @override
  Widget build(BuildContext context) {
    if (!showNotification) {
      return AppUserAvatar(
        currentUser: currentUser,
        onTap: onAvatarTap,
      );
    }
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        AppNotificationBell(
          onTap: onNotificationTap,
          hasNotification: hasNotification,
        ),
        const SizedBox(width: 8),
        AppUserAvatar(
          currentUser: currentUser,
          onTap: onAvatarTap,
        ),
      ],
    );
  }
}

// ============================================================================
// NHÓM 4: APP HEADER MAIN BAR
// ============================================================================
/// Component AppHeader chuẩn dùng chung:
/// - Logo Brand + Tiêu đề
/// - Hoặc custom leading / title
/// - Cụm chuông (tùy chọn) + avatar đồng bộ góc phải
class AppHeader extends StatelessWidget implements PreferredSizeWidget {
  final String? title;
  final Widget? titleWidget;
  final Widget? leading;
  final RoleLoginResponse? currentUser;
  final VoidCallback? onNotificationTap;
  final VoidCallback? onAvatarTap;
  final bool hasNotification;
  final bool showNotification;
  final Color backgroundColor;

  const AppHeader({
    super.key,
    this.title,
    this.titleWidget,
    this.leading,
    this.currentUser,
    this.onNotificationTap,
    this.onAvatarTap,
    this.hasNotification = true,
    this.showNotification = false,
    this.backgroundColor = Colors.white,
  });

  @override
  Size get preferredSize => const Size.fromHeight(60);

  @override
  Widget build(BuildContext context) {
    return Container(
      color: backgroundColor,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: SafeArea(
        bottom: false,
        child: Row(
          children: [
            if (leading != null) ...[
              leading!,
              const SizedBox(width: 8),
            ] else ...[
              // Logo Brand Icon
              Container(
                width: 38,
                height: 38,
                decoration: BoxDecoration(
                  color: kPrimary,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: const Icon(
                  Icons.restaurant_menu_rounded,
                  color: Colors.white,
                  size: 20,
                ),
              ),
              const SizedBox(width: 10),
            ],
            // Title & Brand Name
            Expanded(
              child: titleWidget ??
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Text(
                        AppConstants.brandName,
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w800,
                          color: kPrimary,
                          letterSpacing: 0.6,
                        ),
                      ),
                      Text(
                        title ?? '',
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: Color(0xFF111827),
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
            ),
            const SizedBox(width: 8),
            AppHeaderActions(
              currentUser: currentUser,
              onNotificationTap: onNotificationTap,
              onAvatarTap: onAvatarTap,
              hasNotification: hasNotification,
              showNotification: showNotification,
            ),
          ],
        ),
      ),
    );
  }
}
