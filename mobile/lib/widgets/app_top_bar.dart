import 'package:flutter/material.dart';
import '../models/models.dart';
import 'app_header.dart';

export 'app_header.dart';

/// AppTopBar là alias/wrapper tương thích ngược của AppHeader
class AppTopBar extends StatelessWidget implements PreferredSizeWidget {
  final String title;
  final RoleLoginResponse? currentUser;
  final VoidCallback? onNotificationTap;
  final VoidCallback? onAvatarTap;
  final Widget? leading;
  final List<Widget>? actions;
  final bool showNotification;

  const AppTopBar({
    super.key,
    required this.title,
    this.currentUser,
    this.onNotificationTap,
    this.onAvatarTap,
    this.leading,
    this.actions,
    this.showNotification = false,
  });

  @override
  Size get preferredSize => const Size.fromHeight(60);

  @override
  Widget build(BuildContext context) {
    if (actions != null) {
      // Nếu có custom actions truyền vào riêng
      return AppHeader(
        title: title,
        currentUser: currentUser,
        leading: leading,
        onNotificationTap: onNotificationTap,
        onAvatarTap: onAvatarTap,
        showNotification: showNotification,
      );
    }
    return AppHeader(
      title: title,
      currentUser: currentUser,
      leading: leading,
      onNotificationTap: onNotificationTap,
      onAvatarTap: onAvatarTap,
      showNotification: showNotification,
    );
  }
}
