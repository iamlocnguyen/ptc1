import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart' show Color;
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import '../models/models.dart';

/// Callback điều hướng khi người dùng chạm vào thông báo hệ thống ngoài app.
typedef NotificationTapCallback = void Function(Map<String, dynamic> payload);

/// Dịch vụ quản lý thông báo hệ thống Android (khay thông báo, heads-up banner & màn hình khóa).
///
/// Tự động no-op an toàn trên Flutter Web (`kIsWeb`) hoặc môi trường test không có plugin native.
class SystemNotificationService {
  SystemNotificationService._internal();
  static final SystemNotificationService instance = SystemNotificationService._internal();

  static const String adminChannelId = 'ptc1_admin_alerts_v1';
  static const String adminChannelName = 'Thông báo hệ thống';
  static const String adminChannelDesc = 'Thông báo mới và ưu đãi từ hệ thống PTC1';

  static const String weatherChannelId = 'ptc1_weather_alerts_v1';
  static const String weatherChannelName = 'Thời tiết & Gợi ý món ăn';
  static const String weatherChannelDesc = 'Nhắc món ăn phù hợp khi thời tiết thay đổi';

  final FlutterLocalNotificationsPlugin _plugin = FlutterLocalNotificationsPlugin();
  bool _initialized = false;
  bool _permissionRequested = false;
  NotificationTapCallback? _onTap;
  Map<String, dynamic>? _pendingLaunchPayload;

  /// Hook phục vụ kiểm thử trực tiếp mà không phụ thuộc platform channel Android.
  @visibleForTesting
  Future<void> Function({
    required int id,
    required String title,
    required String body,
    String? payload,
    required bool isWeather,
  })? debugShowOverride;

  bool get _isAndroidNative => !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  /// Tạo ID số nguyên dương ổn định giữa các Dart isolate & lần khởi động (FNV-1a 32-bit).
  static int stableNotificationId(String key) {
    var hash = 0x811c9dc5;
    for (final unit in key.codeUnits) {
      hash ^= unit;
      hash = (hash * 0x01000193) & 0xFFFFFFFF;
    }
    return (hash & 0x3FFFFFFF) + 1000;
  }

  /// Khởi tạo plugin trên UI isolate, tạo channel và kiểm tra payload cold-start.
  Future<void> initialize({NotificationTapCallback? onTap}) async {
    if (onTap != null) {
      _onTap = onTap;
    }
    if (!_isAndroidNative) return;
    if (_initialized) return;

    try {
      const androidSettings = AndroidInitializationSettings('ic_stat_mapfood');
      const initSettings = InitializationSettings(android: androidSettings);
      await _plugin.initialize(
        settings: initSettings,
        onDidReceiveNotificationResponse: _handleNotificationResponse,
      );
      await _createAndroidChannels();

      final launchDetails = await _plugin.getNotificationAppLaunchDetails();
      if (launchDetails != null &&
          launchDetails.didNotificationLaunchApp &&
          launchDetails.notificationResponse != null) {
        final parsed = _decodePayload(launchDetails.notificationResponse!.payload);
        if (parsed != null) {
          _pendingLaunchPayload = parsed;
        }
      }
      _initialized = true;
    } catch (e) {
      debugPrint('SystemNotificationService.initialize error: $e');
    }
  }

  /// Khởi tạo gọn trong isolate nền (`workmanager`) chỉ để tạo channel và phát notification.
  Future<void> initializeForBackground() async {
    if (!_isAndroidNative) return;
    if (_initialized) return;
    try {
      const androidSettings = AndroidInitializationSettings('ic_stat_mapfood');
      const initSettings = InitializationSettings(android: androidSettings);
      await _plugin.initialize(settings: initSettings);
      await _createAndroidChannels();
      _initialized = true;
    } catch (e) {
      debugPrint('SystemNotificationService.initializeForBackground error: $e');
    }
  }

  Future<void> _createAndroidChannels() async {
    final androidImpl = _plugin
        .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
    if (androidImpl == null) return;

    await androidImpl.createNotificationChannel(
      const AndroidNotificationChannel(
        adminChannelId,
        adminChannelName,
        description: adminChannelDesc,
        importance: Importance.max,
        playSound: true,
        enableVibration: true,
      ),
    );
    await androidImpl.createNotificationChannel(
      const AndroidNotificationChannel(
        weatherChannelId,
        weatherChannelName,
        description: weatherChannelDesc,
        importance: Importance.high,
        playSound: true,
        enableVibration: true,
      ),
    );
  }

