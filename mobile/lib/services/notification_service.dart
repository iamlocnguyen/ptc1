import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';
import 'api_service.dart';

/// Dịch vụ singleton quản lý thông báo chung toàn hệ thống
/// Lưu trữ danh sách ID các thông báo đã đọc qua SharedPreferences
/// Kế thừa ChangeNotifier để cập nhật tức thì badge số lượng chưa đọc trên toàn app
class NotificationService extends ChangeNotifier {
  static final NotificationService _instance = NotificationService._internal();
  factory NotificationService() => _instance;
  NotificationService._internal();

  static const String _readKeyPrefix = 'read_notification_ids_v1';

  int? _currentUserId;
  List<AppNotification> _notifications = [];
  final Set<int> _readIds = {};
  SharedPreferences? _customPrefs;
  bool _isLoading = false;

  String get _readKey => '${_readKeyPrefix}_${_currentUserId ?? 'guest'}';

  /// Chuyển ngữ cảnh tài khoản khi đăng nhập / đăng xuất để tách riêng trạng thái đã đọc.
  Future<void> switchUser(int? userId) async {
    if (_currentUserId == userId) return;
    _currentUserId = userId;
    _readIds.clear();
    await loadReadIds();
  }

  List<AppNotification> get notifications => List.unmodifiable(_notifications);
  bool get isLoading => _isLoading;

  /// Số lượng thông báo chưa đọc
  int get unreadCount {
    return _notifications.where((n) => !_readIds.contains(n.id)).length;
  }

  /// Kiểm tra thông báo đã đọc chưa
  bool isRead(int notificationId) => _readIds.contains(notificationId);

  /// Inject mock SharedPreferences cho kiểm thử
  void setMockPrefs(SharedPreferences prefs) {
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

  /// Nạp các ID đã đọc từ bộ nhớ máy
  Future<void> loadReadIds() async {
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        var raw = prefs.getStringList(_readKey);
        if (raw == null && _currentUserId == null) {
          raw = prefs.getStringList(_readKeyPrefix);
        }
        _readIds.clear();
        if (raw != null) {
          _readIds.addAll(raw.map((e) => int.tryParse(e) ?? 0).where((id) => id > 0));
        }
      }
    } catch (e) {
      debugPrint('Error loading read notification ids: $e');
    }
    notifyListeners();
  }

  /// Lưu các ID đã đọc xuống SharedPreferences
  Future<void> _saveReadIds() async {
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        await prefs.setStringList(_readKey, _readIds.map((e) => e.toString()).toList());
      }
    } catch (e) {
      debugPrint('Error saving read notification ids: $e');
    }
  }

  /// Nạp danh sách thông báo từ API
  Future<List<AppNotification>> fetchNotifications(ApiService api) async {
    _isLoading = true;
    try {
      await loadReadIds();
      final list = await api.getNotifications(skip: 0, limit: 100);
      _notifications = list;
    } catch (e) {
      debugPrint('Error fetching notifications: $e');
    } finally {
      _isLoading = false;
      notifyListeners();
    }
    return _notifications;
  }

  /// Cập nhật trực tiếp danh sách (phục vụ test)
  void setNotifications(List<AppNotification> list) {
    _notifications = List.from(list);
    notifyListeners();
  }

  /// Đánh dấu một thông báo là đã đọc
  Future<void> markAsRead(int notificationId) async {
    if (!_readIds.contains(notificationId)) {
      _readIds.add(notificationId);
      await _saveReadIds();
      notifyListeners();
    }
  }

  /// Đánh dấu tất cả thông báo hiện có là đã đọc
  Future<void> markAllAsRead() async {
    for (final n in _notifications) {
      _readIds.add(n.id);
    }
    await _saveReadIds();
    notifyListeners();
  }

  /// Xóa cache (dùng khi test)
  void clear() {
    _notifications.clear();
    _readIds.clear();
    notifyListeners();
  }
}
