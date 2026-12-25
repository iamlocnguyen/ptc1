import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';
import 'offline_image_cache_service.dart';

/// Persistent local cache for recently viewed restaurants, their menus, and reviews.
///
/// Uses [SharedPreferences] with:
/// - Per-user namespace (`user_<id>` or `guest`) for the recently viewed list so
///   switching accounts never leaks viewing history.
/// - LRU eviction bounded to [maxViewedRestaurants] items per scope, while pinning
///   favorited restaurant IDs so saved places keep their cached menus and reviews.
/// - Serialized write chains to prevent concurrent LRU index races.
class OfflineViewedCacheService extends ChangeNotifier {
  OfflineViewedCacheService._();

  /// Shared singleton instance.
  static final OfflineViewedCacheService instance = OfflineViewedCacheService._();

  static const String _viewedListPrefix = 'offline_viewed_restaurants_v1_';
  static const String _viewedTimestampPrefix = 'offline_viewed_ts_v1_';
  static const String _dishesIndexKey = 'offline_viewed_dishes_index_v1';
  static const String _dishesItemPrefix = 'offline_viewed_dishes_r_';
  static const String _reviewsIndexKey = 'offline_viewed_reviews_index_v1';
  static const String _reviewsItemPrefix = 'offline_viewed_reviews_r_';

  /// Maximum number of recently viewed restaurants kept per user/guest scope.
  static const int maxViewedRestaurants = 25;

  /// Hard ceiling on cached dish/review entries (including pinned favorites).
  static const int maxHardEntries = 40;

  /// Maximum number of review items persisted per restaurant.
  static const int maxCachedReviewsPerRestaurant = 20;

  SharedPreferences? _customPrefs;
  final Map<String, List<Restaurant>> _recentMemory = {};
  final Map<String, Map<int, String>> _timestampMemory = {};
  final Map<int, List<Dish>> _dishesMemory = {};
  final Map<int, RestaurantReviewsData> _reviewsMemory = {};

  Future<void> _viewedWriteChain = Future<void>.value();
  Future<void> _dishesWriteChain = Future<void>.value();
  Future<void> _reviewsWriteChain = Future<void>.value();

  /// Allows injecting a mock [SharedPreferences] instance during manual or automated tests.
  void setMockPrefs(SharedPreferences? prefs) {
    _customPrefs = prefs;
    clearMemoryCache();
  }

  /// Clears in-memory caches (e.g. on logout) while preserving per-user disk snapshots.
  void clearMemoryCache() {
    _recentMemory.clear();
    _timestampMemory.clear();
    _dishesMemory.clear();
    _reviewsMemory.clear();
    notifyListeners();
  }

  String _scopeKey(int? userId) => (userId != null && userId > 0) ? 'u_$userId' : 'guest';

  Future<SharedPreferences?> _getPrefs() async {
    if (_customPrefs != null) return _customPrefs;
    try {
      return await SharedPreferences.getInstance();
    } catch (e) {
      debugPrint('Error opening SharedPreferences for offline cache: $e');
      return null;
    }
  }

  Future<void> _enqueueViewedWrite(Future<void> Function() task) {
    final next = _viewedWriteChain.then((_) => task()).catchError((Object e) {
      debugPrint('Error in offline viewed write chain: $e');
    });
    _viewedWriteChain = next;
    return next;
  }

  Future<void> _enqueueDishesWrite(Future<void> Function() task) {
    final next = _dishesWriteChain.then((_) => task()).catchError((Object e) {
      debugPrint('Error in offline dishes write chain: $e');
    });
    _dishesWriteChain = next;
    return next;
  }

  Future<void> _enqueueReviewsWrite(Future<void> Function() task) {
    final next = _reviewsWriteChain.then((_) => task()).catchError((Object e) {
      debugPrint('Error in offline reviews write chain: $e');
    });
    _reviewsWriteChain = next;
    return next;
  }

  /// Loads and parses the recently viewed restaurants list for [userId] (or guest).
  ///
  /// Corrupt entries are skipped safely without throwing.
  Future<List<Restaurant>> getRecentRestaurants({int? userId}) async {
    final scope = _scopeKey(userId);
    final cached = _recentMemory[scope];
    if (cached != null) return List<Restaurant>.unmodifiable(cached);

    final prefs = await _getPrefs();
    final list = <Restaurant>[];
    if (prefs != null) {
      try {
        final raw = prefs.getString('$_viewedListPrefix$scope');
        if (raw != null && raw.isNotEmpty) {
          final decoded = jsonDecode(raw);
          if (decoded is List) {
            for (final item in decoded) {
              if (item is Map<String, dynamic>) {
                try {
                  list.add(Restaurant.fromJson(item));
                } catch (_) {
                  // Skip malformed individual records safely.
                }
              } else if (item is Map) {
                try {
                  list.add(Restaurant.fromJson(Map<String, dynamic>.from(item)));
                } catch (_) {
                  // Skip malformed individual records safely.
                }
              }
            }
          }
        }
      } catch (e) {
        debugPrint('Error loading offline viewed restaurants: $e');
      }
    }
    _recentMemory[scope] = list;
    return List<Restaurant>.unmodifiable(list);
  }

