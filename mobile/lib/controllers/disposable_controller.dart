import 'package:flutter/foundation.dart';

/// Base ChangeNotifier that prevents `notifyListeners()` after `dispose()` (S5/S7 lifecycle safety).
abstract class SafeChangeNotifier extends ChangeNotifier {
  bool _disposed = false;

  bool get isDisposed => _disposed;

  @protected
  void safeNotifyListeners() {
    if (!_disposed) {
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
