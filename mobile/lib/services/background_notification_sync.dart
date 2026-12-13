import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';
import '../config/env.dart';
import '../models/models.dart';
import 'api_service.dart';
import 'notification_service.dart';
import 'offline_cache_service.dart';
import 'system_notification_service.dart';

/// Ứng viên cảnh báo thời tiết tiếng Việt kèm mức độ & dấu vân tay chống spam.
class WeatherAlertCandidate {
  final String eventKey;
  final int severity;
  final String title;
  final String body;
  final String fingerprint;

  const WeatherAlertCandidate({
    required this.eventKey,
    required this.severity,
    required this.title,
    required this.body,
    required this.fingerprint,
  });
}

/// Entry-point mức top-level cho `workmanager` (chạy trong background isolate riêng khi tắt/ẩn app).
@pragma('vm:entry-point')
void ptc1BackgroundTaskDispatcher() {
  Workmanager().executeTask((taskName, inputData) async {
    if (kIsWeb) return true;
    try {
      await SystemNotificationService.instance.initializeForBackground();
      return await BackgroundNotificationSync.syncFromBackground();
    } catch (e) {
      debugPrint('ptc1BackgroundTaskDispatcher error: $e');
      return false;
    }
  });
}

/// Đồng bộ thông báo hệ thống (Admin + Thời tiết tiếng Việt) giữa UI isolate và Android WorkManager.
///
/// Tách biệt hoàn toàn khóa `system_notified_ids_v1` (đã bắn lên khay Android) với
/// `read_notification_ids_v1` (đã đọc bên trong `NotificationScreen`).
class BackgroundNotificationSync {
  static const String uniqueTaskName = 'ptc1_periodic_notif_weather_v1';
  static const String taskName = 'ptc1_sync_notifications_weather';

  static const String notifiedIdsKey = 'system_notified_ids_v1';
  static const String baseUrlKey = 'ptc1_bg_base_url_v1';
  static const String lastLatKey = 'ptc1_bg_last_lat_v1';
  static const String lastLonKey = 'ptc1_bg_last_lon_v1';
  static const String weatherLastAtKey = 'weather_last_notified_at_v1';
  static const String weatherLastFingerprintKey = 'weather_last_fingerprint_v1';
  static const String weatherLastSeverityKey = 'weather_last_severity_v1';
  static const String syncLockUntilKey = 'ptc1_bg_sync_lock_until_v1';

  static const int maxStoredIds = 500;
  static const int maxBurstPerSync = 3;
  static const Duration advisoryCooldown = Duration(hours: 3);
  static const Duration severeCooldown = Duration(minutes: 45);
  static const Duration _syncLockWindow = Duration(seconds: 12);

  static bool _workerRegistered = false;