  /// Returns the last-viewed ISO-8601 UTC timestamp map (`restaurantId -> iso`) for [userId].
  Future<Map<int, String>> getViewedTimestamps({int? userId}) async {
    final scope = _scopeKey(userId);
    final cached = _timestampMemory[scope];
    if (cached != null) return Map<int, String>.unmodifiable(cached);

    final prefs = await _getPrefs();
    final map = <int, String>{};
    if (prefs != null) {
      try {
        final raw = prefs.getString('$_viewedTimestampPrefix$scope');
        if (raw != null && raw.isNotEmpty) {
          final decoded = jsonDecode(raw);
          if (decoded is Map) {
            decoded.forEach((k, v) {
              final id = int.tryParse(k.toString());
              if (id != null && v is String && v.isNotEmpty) {
                map[id] = v;
              }
            });
          }
        }
      } catch (e) {
        debugPrint('Error loading offline viewed timestamps: $e');
      }
    }
    _timestampMemory[scope] = map;
    return Map<int, String>.unmodifiable(map);
  }

  /// Looks up a single cached restaurant by [restaurantId] in [userId]'s scope.
  ///
  /// Returns `null` if [restaurantId] <= 0 or no cached snapshot exists.
  Future<Restaurant?> getRestaurant(int restaurantId, {int? userId}) async {
    if (restaurantId <= 0) return null;
    final list = await getRecentRestaurants(userId: userId);
    for (final r in list) {
      if (r.id == restaurantId) return r;
    }
    return null;
  }

  /// Records [restaurant] as viewed (moving it to index 0) in [userId]'s LRU list.
  ///
  /// When [preserveExistingDetails] is `true`, richer cached fields (licenses,
  /// phone, opening hours, description, recommendation) are retained if the newly
  /// passed [restaurant] came from a lightweight object such as `UserHistoryItem`.
  Future<void> recordViewedRestaurant(
    Restaurant restaurant, {
    int? userId,
    bool preserveExistingDetails = false,
  }) {
    if (restaurant.id <= 0) return Future<void>.value();
    return _enqueueViewedWrite(() async {
      final scope = _scopeKey(userId);
      final current = List<Restaurant>.from(await getRecentRestaurants(userId: userId));
      final timestamps = Map<int, String>.from(await getViewedTimestamps(userId: userId));

      final existingIdx = current.indexWhere((r) => r.id == restaurant.id);
      Restaurant toStore = restaurant;
      if (existingIdx >= 0) {
        final existing = current.removeAt(existingIdx);
        if (preserveExistingDetails) {
          toStore = _mergePreservingRicherDetails(existing, restaurant);
        }
      }

      current.insert(0, toStore);
      timestamps[toStore.id] = DateTime.now().toUtc().toIso8601String();
      OfflineImageCacheService.instance.prefetch([toStore.storeImageUrl, toStore.imageUrl]);

      if (current.length > maxViewedRestaurants) {
        final evicted = current.sublist(maxViewedRestaurants);
        for (final r in evicted) {
          timestamps.remove(r.id);
        }
        current.removeRange(maxViewedRestaurants, current.length);
      }

      _recentMemory[scope] = current;
      _timestampMemory[scope] = timestamps;

      final prefs = await _getPrefs();
      if (prefs != null) {
        try {
          await prefs.setString(
            '$_viewedListPrefix$scope',
            jsonEncode(current.map((r) => r.toJson()).toList()),
          );
          await prefs.setString(
            '$_viewedTimestampPrefix$scope',
            jsonEncode(timestamps.map((k, v) => MapEntry(k.toString(), v))),
          );
        } catch (e) {
          debugPrint('Error saving offline viewed restaurant: $e');
        }
      }
      notifyListeners();
    });
  }