  /// Xin quyền `POST_NOTIFICATIONS` một lần trên Android 13+ (API 33+); Android 11 tự bỏ qua an toàn.
  Future<bool> requestPermissionIfNeeded() async {
    if (!_isAndroidNative || !_initialized) return false;
    if (_permissionRequested) return true;
    _permissionRequested = true;
    try {
      final androidImpl = _plugin
          .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
      final granted = await androidImpl?.requestNotificationsPermission();
      return granted ?? true;
    } catch (e) {
      debugPrint('SystemNotificationService.requestPermission error: $e');
      return false;
    }
  }

  /// Xử lý payload nếu người dùng mở app từ thông báo lúc app đang tắt hoàn toàn (cold start).
  void flushPendingLaunchIfAny() {
    final pending = _pendingLaunchPayload;
    if (pending == null || _onTap == null) return;
    _pendingLaunchPayload = null;
    _onTap!(pending);
  }

  void _handleNotificationResponse(NotificationResponse response) {
    final parsed = _decodePayload(response.payload);
    if (parsed == null) return;
    if (_onTap != null) {
      _onTap!(parsed);
    } else {
      _pendingLaunchPayload = parsed;
    }
  }

  static Map<String, dynamic>? _decodePayload(String? raw) {
    if (raw == null || raw.trim().isEmpty) return null;
    try {
      final decoded = jsonDecode(raw);
      return decoded is Map<String, dynamic> ? decoded : null;
    } catch (_) {
      return null;
    }
  }

  /// Hiển thị thông báo hệ thống tiếng Việt cho một bản tin mới từ Admin.
  Future<bool> showAdminNotification(AppNotification item) async {
    final title = item.title.trim().isNotEmpty ? item.title.trim() : 'Thông báo mới từ PTC1';
    final body = item.message.trim().isNotEmpty
        ? item.message.trim()
        : 'Mở ứng dụng để xem chi tiết thông báo mới.';
    final id = stableNotificationId('admin:${item.id}');
    final payload = jsonEncode({
      'route': 'notifications',
      'type': 'admin',
      'notificationId': item.id,
    });

    return _showAndroidBanner(
      id: id,
      title: title,
      body: body,
      payload: payload,
      isWeather: false,
    );
  }

  /// Hiển thị thông báo nổi tiếng Việt gợi ý ăn uống theo thời tiết thay đổi.
  Future<bool> showWeatherAlert({
    required String eventKey,
    required String title,
    required String body,
  }) async {
    final id = stableNotificationId('weather:$eventKey');
    final payload = jsonEncode({
      'route': 'notifications',
      'type': 'weather',
      'event': eventKey,
    });

    return _showAndroidBanner(
      id: id,
      title: title,
      body: body,
      payload: payload,
      isWeather: true,
    );
  }

  Future<bool> _showAndroidBanner({
    required int id,
    required String title,
    required String body,
    required String payload,
    required bool isWeather,
  }) async {
    if (debugShowOverride != null) {
      await debugShowOverride!(
        id: id,
        title: title,
        body: body,
        payload: payload,
        isWeather: isWeather,
      );
      return true;
    }
    if (!_isAndroidNative) return false;
    if (!_initialized) {
      await initializeForBackground();
    }
    try {
      final summaryLabel = isWeather ? 'Gợi ý thời tiết' : 'Thông báo mới';
      final androidDetails = AndroidNotificationDetails(
        isWeather ? weatherChannelId : adminChannelId,
        isWeather ? weatherChannelName : adminChannelName,
        channelDescription: isWeather ? weatherChannelDesc : adminChannelDesc,
        icon: 'ic_stat_mapfood',
        color: const Color(0xFFD97706),
        subText: summaryLabel,
        importance: isWeather ? Importance.high : Importance.max,
        priority: Priority.high,
        visibility: NotificationVisibility.public,
        ticker: title,
        styleInformation: BigTextStyleInformation(
          body,
          contentTitle: title,
          summaryText: summaryLabel,
        ),
      );
      await _plugin.show(
        id: id,
        title: title,
        body: body,
        notificationDetails: NotificationDetails(android: androidDetails),
        payload: payload,
      );
      return true;
    } catch (e) {
      debugPrint('SystemNotificationService.show error: $e');
      return false;
    }
  }
}
