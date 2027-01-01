import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';

/// Shared Riverpod providers for session, profile, location, and search radius (Section 3.3.2).

const double kDefaultSearchRadiusKm = 3.0;
const double kMinSearchRadiusKm = 1.0;
const double kMaxSearchRadiusKm = 5.0;
const String _kRadiusPrefsKey = 'ptc1_search_radius_km_v1';

/// Holds the current authenticated user session (null in Guest mode).
final currentUserProvider = StateProvider<RoleLoginResponse?>((ref) => null);

/// Holds the current user's health & dining profile (null when guest or unloaded).
final userProfileProvider = StateProvider<UserProfile?>((ref) => null);

/// Holds the latest resolved user coordinates (null triggers default VNUA hub).
class UserLocationState {
  final double? lat;
  final double? lon;
  final bool isDefaultReference;

  const UserLocationState({
    this.lat,
    this.lon,
    this.isDefaultReference = false,
  });
}

final userLocationProvider = StateProvider<UserLocationState>(
  (ref) => const UserLocationState(),
);

/// Manages search radius R in [1.0, 5.0] km (default 3.0 km), persisted on device
/// and shared across MapScreen and contextual recommendations (FR-U09, Section 3.4.3).
class SearchRadiusNotifier extends StateNotifier<double> {
  SearchRadiusNotifier() : super(kDefaultSearchRadiusKm) {
    _load();
  }

  Future<void> _load() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final saved = prefs.getDouble(_kRadiusPrefsKey);
      if (saved != null && saved >= kMinSearchRadiusKm && saved <= kMaxSearchRadiusKm) {
        state = saved;
      }
    } catch (_) {
      // Keep default 3.0 km if storage is unavailable.
    }
  }

  Future<void> setRadiusKm(double value) async {
    final clamped = value.clamp(kMinSearchRadiusKm, kMaxSearchRadiusKm).toDouble();
    state = clamped;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setDouble(_kRadiusPrefsKey, clamped);
    } catch (_) {
      // Non-fatal persistence failure.
    }
  }
}

final searchRadiusKmProvider = StateNotifierProvider<SearchRadiusNotifier, double>(
  (ref) => SearchRadiusNotifier(),
);
