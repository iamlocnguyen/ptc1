import 'package:flutter/foundation.dart';

class Env {
  static const String _override = String.fromEnvironment('API_BASE_URL');
  static int activePort = 8001;

  /// Clean, Google-Maps-like raster tiles via Carto Voyager (free, no API key) + OSM fallback.
  static const String mapTileUrlTemplate =
      'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png';
  static const List<String> mapTileSubdomains = <String>['a', 'b', 'c', 'd'];
  static const String mapFallbackTileUrl =
      'https://tile.openstreetmap.org/{z}/{x}/{y}.png';

  static bool get hasOverride => _override.isNotEmpty;

  static String get baseUrl => baseUrlForPort(activePort);

  static String baseUrlForPort(int port) {
    if (_override.isNotEmpty) return _override;
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:$port/api/v1'; // Android Emulator loopback
    }
    return 'http://localhost:$port/api/v1'; // Windows Desktop / Web / iOS Simulator
  }

  static int alternatePort(int port) => (port == 8001) ? 8000 : 8001;

  static void switchPort() {
    activePort = alternatePort(activePort);
  }

  /// Chuẩn hoá URL ảnh media từ Backend thành URL `http`/`https` tuyệt đối an toàn.
  ///
  /// - Trả `null` nếu [raw] rỗng, chứa `..` (path traversal), hoặc dùng scheme không phải
  ///   `http`/`https` (chặn `javascript:`, `file:`, `data:`...).
  /// - Giữ nguyên URL tuyệt đối hợp lệ (ví dụ Cloudinary `https://res.cloudinary.com/...`).
  /// - Với đường dẫn tương đối bắt đầu bằng `/` (ví dụ `/uploads/license-proofs/...`),
  ///   nối theo **origin** của [baseUrl] (không gắn `/api/v1`).
  static String? resolveMediaUrl(String? raw) {
    final value = raw?.trim();
    if (value == null || value.isEmpty) return null;

    if (value.startsWith('//')) {
      return resolveMediaUrl('https:$value');
    }

    final parsed = Uri.tryParse(value);
    if (parsed == null) return null;

    if (parsed.hasScheme) {
      final isHttp = parsed.scheme == 'http' || parsed.scheme == 'https';
      return (isHttp && parsed.host.isNotEmpty) ? value : null;
    }

    // Chỉ chấp nhận đường dẫn tương đối gốc `/` và chặn path traversal `..`
    if (!value.startsWith('/') || value.contains('..')) return null;

    final origin = Uri.tryParse(baseUrl);
    if (origin == null || !origin.hasScheme || origin.host.isEmpty) return null;

    return Uri(
      scheme: origin.scheme,
      host: origin.host,
      port: origin.hasPort ? origin.port : null,
      path: parsed.path,
      query: parsed.hasQuery ? parsed.query : null,
    ).toString();
  }
}
