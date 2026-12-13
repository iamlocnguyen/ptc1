import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'api_service.dart';
import 'offline_cache_service.dart';

/// Một thao tác Yêu thích phát sinh khi ngoại tuyến chờ đồng bộ lại lên Backend.
class OfflineFavOp {
  final String entity; // 'restaurant' hoặc 'dish'
  final int userId;
  final int entityId;
  final String action; // 'add' hoặc 'remove'

  const OfflineFavOp({
    required this.entity,
    required this.userId,
    required this.entityId,
    required this.action,
  });

  Map<String, dynamic> toJson() => {
        'entity': entity,
        'user_id': userId,
        'entity_id': entityId,
        'action': action,
      };

  static OfflineFavOp? fromJson(Map<String, dynamic> json) {
    final entity = json['entity'] as String?;
    final userId = (json['user_id'] as num?)?.toInt();
    final entityId = (json['entity_id'] as num?)?.toInt();
    final action = json['action'] as String?;
    if ((entity != 'restaurant' && entity != 'dish') ||
        (action != 'add' && action != 'remove') ||
        userId == null ||
        userId <= 0 ||
        entityId == null ||
        entityId <= 0) {
      return null;
    }
    return OfflineFavOp(
      entity: entity!,
      userId: userId,
      entityId: entityId,
      action: action!,
    );
  }
}

/// Hàng đợi đồng bộ thao tác Yêu thích (quán & món) khi ngoại tuyến theo cơ chế Last-Write-Wins.
///
/// - Gộp thao tác trùng trên cùng `(entity, userId, entityId)` (vd: bấm thêm rồi bỏ thích lúc offline → triệt tiêu).
/// - Chỉ xóa từng thao tác sau khi Backend xác nhận thành công (`2xx`).
/// - Bảo đảm single-flight theo `userId` để tránh gửi lặp song song khi mạng vừa hồi phục.
class OfflineSyncQueue {
  OfflineSyncQueue._();
  static final OfflineSyncQueue instance = OfflineSyncQueue._();

  static const String queueKey = 'offline_fav_sync_queue_v1';

  final Map<int, Future<bool>> _inFlightByUser = {};
  SharedPreferences? _customPrefs;

  @visibleForTesting
  void setMockPrefs(SharedPreferences? prefs) {
    _customPrefs = prefs;
  }

  Future<SharedPreferences?> _getPrefs() async {
    if (_customPrefs != null) return _customPrefs;
    try {
      return await SharedPreferences.getInstance();
    } catch (_) {
      return null;
    }
  }

  Future<List<OfflineFavOp>> loadOps() async {
    try {
      final prefs = await _getPrefs();
      final raw = prefs?.getString(queueKey);
      if (raw == null || raw.trim().isEmpty) return [];
      final decoded = jsonDecode(raw);
      if (decoded is! List) return [];
      return decoded
          .whereType<Map<String, dynamic>>()
          .map(OfflineFavOp.fromJson)
          .whereType<OfflineFavOp>()
          .toList();
    } catch (e) {
      debugPrint('OfflineSyncQueue.loadOps error: $e');
      return [];
    }
  }

  Future<void> _saveOps(List<OfflineFavOp> ops) async {
    try {
      final prefs = await _getPrefs();
      if (prefs == null) return;
      if (ops.isEmpty) {
        await prefs.remove(queueKey);
      } else {
        await prefs.setString(queueKey, jsonEncode(ops.map((e) => e.toJson()).toList()));
      }
    } catch (e) {
      debugPrint('OfflineSyncQueue._saveOps error: $e');
    }
  }

  /// Đưa thao tác Yêu thích vào hàng đợi với gộp last-write-wins.
  Future<void> enqueue(OfflineFavOp op) async {
    if (op.userId <= 0 || op.entityId <= 0) return;
    final list = await loadOps();
    final idx = list.indexWhere(
      (e) => e.entity == op.entity && e.userId == op.userId && e.entityId == op.entityId,
    );
    if (idx >= 0) {
      if (list[idx].action != op.action) {
        // Thêm rồi bỏ (hoặc ngược lại) trong lúc offline -> triệt tiêu lẫn nhau
        list.removeAt(idx);
      }
    } else {
      list.add(op);
    }
    await _saveOps(list);
  }

  /// Đẩy toàn bộ hàng đợi của [userId] lên Backend trước khi nạp lại danh sách mới nhất.
  ///
  /// Trả `true` nếu toàn bộ hàng đợi của [userId] đã rỗng/đồng bộ xong; `false` nếu còn tồn do lỗi mạng.
  Future<bool> flushForUser(ApiService api, int userId) {
    if (userId <= 0) return Future.value(true);
    final inFlight = _inFlightByUser[userId];
    if (inFlight != null) return inFlight;

    final future = () async {
      try {
        final allOps = await loadOps();
        final userOps = allOps.where((e) => e.userId == userId).toList();
        if (userOps.isEmpty) return true;

        final remaining = List<OfflineFavOp>.from(allOps);
        for (final op in userOps) {
          try {
            if (op.entity == 'restaurant') {
              if (op.action == 'add') {
                await api.addFavouriteRestaurant(op.userId, op.entityId);
              } else {
                await api.removeFavouriteRestaurant(op.userId, op.entityId);
              }
            } else {
              if (op.action == 'add') {
                await api.addFavouriteDish(op.userId, op.entityId);
              } else {
                await api.removeFavouriteDish(op.userId, op.entityId);
              }
            }
            remaining.removeWhere(
              (e) => e.entity == op.entity && e.userId == op.userId && e.entityId == op.entityId,
            );
          } catch (e) {
            if (OfflineCacheService.isTransportError(e)) {
              // Mạng vẫn mất hoặc rớt giữa chừng -> giữ nguyên phần còn lại và dừng sớm
              await _saveOps(remaining);
              return false;
            }
            // Lỗi nghiệp vụ HTTP (vd 404 món đã bị xóa trên server) -> bỏ khỏi queue để tránh kẹt vĩnh viễn
            remaining.removeWhere(
              (e) => e.entity == op.entity && e.userId == op.userId && e.entityId == op.entityId,
            );
          }
        }
        await _saveOps(remaining);
        return remaining.every((e) => e.userId != userId);
      } finally {
        _inFlightByUser.remove(userId);
      }
    }();

    _inFlightByUser[userId] = future;
    return future;
  }

  /// Đồng bộ hàng đợi của người dùng đang đăng nhập (nếu có).
  Future<void> flushCurrentUser(ApiService api) async {
    final userId = ApiService.currentUserNotifier.value?.id;
    if (userId != null && userId > 0) {
      await flushForUser(api, userId);
    }
  }
}
