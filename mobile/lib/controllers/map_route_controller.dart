import '../models/models.dart';
import 'disposable_controller.dart';

/// Pure Dart SRP controller for MapScreen routing state & async race-condition protection (MOB-002 / DEC-016).
class MapRouteController extends SafeChangeNotifier {
  Restaurant? _selectedRestaurant;
  int _activeRequestNonce = 0;
  bool _isLoadingRoute = false;
  String? _routeError;

  Restaurant? get selectedRestaurant => _selectedRestaurant;
  int get activeRequestNonce => _activeRequestNonce;
  bool get isLoadingRoute => _isLoadingRoute;
  String? get routeError => _routeError;

  /// Begins a new route request and returns its monotonic nonce to guard against stale responses.
  int beginRouteRequest(Restaurant target) {
    _selectedRestaurant = target;
    _activeRequestNonce += 1;
    _isLoadingRoute = true;
    _routeError = null;
    safeNotifyListeners();
    return _activeRequestNonce;
  }

  /// Completes a route request only if [nonce] still matches the latest request and controller is alive.
  bool completeRouteRequest(int nonce, {String? error}) {
    if (isDisposed || nonce != _activeRequestNonce) {
      return false;
    }
    _isLoadingRoute = false;
    _routeError = error;
    safeNotifyListeners();
    return true;
  }

  /// Resets all routing state safely (e.g., on user logout) and invalidates any in-flight requests.
  void resetRouteState() {
    _activeRequestNonce += 1;
    _selectedRestaurant = null;
    _isLoadingRoute = false;
    _routeError = null;
    safeNotifyListeners();
  }
}