  /// Lưu `Env.baseUrl` hiện tại xuống SharedPreferences để isolate nền đọc lại chính xác.
  static Future<void> persistBaseUrl(String baseUrl) async {
    final trimmed = baseUrl.trim().replaceAll(RegExp(r'/+$'), '');
    if (trimmed.isEmpty) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(baseUrlKey, trimmed);
    } catch (e) {
      debugPrint('persistBaseUrl error: $e');
    }
  }

  /// Lưu toạ độ GPS gần nhất để worker nền truy vấn thời tiết sát vị trí người dùng.
  static Future<void> persistCoordinates(double lat, double lon) async {
    if (!lat.isFinite || !lon.isFinite || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
      return;
    }
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setDouble(lastLatKey, lat);
      await prefs.setDouble(lastLonKey, lon);
    } catch (e) {
      debugPrint('persistCoordinates error: $e');
    }
  }

  /// Đăng ký tác vụ nền định kỳ mỗi 15 phút (mức tối thiểu Android WorkManager) trên Android native.
  static Future<void> registerWorkerIfSupported() async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return;
    if (_workerRegistered) return;
    try {
      await persistBaseUrl(Env.baseUrl);
      await Workmanager().initialize(ptc1BackgroundTaskDispatcher);
      await Workmanager().registerPeriodicTask(
        uniqueTaskName,
        taskName,
        frequency: const Duration(minutes: 15),
        initialDelay: const Duration(minutes: 1),
        constraints: Constraints(networkType: NetworkType.connected),
        existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
      );
      _workerRegistered = true;
    } catch (e) {
      debugPrint('registerWorkerIfSupported error: $e');
    }
  }

  /// Đánh giá dữ liệu thời tiết hiện tại + dự báo 3 giờ tới để tạo thông báo tiếng Việt khi cần.
  ///
  /// Trả `null` khi thời tiết bình thường (không có biến động cần nhắc).
  static WeatherAlertCandidate? evaluateWeatherAlert(
    CurrentWeather weather, {
    DateTime? now,
  }) {
    final currentDt = now ?? DateTime.now();
    final hourBucket = '${currentDt.year}-${currentDt.month}-${currentDt.day}-${currentDt.hour}';
    final condLower = weather.condition.toLowerCase();
    final descLower = weather.description.toLowerCase();
    final tempRounded = weather.temperature.round();

    // 1. Cảnh báo nghiêm trọng (mức 2): Dông bão
    final hasStormHourly = weather.hourlyForecast
        .take(3)
        .any((h) => h.weatherCode >= 95);
    if (condLower.contains('thunder') || descLower.contains('dông') || hasStormHourly) {
      return WeatherAlertCandidate(
        eventKey: 'storm',
        severity: 2,
        title: 'Cảnh báo dông bão quanh khu vực bạn',
        body: 'Thời tiết có dông ($tempRounded°C). Hạn chế ra ngoài xa, ưu tiên quán gần hoặc đặt món nóng nhé!',
        fingerprint: 'storm_2_$hourBucket',
      );
    }

    // 2. Cảnh báo nghiêm trọng (mức 2): Mưa to / sắp mưa xác suất cao trong 3 giờ tới
    final upcomingRain = weather.hourlyForecast.take(3).where(
      (h) => (h.precipitationProbability ?? 0) >= 75 || h.precipitation >= 3.0,
    );
    if ((weather.precipitation ?? 0) >= 4.0 || upcomingRain.isNotEmpty) {
      final peakProb = upcomingRain.fold<int>(
        weather.precipitationProbability ?? 0,
        (best, h) => (h.precipitationProbability ?? 0) > best ? (h.precipitationProbability ?? 0) : best,
      );
      final probText = peakProb > 0 ? ' (xác suất $peakProb%)' : '';
      return WeatherAlertCandidate(
        eventKey: 'rain_soon',
        severity: 2,
        title: 'Trời sắp có mưa$probText',
        body: 'Nhiệt độ $tempRounded°C · Rất hợp làm bát phở, bún bò hoặc lẩu nóng hổi gần bạn!',
        fingerprint: 'rain_2_${peakProb >= 75 ? 'high' : 'now'}',
      );
    }

    // 3. Nhắc nhẹ (mức 1): Đang mưa nhẹ / ẩm
    if (condLower.contains('rain') ||
        condLower.contains('drizzle') ||
        descLower.contains('mưa') ||
        (weather.precipitationProbability ?? 0) >= 60) {
      return WeatherAlertCandidate(
        eventKey: 'rainy',
        severity: 1,
        title: 'Ngoài trời đang có mưa · $tempRounded°C',
        body: 'Gợi ý món nước nóng, cháo sườn hoặc đồ nướng ấm bụng gần vị trí của bạn.',
        fingerprint: 'rain_1',
      );
    }

    // 4. Nhắc nhẹ (mức 1): Nắng nóng / UV cao
    final uv = weather.uvIndex;
    if (weather.temperature >= 33.0 || (uv != null && uv >= 8.0)) {
      final uvText = uv != null ? ' · UV ${uv.toStringAsFixed(0)}' : '';
      return WeatherAlertCandidate(
        eventKey: 'hot',
        severity: 1,
        title: 'Trời nắng nóng $tempRounded°C$uvText',
        body: 'Bổ sung nước và giải nhiệt với chè, trà trái cây, gỏi cuốn hoặc món thanh mát nhé!',
        fingerprint: 'hot_1',
      );
    }

    // 5. Nhắc nhẹ (mức 1): Trời lạnh
    if (weather.temperature <= 18.0) {
      return WeatherAlertCandidate(
        eventKey: 'cold',
        severity: 1,
        title: 'Trời se lạnh $tempRounded°C',
        body: 'Thời tiết lạnh thế này rất hợp ăn lẩu, bún riêu hoặc xôi nóng gần bạn!',
        fingerprint: 'cold_1',
      );
    }

    return null;
  }

  /// Kiểm tra cooldown và fingerprint để tránh bắn lặp thông báo thời tiết liên tục.
  static bool shouldEmitWeatherAlert(
    WeatherAlertCandidate candidate, {
    DateTime? now,
    int? lastSentMs,
    String? lastFingerprint,
    int lastSeverity = 0,
  }) {
    if (lastSentMs == null || lastFingerprint == null || lastFingerprint.isEmpty) {
      return true;
    }
    final current = now ?? DateTime.now();
    final elapsed = current.difference(DateTime.fromMillisecondsSinceEpoch(lastSentMs));
    final cooldown = candidate.severity >= 2 ? severeCooldown : advisoryCooldown;

    if (candidate.fingerprint == lastFingerprint) {
      return elapsed >= cooldown;
    }
    // Khác trạng thái: cho phép bắn ngay nếu mức độ nghiêm trọng tăng rõ rệt, ngược lại vẫn tôn trọng cooldown
    if (candidate.severity > lastSeverity) {
      return true;
    }
    return elapsed >= cooldown;
  }

  /// Chạy đồng bộ từ Foreground (UI isolate) khi mở app hoặc chuyển trạng thái `resumed`/`paused`.
  static Future<void> syncForeground(
    ApiService api, {
    double? lat,
    double? lon,
  }) async {
    await persistBaseUrl(Env.baseUrl);
    if (lat != null && lon != null) {
      await persistCoordinates(lat, lon);
    }
    if (OfflineCacheService.instance.isOffline.value) return;
    await NotificationService().fetchNotifications(api);
    await syncAndNotify(
      overrideBaseUrl: Env.baseUrl,
      lat: lat,
      lon: lon,
    );
  }

  /// Chạy đồng bộ từ Background Isolate (`workmanager`).
  static Future<bool> syncFromBackground() async {
    return syncAndNotify();
  }

  /// Thực hiện lấy thông báo Admin + thời tiết và đẩy system notification chống trùng lặp.
  static Future<bool> syncAndNotify({
    String? overrideBaseUrl,
    double? lat,
    double? lon,
    SharedPreferences? customPrefs,
    http.Client? httpClient,
    SystemNotificationService? notificationService,
    DateTime? now,
    bool bypassLock = false,
  }) async {
    final prefs = customPrefs ?? await SharedPreferences.getInstance();
    if (customPrefs == null) {
      await prefs.reload();
    }

    final currentDt = now ?? DateTime.now();
    final nowMs = currentDt.millisecondsSinceEpoch;
    if (!bypassLock) {
      final lockUntil = prefs.getInt(syncLockUntilKey) ?? 0;
      if (nowMs < lockUntil) {
        return true;
      }
      await prefs.setInt(syncLockUntilKey, nowMs + _syncLockWindow.inMilliseconds);
    }

    final baseUrl = (overrideBaseUrl ?? prefs.getString(baseUrlKey) ?? Env.baseUrl)
        .trim()
        .replaceAll(RegExp(r'/+$'), '');
    if (baseUrl.isEmpty) return true;

    final savedLat = lat ?? prefs.getDouble(lastLatKey);
    final savedLon = lon ?? prefs.getDouble(lastLonKey);
    final client = httpClient ?? http.Client();
    final ownsClient = httpClient == null;
    final notifier = notificationService ?? SystemNotificationService.instance;

    var anySuccess = false;
    try {
      // 1. Đồng bộ thông báo Admin mới chưa từng phát lên khay hệ thống
      final adminItems = await _fetchAdminNotifications(client, baseUrl);
      if (adminItems != null) {
        anySuccess = true;
        final seenList = List<String>.from(prefs.getStringList(notifiedIdsKey) ?? const []);
        final seenSet = seenList.toSet();
        final unseen = adminItems.where((n) => !seenSet.contains('${n.id}')).toList();

        // Chống bão thông báo nếu tồn đọng nhiều bản tin cũ chưa bắn: chỉ phát tối đa 3 tin mới nhất,
        // các tin cũ hơn đánh dấu đã xử lý để người dùng tự xem trong NotificationScreen.
        final toNotify = unseen.take(maxBurstPerSync).toList();
        final overflowOlder = unseen.skip(maxBurstPerSync).toList();

        for (final item in toNotify) {
          final shown = await notifier.showAdminNotification(item);
          if (shown) {
            seenList.add('${item.id}');
            seenSet.add('${item.id}');
          }
        }
        for (final oldItem in overflowOlder) {
          if (seenSet.add('${oldItem.id}')) {
            seenList.add('${oldItem.id}');
          }
        }
        if (seenList.length > maxStoredIds) {
          seenList.removeRange(0, seenList.length - maxStoredIds);
        }
        await prefs.setStringList(notifiedIdsKey, seenList);
      }

      // 2. Đồng bộ thời tiết chi tiết & phát cảnh báo nhắc món tiếng Việt (có cooldown)
      final weather = await _fetchWeather(client, baseUrl, lat: savedLat, lon: savedLon);
      if (weather != null) {
        anySuccess = true;
        final candidate = evaluateWeatherAlert(weather, now: currentDt);
        if (candidate != null) {
          final lastSentMs = prefs.getInt(weatherLastAtKey);
          final lastFp = prefs.getString(weatherLastFingerprintKey);
          final lastSev = prefs.getInt(weatherLastSeverityKey) ?? 0;
          if (shouldEmitWeatherAlert(
            candidate,
            now: currentDt,
            lastSentMs: lastSentMs,
            lastFingerprint: lastFp,
            lastSeverity: lastSev,
          )) {
            final shown = await notifier.showWeatherAlert(
              eventKey: candidate.eventKey,
              title: candidate.title,
              body: candidate.body,
            );
            if (shown) {
              await prefs.setInt(weatherLastAtKey, nowMs);
              await prefs.setString(weatherLastFingerprintKey, candidate.fingerprint);
              await prefs.setInt(weatherLastSeverityKey, candidate.severity);
            }
          }
        }
      }
    } finally {
      if (ownsClient) {
        client.close();
      }
    }

    return anySuccess;
  }

  static List<String> _candidateBaseUrls(String primary) {
    final list = <String>[primary];
    if (primary.contains(':8001')) {
      list.add(primary.replaceFirst(':8001', ':8000'));
    } else if (primary.contains(':8000')) {
      list.add(primary.replaceFirst(':8000', ':8001'));
    }
    return list;
  }

  static Future<List<AppNotification>?> _fetchAdminNotifications(
    http.Client client,
    String baseUrl,
  ) async {
    for (final base in _candidateBaseUrls(baseUrl)) {
      try {
        final uri = Uri.parse('$base/notifications?skip=0&limit=30');
        final res = await client.get(uri).timeout(const Duration(seconds: 8));
        if (res.statusCode == 200) {
          final decoded = jsonDecode(utf8.decode(res.bodyBytes));
          if (decoded is List) {
            return decoded
                .whereType<Map<String, dynamic>>()
                .map(AppNotification.fromJson)
                .toList();
          }
        }
      } catch (_) {
        // Thử cổng dự phòng hoặc trả null để worker retry
      }
    }
    return null;
  }

  static Future<CurrentWeather?> _fetchWeather(
    http.Client client,
    String baseUrl, {
    double? lat,
    double? lon,
  }) async {
    final query = (lat != null && lon != null) ? '?lat=$lat&lon=$lon' : '';
    for (final base in _candidateBaseUrls(baseUrl)) {
      try {
        final uri = Uri.parse('$base/weather/current$query');
        final res = await client.get(uri).timeout(const Duration(seconds: 8));
        if (res.statusCode == 200) {
          final decoded = jsonDecode(utf8.decode(res.bodyBytes));
          if (decoded is Map<String, dynamic>) {
            return CurrentWeather.fromJson(decoded);
          }
        }
      } catch (_) {
        // Thử cổng dự phòng hoặc bỏ qua
      }
    }
    return null;
  }
}
