import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import '../l10n/app_language.dart';
import '../services/api_service.dart';
import '../services/notification_service.dart';
import '../theme/app_colors.dart';
import '../widgets/app_animations.dart';

class NotificationScreen extends StatefulWidget {
  final ApiService api;

  const NotificationScreen({super.key, required this.api});

  @override
  State<NotificationScreen> createState() => _NotificationScreenState();
}

class _NotificationScreenState extends State<NotificationScreen> {
  // ============================================================================
  // NHÓM 1: STATE VARIABLES & CONTROLLERS
  // ============================================================================
  final NotificationService _service = NotificationService();
  bool _isLoading = false;

  // ============================================================================
  // NHÓM 2: LIFECYCLE & DATA FETCHING
  // ============================================================================
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _loadData();
    });
  }

  Future<void> _loadData() async {
    setState(() => _isLoading = true);
    await _service.fetchNotifications(widget.api);
    if (mounted) {
      setState(() => _isLoading = false);
    }
  }

  // ============================================================================
  // NHÓM 3: HELPERS & FORMATTING
  // ============================================================================
  String _formatTime(String isoString) {
    if (isoString.isEmpty) return '';
    try {
      final dt = DateTime.parse(isoString).toLocal();
      final now = DateTime.now();
      final diff = now.difference(dt);
      if (diff.inMinutes < 1) return tr('time_just_now');
      if (diff.inHours < 1) return trArgs('time_mins_ago', {'mins': '${diff.inMinutes}'});
      if (diff.inDays < 1 && now.day == dt.day) {
        return '${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';
      }
      return '${dt.day.toString().padLeft(2, '0')}/${dt.month.toString().padLeft(2, '0')}/${dt.year}';
    } catch (_) {
      return isoString;
    }
  }

  // ============================================================================
  // NHÓM 4: MAIN BUILD & WIDGET TREE
  // ============================================================================
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: kScaffoldBg,
      appBar: AppBar(
        backgroundColor: kSurfaceWhite,
        elevation: 0,
        surfaceTintColor: Colors.transparent,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, color: kTextDark, size: 20),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: Text(
          tr('notifications_title'),
          style: appFont(
            fontSize: 18,
            fontWeight: FontWeight.w700,
            color: kTextDark,
          ),
        ),
        centerTitle: true,
        actions: [
          AnimatedBuilder(
            animation: _service,
            builder: (context, _) {
              if (_service.unreadCount == 0) return const SizedBox.shrink();
              return PressableScale(
                scale: 0.94,
                child: TextButton(
                  onPressed: () async {
                    await _service.markAllAsRead();
                    if (context.mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(tr('all_notifications_read')),
                          duration: const Duration(seconds: 1),
                        ),
                      );
                    }
                  },
                  child: Text(
                    tr('mark_all_read'),
                    style: appFont(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: kPrimary,
                    ),
                  ),
                ),
              );
            },
          ),
        ],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(1),
          child: Container(color: kBorderColor, height: 1),
        ),
      ),
      body: AnimatedBuilder(
        animation: _service,
        builder: (context, _) {
          final items = _service.notifications;

          if (_isLoading && items.isEmpty) {
            return ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: 4,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (_, __) => ShimmerLoadingWrapper(
                isLoading: true,
                child: Container(
                  height: 76,
                  decoration: BoxDecoration(
                    color: kSurfaceWhite,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: kBorderColor),
                  ),
                ),
              ),
            );
          }

          if (items.isEmpty) {
            return RefreshIndicator(
              onRefresh: _loadData,
              color: kPrimary,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                children: [
                  SizedBox(height: MediaQuery.of(context).size.height * 0.25),
                  StaggeredFadeSlide(
                    index: 0,
                    child: Center(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          FloatingIdleMotion(
                            offsetY: 3.5,
                            minScale: 1.0,
                            maxScale: 1.04,
                            child: Container(
                              width: 80,
                              height: 80,
                              decoration: BoxDecoration(
                                color: kPrimarySoft,
                                shape: BoxShape.circle,
                                border: Border.all(color: kBorderColor),
                              ),
                              child: const Icon(
                                Icons.notifications_none_rounded,
                                size: 40,
                                color: kPrimary,
                              ),
                            ),
                          ),
                          const SizedBox(height: 16),
                          Text(
                            tr('no_notifications'),
                            style: appFont(
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                              color: kTextDark,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 40),
                            child: Text(
                              tr('no_notifications_desc'),
                              textAlign: TextAlign.center,
                              style: appFont(
                                fontSize: 13,
                                color: kTextSecondary,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            );
          }

          return RefreshIndicator(
            onRefresh: _loadData,
            color: kPrimary,
            child: ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: items.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final item = items[index];
                final isRead = _service.isRead(item.id);

                final card = PressableScale(
                    child: Material(
                      color: Colors.transparent,
                      child: InkWell(
                        onTap: () {
                          _service.markAsRead(item.id);
                        },
                        borderRadius: BorderRadius.circular(14),
                    child: AnimatedContainer(
                      duration: AppAnimationConfig.scaled(context, const Duration(milliseconds: 220)),
                      curve: AppAnimationConfig.entranceCurve,
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: isRead ? kSurfaceWhite : kPrimarySoft,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: isRead ? kBorderColor : kBorderStrong,
                          width: 1,
                        ),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.02),
                            blurRadius: 4,
                            offset: const Offset(0, 2),
                          ),
                        ],
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Container(
                            width: 40,
                            height: 40,
                            decoration: BoxDecoration(
                              color: isRead ? kSurfaceMuted : kSurfaceWhite,
                              shape: BoxShape.circle,
                              border: Border.all(color: kBorderColor),
                            ),
                            child: Icon(
                              Icons.mail_outline_rounded,
                              size: 20,
                              color: isRead ? kTextSecondary : kPrimary,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(
                                        item.title,
                                        style: appFont(
                                          fontSize: 15,
                                          fontWeight: FontWeight.w700,
                                          color: kTextDark,
                                        ),
                                      ),
                                    ),
                                    if (!isRead) ...[
                                      const SizedBox(width: 6),
                                      Container(
                                        width: 8,
                                        height: 8,
                                        decoration: const BoxDecoration(
                                          color: kAmberGold,
                                          shape: BoxShape.circle,
                                        ),
                                      ),
                                    ],
                                  ],
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  item.message,
                                  style: appFont(
                                    fontSize: 14,
                                    color: kTextBody,
                                    height: 1.35,
                                  ),
                                ),
                                const SizedBox(height: 6),
                                Text(
                                  _formatTime(item.createdAt),
                                  style: appFont(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                    color: kTextMuted,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              );
                return index < 8
                    ? StaggeredFadeSlide(index: index, child: card)
                    : card;
              },
            ),
          );
        },
      ),
    );
  }
}
