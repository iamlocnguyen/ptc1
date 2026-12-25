import 'package:flutter/foundation.dart' hide Category;
import 'package:http/http.dart' as http;
import '../../config/env.dart';
import '../network_status.dart';

/// DIP/ISP transport abstraction for HTTP requests with port fallback and 401 handling.
abstract interface class HttpTransport {
  Future<http.Response> sendWithFallback(
    Future<http.Response> Function(String baseUrl, http.Client client) makeRequest,
  );

  Map<String, String> buildHeaders([String? token]);
}

/// Default production [HttpTransport] wrapping `http.Client`, port fallback, and 401 notification.
class DefaultHttpTransport implements HttpTransport {
  final http.Client _client;
  final VoidCallback? Function()? _onUnauthorizedProvider;

  DefaultHttpTransport({
    http.Client? client,
    VoidCallback? Function()? onUnauthorizedProvider,
  })  : _client = client ?? http.Client(),
        _onUnauthorizedProvider = onUnauthorizedProvider;

  @override
  Map<String, String> buildHeaders([String? token]) => {
        'Content-Type': 'application/json',
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      };

  @override
  Future<http.Response> sendWithFallback(
    Future<http.Response> Function(String baseUrl, http.Client client) makeRequest,
  ) async {
    http.Response res;
    final primaryPort = Env.activePort;
    final primaryUrl = Env.baseUrlForPort(primaryPort);
    try {
      final attemptTimeout = NetworkStatus.instance.isOffline.value
          ? const Duration(seconds: 4)
          : const Duration(seconds: 8);
      res = await makeRequest(primaryUrl, _client).timeout(attemptTimeout);
    } catch (e) {
      if (!NetworkStatus.isTransportError(e)) {
        rethrow;
      }
      if (Env.hasOverride) {
        if (NetworkStatus.isConnectionFailure(e)) {
          NetworkStatus.instance.markOffline();
        }
        rethrow;
      }
      final fallbackPort = Env.alternatePort(primaryPort);
      final fallbackUrl = Env.baseUrlForPort(fallbackPort);
      try {
        res = await makeRequest(fallbackUrl, _client).timeout(const Duration(seconds: 4));
        if (res.statusCode < 400) {
          Env.activePort = fallbackPort;
        }
      } catch (fallbackErr) {
        if (NetworkStatus.isConnectionFailure(e) &&
            NetworkStatus.isConnectionFailure(fallbackErr)) {
          NetworkStatus.instance.markOffline();
        }
        rethrow;
      }
    }
    if (res.statusCode < 500) {
      NetworkStatus.instance.markOnline();
    }
    if (res.statusCode == 401) {
      final path = res.request?.url.path ?? '';
      if (!path.contains('/auth/')) {
        _onUnauthorizedProvider?.call()?.call();
      }
    }
    return res;
  }
}
