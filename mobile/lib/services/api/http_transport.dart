import 'package:flutter/foundation.dart' hide Category;
import 'package:http/http.dart' as http;
import '../../config/env.dart';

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
    try {
      res = await makeRequest(Env.baseUrl, _client);
    } catch (e) {
      final errStr = e.toString().toLowerCase();
      final isConnError = errStr.contains('failed to fetch') ||
          errStr.contains('connection refused') ||
          errStr.contains('socketexception') ||
          errStr.contains('clientexception');
      if (isConnError) {
        final originalPort = Env.activePort;
        Env.switchPort();
        try {
          res = await makeRequest(Env.baseUrl, _client);
          if (res.statusCode >= 400) {
            Env.activePort = originalPort;
          }
        } catch (_) {
          Env.activePort = originalPort;
          rethrow;
        }
      } else {
        rethrow;
      }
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