  /// Updates an existing cached restaurant snapshot with fresher metadata (e.g. from
  /// `GET /restaurants/{id}` or after a rating update) without changing list ordering
  /// unless the restaurant is not yet stored.
  Future<void> saveRestaurantDetails(Restaurant restaurant, {int? userId}) {
    if (restaurant.id <= 0) return Future<void>.value();
    return _enqueueViewedWrite(() async {
      final scope = _scopeKey(userId);
      final current = List<Restaurant>.from(await getRecentRestaurants(userId: userId));
      final idx = current.indexWhere((r) => r.id == restaurant.id);
      if (idx >= 0) {
        current[idx] = restaurant;
      } else {
        current.insert(0, restaurant);
        if (current.length > maxViewedRestaurants) {
          current.removeRange(maxViewedRestaurants, current.length);
        }
      }
      _recentMemory[scope] = current;
      OfflineImageCacheService.instance.prefetch([restaurant.storeImageUrl, restaurant.imageUrl]);

      final prefs = await _getPrefs();
      if (prefs != null) {
        try {
          await prefs.setString(
            '$_viewedListPrefix$scope',
            jsonEncode(current.map((r) => r.toJson()).toList()),
          );
        } catch (e) {
          debugPrint('Error updating offline restaurant details: $e');
        }
      }
      notifyListeners();
    });
  }

  Restaurant _mergePreservingRicherDetails(Restaurant existing, Restaurant incoming) {
    return existing.copyWith(
      name: incoming.name.trim().isNotEmpty ? incoming.name : existing.name,
      address: (incoming.address?.trim().isNotEmpty ?? false) ? incoming.address : existing.address,
      phone: (incoming.phone?.trim().isNotEmpty ?? false) ? incoming.phone : existing.phone,
      description: (incoming.description?.trim().isNotEmpty ?? false)
          ? incoming.description
          : existing.description,
      openTime: (incoming.openTime?.trim().isNotEmpty ?? false) ? incoming.openTime : existing.openTime,
      closeTime: (incoming.closeTime?.trim().isNotEmpty ?? false) ? incoming.closeTime : existing.closeTime,
      latitude: incoming.latitude != 0 ? incoming.latitude : existing.latitude,
      longitude: incoming.longitude != 0 ? incoming.longitude : existing.longitude,
      isSponsor: incoming.isSponsor || existing.isSponsor,
      rating: incoming.rating ?? existing.rating,
      adminRating: incoming.adminRating ?? existing.adminRating,
      distanceMeters: incoming.distanceMeters ?? existing.distanceMeters,
      distanceKm: incoming.distanceKm ?? existing.distanceKm,
      serviceLicenses: incoming.serviceLicenses.isNotEmpty ? incoming.serviceLicenses : existing.serviceLicenses,
      licenseBadges: incoming.licenseBadges.isNotEmpty ? incoming.licenseBadges : existing.licenseBadges,
      serviceLicenseImages: incoming.serviceLicenseImages.isNotEmpty
          ? incoming.serviceLicenseImages
          : existing.serviceLicenseImages,
      mapsUrl: incoming.mapsUrl ?? existing.mapsUrl,
      reviewsCount: incoming.reviewsCount > 0 ? incoming.reviewsCount : existing.reviewsCount,
      isOpen: incoming.isOpen ?? existing.isOpen,
      openStatus: incoming.openStatus ?? existing.openStatus,
      openStatusRaw: incoming.openStatusRaw ?? existing.openStatusRaw,
      rawImageUrl: (incoming.rawImageUrl?.trim().isNotEmpty ?? false)
          ? incoming.rawImageUrl
          : existing.rawImageUrl,
      recommendation: incoming.recommendation ?? existing.recommendation,
    );
  }

  /// Loads cached dishes for [restaurantId]. Returns `null` when nothing is cached.
  Future<List<Dish>?> getDishes(int restaurantId, {int? categoryId}) async {
    if (restaurantId <= 0) return null;
    List<Dish>? list = _dishesMemory[restaurantId];
    if (list == null) {
      final prefs = await _getPrefs();
      if (prefs == null) return null;
      try {
        final raw = prefs.getString('$_dishesItemPrefix$restaurantId');
        if (raw == null || raw.isEmpty) return null;
        final decoded = jsonDecode(raw);
        if (decoded is! List) return null;
        final parsed = <Dish>[];
        for (final item in decoded) {
          if (item is Map<String, dynamic>) {
            try {
              parsed.add(Dish.fromJson(item));
            } catch (_) {
              // Skip malformed dish entry safely.
            }
          } else if (item is Map) {
            try {
              parsed.add(Dish.fromJson(Map<String, dynamic>.from(item)));
            } catch (_) {
              // Skip malformed dish entry safely.
            }
          }
        }
        _dishesMemory[restaurantId] = parsed;
        list = parsed;
      } catch (e) {
        debugPrint('Error loading offline dishes for #$restaurantId: $e');
        return null;
      }
    }
    if (categoryId != null) {
      return List<Dish>.unmodifiable(list.where((d) => d.categoryId == categoryId));
    }
    return List<Dish>.unmodifiable(list);
  }

