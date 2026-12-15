import 'dart:async';
import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

/// Trạng thái kết nối mạng tối giản toàn ứng dụng.
class NetworkStatus {
  NetworkStatus._();
  static final NetworkStatus instance = NetworkStatus._();

  final ValueNotifier<bool> isOffline = ValueNotifier<bool>(false);

  void markOnline() {
    if (isOffline.value) isOffline.value = false;
  }

  void markOffline() {
    if (!isOffline.value) isOffline.value = true;
  }

  static bool isTransportError(Object error) {
    return error is TimeoutException || isConnectionFailure(error);
  }

  /// True only for actual socket/connection failures (not a single slow request timing out).
  static bool isConnectionFailure(Object error) {
    if (error is SocketException || error is http.ClientException) {
      return true;
    }
    final msg = error.toString().toLowerCase();
    return msg.contains('socketexception') ||
        msg.contains('connection refused') ||
        msg.contains('failed host lookup') ||
        msg.contains('network is unreachable') ||
        msg.contains('connection reset');
  }
}
