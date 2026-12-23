import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Hàng đợi lưu bền vững các thao tác thêm/bỏ yêu thích khi thiết bị mất mạng
/// và tự động đẩy lên Backend theo thứ tự khi có kết nối trở lại.
class OfflineFavoriteQueue {
  final String scope;
  final Future<SharedPreferences?> Function() _getPrefs;
  final Map<int, Future<void>> _inFlightFlush = {};

  OfflineFavoriteQueue({
    required this.scope,
    required Future<SharedPreferences?> Function() getPrefs,
  }) : _getPrefs = getPrefs;

  String _storageKey(int userId) => 'pending_fav_ops_v1_${scope}_$userId';

  Future<Map<int, bool>> _loadOps(int userId) async {
    try {
      final prefs = await _getPrefs();
      final raw = prefs?.getString(_storageKey(userId));
      if (raw == null || raw.isEmpty) return {};
      final decoded = jsonDecode(raw);
      if (decoded is! List) return {};
      final result = <int, bool>{};
      for (final item in decoded) {
        if (item is Map) {
          final id = item['id'];
          final add = item['add'];
          if (id is int && add is bool) {
            result[id] = add;
          }
        }
      }
      return result;
    } catch (e) {
      debugPrint('Error loading pending favorite ops ($scope): $e');
      return {};
    }
  }

  Future<void> _saveOps(int userId, Map<int, bool> ops) async {
    try {
      final prefs = await _getPrefs();
      if (prefs == null) return;
      if (ops.isEmpty) {
        await prefs.remove(_storageKey(userId));
      } else {
        final payload = ops.entries
            .map((e) => {'id': e.key, 'add': e.value})
            .toList(growable: false);
        await prefs.setString(_storageKey(userId), jsonEncode(payload));
      }
    } catch (e) {
      debugPrint('Error saving pending favorite ops ($scope): $e');
    }
  }

  /// Ghi nhận hoặc cập nhật thao tác chờ đồng bộ cho [targetId].
  Future<void> enqueue(int userId, int targetId, {required bool add}) async {
    final ops = await _loadOps(userId);
    ops[targetId] = add;
    await _saveOps(userId, ops);
  }

  /// Xóa thao tác chờ đồng bộ của [targetId] nếu đã gọi API thành công trực tiếp.
  Future<void> remove(int userId, int targetId) async {
    final ops = await _loadOps(userId);
    if (ops.remove(targetId) != null) {
      await _saveOps(userId, ops);
    }
  }

  /// Kiểm tra xem [userId] có còn thao tác nào chưa đồng bộ không.
  Future<bool> hasPending(int userId) async => (await _loadOps(userId)).isNotEmpty;

  /// Đọc map thao tác đang chờ: `targetId -> isAdd`.
  Future<Map<int, bool>> pendingMap(int userId) => _loadOps(userId);

  /// Đẩy toàn bộ hàng đợi lên server; dừng lại và giữ phần còn lại nếu gặp lỗi.
  Future<bool> flush(
    int userId,
    Future<void> Function(int targetId, bool isAdd) executor,
  ) {
    final running = _inFlightFlush[userId];
    if (running != null) {
      return running.then((_) async => !(await hasPending(userId)));
    }

    final future = () async {
      final ops = await _loadOps(userId);
      if (ops.isEmpty) return;
      final remaining = Map<int, bool>.from(ops);
      for (final entry in ops.entries) {
        try {
          await executor(entry.key, entry.value);
          remaining.remove(entry.key);
        } catch (e) {
          debugPrint('Pending favorite sync stopped ($scope, id=${entry.key}): $e');
          break;
        }
      }
      await _saveOps(userId, remaining);
    }();

    _inFlightFlush[userId] = future;
    return future.whenComplete(() {
      if (identical(_inFlightFlush[userId], future)) {
        _inFlightFlush.remove(userId);
      }
    }).then((_) async => !(await hasPending(userId)));
  }
}