  /// Persists [dishes] for [restaurantId] using LRU eviction while keeping [pinnedIds].
  Future<void> saveDishes(
    int restaurantId,
    List<Dish> dishes, {
    Set<int> pinnedIds = const {},
  }) {
    if (restaurantId <= 0) return Future<void>.value();
    return _enqueueDishesWrite(() async {
      _dishesMemory[restaurantId] = List<Dish>.from(dishes);
      OfflineImageCacheService.instance.prefetch(dishes.map((d) => d.imageUrl));
      final prefs = await _getPrefs();
      if (prefs == null) return;
      try {
        await prefs.setString(
          '$_dishesItemPrefix$restaurantId',
          jsonEncode(dishes.map((d) => d.toJson()).toList()),
        );
        await _updateLruIndex(
          prefs: prefs,
          indexKey: _dishesIndexKey,
          itemPrefix: _dishesItemPrefix,
          touchedId: restaurantId,
          pinnedIds: pinnedIds,
          memoryMap: _dishesMemory,
        );
      } catch (e) {
        debugPrint('Error saving offline dishes for #$restaurantId: $e');
      }
    });
  }

  /// Loads cached community reviews for [restaurantId]. Returns `null` when nothing is cached.
  Future<RestaurantReviewsData?> getReviews(int restaurantId) async {
    if (restaurantId <= 0) return null;
    final mem = _reviewsMemory[restaurantId];
    if (mem != null) return mem;

    final prefs = await _getPrefs();
    if (prefs == null) return null;
    try {
      final raw = prefs.getString('$_reviewsItemPrefix$restaurantId');
      if (raw == null || raw.isEmpty) return null;
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) return null;
      final parsed = RestaurantReviewsData.fromJson(decoded);
      _reviewsMemory[restaurantId] = parsed;
      return parsed;
    } catch (e) {
      debugPrint('Error loading offline reviews for #$restaurantId: $e');
      return null;
    }
  }

  /// Persists [data] (capped at [maxCachedReviewsPerRestaurant]) using LRU eviction
  /// while keeping [pinnedIds].
  Future<void> saveReviews(
    int restaurantId,
    RestaurantReviewsData data, {
    Set<int> pinnedIds = const {},
  }) {
    if (restaurantId <= 0) return Future<void>.value();
    return _enqueueReviewsWrite(() async {
      final capped = RestaurantReviewsData(
        restaurantId: data.restaurantId,
        averageRating: data.averageRating,
        reviewsCount: data.reviewsCount,
        userReviewsCount: data.userReviewsCount,
        reviews: data.reviews.take(maxCachedReviewsPerRestaurant).toList(growable: false),
      );
      _reviewsMemory[restaurantId] = capped;
      final prefs = await _getPrefs();
      if (prefs == null) return;
      try {
        await prefs.setString(
          '$_reviewsItemPrefix$restaurantId',
          jsonEncode(capped.toJson(maxReviews: maxCachedReviewsPerRestaurant)),
        );
        await _updateLruIndex(
          prefs: prefs,
          indexKey: _reviewsIndexKey,
          itemPrefix: _reviewsItemPrefix,
          touchedId: restaurantId,
          pinnedIds: pinnedIds,
          memoryMap: _reviewsMemory,
        );
      } catch (e) {
        debugPrint('Error saving offline reviews for #$restaurantId: $e');
      }
    });
  }

  /// Moves [touchedId] to the front of the persisted LRU index and evicts oldest
  /// unpinned entries past [maxViewedRestaurants], enforcing [maxHardEntries].
  Future<void> _updateLruIndex<T>({
    required SharedPreferences prefs,
    required String indexKey,
    required String itemPrefix,
    required int touchedId,
    required Set<int> pinnedIds,
    required Map<int, T> memoryMap,
  }) async {
    final index = <int>[];
    final rawIdx = prefs.getString(indexKey);
    if (rawIdx != null && rawIdx.isNotEmpty) {
      try {
        final decoded = jsonDecode(rawIdx);
        if (decoded is List) {
          for (final entry in decoded) {
            final id = int.tryParse(entry.toString());
            if (id != null && id > 0) index.add(id);
          }
        }
      } catch (_) {}
    }

    index.remove(touchedId);
    index.insert(0, touchedId);

    // First evict oldest unpinned entries beyond maxViewedRestaurants.
    int i = index.length - 1;
    while (index.length > maxViewedRestaurants && i >= 0) {
      final candidate = index[i];
      if (!pinnedIds.contains(candidate) && candidate != touchedId) {
        index.removeAt(i);
        memoryMap.remove(candidate);
        await prefs.remove('$itemPrefix$candidate');
      }
      i--;
    }

    // Hard ceiling protects SharedPreferences size even with many favorited places.
    while (index.length > maxHardEntries) {
      final candidate = index.removeLast();
      if (candidate == touchedId) {
        index.insert(0, candidate);
        break;
      }
      memoryMap.remove(candidate);
      await prefs.remove('$itemPrefix$candidate');
    }

    await prefs.setString(indexKey, jsonEncode(index));
  }
}
