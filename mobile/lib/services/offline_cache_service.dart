import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';
import '../utils/location_guard.dart';

/// Dịch vụ lưu trữ cache ngoại tuyến gọn nhẹ bằng SharedPreferences + JSON (không thêm dependency).
///
/// Hỗ trợ:
/// - Cache danh sách quán, gợi ý Trang chủ/Khám phá, thời tiết, thông báo và lịch sử xem quán (cô lập theo `userId`).
/// - Cache thực đơn theo cơ chế LRU tối đa [maxDishRestaurants] quán (ưu tiên giữ quán đã yêu thích).
/// - Phân biệt lỗi mất kết nối mạng (`isTransportError`) với lỗi HTTP nghiệp vụ (4xx/5xx) để bật/tắt [isOffline].
/// - Chế độ chọn món ngẫu nhiên Gacha offline lọc theo ngân sách/dị ứng lưu cục bộ trên máy.
class OfflineCacheService {
  OfflineCacheService._();
  static final OfflineCacheService instance = OfflineCacheService._();

  static const String restaurantsKey = 'offline_restaurants_v1';
  static const String contextualKey = 'offline_contextual_v1';
  static const String curatedHubKey = 'offline_curated_hub_v1';
  static const String weatherKey = 'offline_weather_v1';
  static const String notificationsKey = 'offline_notifications_v1';
  static const String dishesIndexKey = 'offline_dishes_index_v1';
  static const String dishesItemPrefix = 'offline_dishes_r_';
  static const String userHistoryPrefix = 'offline_user_history_';
  static const String lastSyncAtKey = 'offline_last_sync_at_v1';

  static const int maxDishRestaurants = 8;
  static const int maxHardDishRestaurants = 12;
  static const int maxCachedRestaurants = 100;

  /// Trạng thái ngoại tuyến hiện tại (chỉ bật khi gặp lỗi kết nối mạng/timeout và fallback cache).
  final ValueNotifier<bool> isOffline = ValueNotifier<bool>(false);

  /// Thời điểm đồng bộ dữ liệu trực tuyến thành công gần nhất.
  final ValueNotifier<DateTime?> lastSyncedAt = ValueNotifier<DateTime?>(null);

  SharedPreferences? _customPrefs;
  Future<void> _dishWriteChain = Future<void>.value();
  List<Restaurant>? _memRestaurants;

  @visibleForTesting
  void setMockPrefs(SharedPreferences? prefs) {
    _customPrefs = prefs;
    _memRestaurants = null;
  }

  Future<SharedPreferences?> _getPrefs() async {
    if (_customPrefs != null) return _customPrefs;
    try {
      return await SharedPreferences.getInstance();
    } catch (_) {
      return null;
    }
  }

  /// Kiểm tra một lỗi có phải lỗi vận chuyển mạng/timeout (mất kết nối tới Backend) hay không.
  ///
  /// Lưu ý: Lỗi HTTP 4xx/500 do server trả về KHÔNG phải lỗi transport và trả `false`.
  static bool isTransportError(Object error) {
    if (error is TimeoutException || error is http.ClientException) {
      return true;
    }
    final lower = error.toString().toLowerCase();
    return lower.contains('socketexception') ||
        lower.contains('failed to fetch') ||
        lower.contains('connection refused') ||
        lower.contains('connection reset') ||
        lower.contains('connection closed') ||
        lower.contains('network is unreachable') ||
        lower.contains('failed host lookup') ||
        lower.contains('timed out') ||
        lower.contains('quá thời gian');
  }

  /// Ghi nhận kết nối mạng hoạt động bình thường.
  void markOnline() {
    if (isOffline.value) {
      isOffline.value = false;
    }
    final now = DateTime.now();
    lastSyncedAt.value = now;
    _saveLastSyncTimestamp(now).ignore();
  }

  /// Ghi nhận đang ở chế độ ngoại tuyến.
  void markOffline() {
    if (!isOffline.value) {
      isOffline.value = true;
    }
  }

  Future<void> _saveLastSyncTimestamp(DateTime dt) async {
    final prefs = await _getPrefs();
    await prefs?.setInt(lastSyncAtKey, dt.millisecondsSinceEpoch);
  }

  Future<void> saveRawString(String key, String rawJson) async {
    if (rawJson.trim().isEmpty) return;
    try {
      final prefs = await _getPrefs();
      await prefs?.setString(key, rawJson);
    } catch (e) {
      debugPrint('OfflineCacheService.saveRawString($key) error: $e');
    }
  }

  Future<String?> loadRawString(String key) async {
    try {
      final prefs = await _getPrefs();
      final raw = prefs?.getString(key);
      if (raw == null || raw.trim().isEmpty) return null;
      return raw;
    } catch (e) {
      debugPrint('OfflineCacheService.loadRawString($key) error: $e');
      return null;
    }
  }

  // ============================================================================
  // 1. QUÁN ĂN, GỢI Ý, THỜI TIẾT & THÔNG BÁO
  // ============================================================================

  Future<void> saveRestaurantsRaw(String rawJson) async {
    try {
      final decoded = jsonDecode(rawJson);
      if (decoded is! List) return;
      final capped = decoded.take(maxCachedRestaurants).toList();
      _memRestaurants = capped.whereType<Map<String, dynamic>>().map(Restaurant.fromJson).toList();
      await saveRawString(restaurantsKey, jsonEncode(capped));
    } catch (_) {}
  }

  Future<List<Restaurant>?> loadRestaurants() async {
    if (_memRestaurants != null) {
      return List<Restaurant>.unmodifiable(_memRestaurants!);
    }
    final raw = await loadRawString(restaurantsKey);
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! List) return null;
      _memRestaurants = decoded.whereType<Map<String, dynamic>>().map(Restaurant.fromJson).toList();
      return List<Restaurant>.unmodifiable(_memRestaurants!);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveContextualRaw(String rawJson) => saveRawString(contextualKey, rawJson);

  Future<ContextualRecommendation?> loadContextual() async {
    final raw = await loadRawString(contextualKey);
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) return null;
      return ContextualRecommendation.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveCuratedHubRaw(String rawJson) => saveRawString(curatedHubKey, rawJson);

  Future<CuratedHubResponse?> loadCuratedHub() async {
    final raw = await loadRawString(curatedHubKey);
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) return null;
      return CuratedHubResponse.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveWeatherRaw(String rawJson) => saveRawString(weatherKey, rawJson);

  Future<CurrentWeather?> loadWeather() async {
    final raw = await loadRawString(weatherKey);
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) return null;
      return CurrentWeather.fromJson(decoded);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveNotificationsRaw(String rawJson) async {
    try {
      final decoded = jsonDecode(rawJson);
      if (decoded is List) {
        final capped = decoded.take(30).toList();
        await saveRawString(notificationsKey, jsonEncode(capped));
      }
    } catch (_) {}
  }

  Future<List<AppNotification>?> loadNotifications() async {
    final raw = await loadRawString(notificationsKey);
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! List) return null;
      return decoded.whereType<Map<String, dynamic>>().map(AppNotification.fromJson).toList();
    } catch (_) {
      return null;
    }
  }

  // ============================================================================
  // 2. LỊCH SỬ XEM QUÁN (CÔ LẬP TUYỆT ĐỐI THEO USER_ID)
  // ============================================================================

  static String _historyKey(int userId) => '$userHistoryPrefix${userId}_v1';

  Future<void> saveUserHistory(int userId, List<UserHistoryItem> items) async {
    if (userId <= 0) return;
    try {
      final capped = items.take(50).map((e) => e.toJson()).toList();
      await saveRawString(_historyKey(userId), jsonEncode(capped));
    } catch (e) {
      debugPrint('saveUserHistory error: $e');
    }
  }

  Future<List<UserHistoryItem>?> loadUserHistory(int userId, {String? actionType}) async {
    if (userId <= 0) return null;
    final raw = await loadRawString(_historyKey(userId));
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! List) return null;
      final items = decoded.whereType<Map<String, dynamic>>().map(UserHistoryItem.fromJson);
      if (actionType != null && actionType.isNotEmpty) {
        return items.where((i) => i.actionType == actionType).toList();
      }
      return items.toList();
    } catch (_) {
      return null;
    }
  }

  // ============================================================================
  // 3. THỰC ĐƠN TỪNG QUÁN (LRU CACHE GIỚI HẠN DUNG LƯỢNG CHO PTC1_LITE)
  // ============================================================================

  static String _dishesKey(int restaurantId) => '$dishesItemPrefix${restaurantId}_v1';

  Future<void> saveRestaurantDishesRaw(
    int restaurantId,
    String rawJson, {
    Set<int> pinnedRestaurantIds = const {},
  }) {
    if (restaurantId <= 0 || rawJson.trim().isEmpty) return Future<void>.value();
    final next = _dishWriteChain.then((_) async {
      try {
        final prefs = await _getPrefs();
        if (prefs == null) return;
        await prefs.setString(_dishesKey(restaurantId), rawJson);

        final index = (prefs.getStringList(dishesIndexKey) ?? [])
            .map((e) => int.tryParse(e) ?? 0)
            .where((id) => id > 0 && id != restaurantId)
            .toList();
        index.add(restaurantId);

        // Xóa entry cũ nhất (ưu tiên giữ lại các quán đã lưu yêu thích trong giới hạn cứng)
        while (index.length > maxDishRestaurants) {
          final evictIdx = index.indexWhere((id) => !pinnedRestaurantIds.contains(id));
          if (evictIdx >= 0) {
            final removedId = index.removeAt(evictIdx);
            await prefs.remove(_dishesKey(removedId));
          } else if (index.length > maxHardDishRestaurants) {
            final removedId = index.removeAt(0);
            await prefs.remove(_dishesKey(removedId));
          } else {
            break;
          }
        }
        await prefs.setStringList(dishesIndexKey, index.map((e) => e.toString()).toList());
      } catch (e) {
        debugPrint('saveRestaurantDishesRaw error: $e');
      }
    });
    _dishWriteChain = next.catchError((_) {});
    return next;
  }

  Future<List<Dish>?> loadRestaurantDishes(int restaurantId, {int? categoryId}) async {
    if (restaurantId <= 0) return null;
    final raw = await loadRawString(_dishesKey(restaurantId));
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! List) return null;
      final dishes = decoded.whereType<Map<String, dynamic>>().map(Dish.fromJson);
      if (categoryId != null) {
        return dishes.where((d) => d.categoryId == categoryId).toList();
      }
      return dishes.toList();
    } catch (_) {
      return null;
    }
  }

  // ============================================================================
  // 4. GACHA "HÔM NAY ĂN GÌ?" CHẠY 100% OFFLINE TỪ CACHE + KHẨU VỊ CỤC BỘ
  // ============================================================================

  /// Chọn ngẫu nhiên một gợi ý quán ăn (kèm món ăn nếu có trong LRU cache) từ dữ liệu offline.
  ///
  /// Trả `null` nếu thiết bị chưa có bất kỳ quán nào trong cache (tuyệt đối không bịa dữ liệu giả `DEC-014`).
  Future<LuckyPickResponse?> pickOfflineLucky({
    int? userId,
    double? lat,
    double? lon,
    Random? rng,
  }) async {
    final restaurants = await loadRestaurants();
    if (restaurants == null || restaurants.isEmpty) return null;

    final prefs = await _getPrefs();
    final budgetMealMax = prefs?.getDouble('student_budget_meal_max');
    final maxBudget = prefs?.getDouble('student_max_budget');
    final savedAllergies = <String>[
      ...(prefs?.getStringList('student_allergies_v1') ?? const []),
      if (userId != null) ...(prefs?.getStringList('onboarding_allergies_$userId') ?? const []),
    ].map((e) => e.trim().toLowerCase()).where((e) => e.isNotEmpty).toSet();

    final indexIds = (prefs?.getStringList(dishesIndexKey) ?? [])
        .map((e) => int.tryParse(e) ?? 0)
        .where((id) => id > 0)
        .toList();

    final dishesByRestaurant = <int, List<Dish>>{};
    for (final rid in indexIds) {
      final dishes = await loadRestaurantDishes(rid);
      if (dishes != null && dishes.isNotEmpty) {
        dishesByRestaurant[rid] = dishes;
      }
    }

    final eligiblePairs = <({Restaurant restaurant, Dish? dish})>[];
    final effectiveBudgetCap = budgetMealMax ?? maxBudget;

    for (final r in restaurants) {
      final menu = dishesByRestaurant[r.id];
      if (menu != null && menu.isNotEmpty) {
        final safeDishes = menu.where((d) {
          if (!d.isAvailable) return false;
          if (effectiveBudgetCap != null &&
              effectiveBudgetCap > 0 &&
              d.price > 0 &&
              d.price > effectiveBudgetCap) {
            return false;
          }
          if (savedAllergies.isNotEmpty) {
            final dishAllergens = d.allergens.map((a) => a.toLowerCase()).toSet();
            if (dishAllergens.intersection(savedAllergies).isNotEmpty) return false;
            final nameLower = '${d.name} ${d.description ?? ''}'.toLowerCase();
            if (savedAllergies.any(nameLower.contains)) return false;
          }
          return true;
        }).toList();

        if (safeDishes.isNotEmpty) {
          final random = rng ?? Random();
          eligiblePairs.add((
            restaurant: r,
            dish: safeDishes[random.nextInt(safeDishes.length)],
          ));
        }
      } else {
        eligiblePairs.add((restaurant: r, dish: null));
      }
    }

    final pool = eligiblePairs.isNotEmpty
        ? eligiblePairs
        : restaurants.map((r) => (restaurant: r, dish: null)).toList();

    final picked = pool[(rng ?? Random()).nextInt(pool.length)];
    final r = picked.restaurant;
    final distKm = (lat != null && lon != null)
        ? LocationGuard.distanceKm(lat, lon, r.latitude, r.longitude)
        : r.distanceKm;

    final cachedWeather = await loadWeather();
    final explanationParts = <String>['Chọn ngẫu nhiên ngoại tuyến từ dữ liệu đã lưu'];
    if (distKm != null) {
      explanationParts.add('Cách bạn khoảng ${distKm.toStringAsFixed(1)} km');
    }
    if (picked.dish != null) {
      explanationParts.add('Gợi ý món: ${picked.dish!.displayName}');
    }
    final explanationText = explanationParts.join(' · ');

    final featuredDish = picked.dish != null
        ? FeaturedDish(
            id: picked.dish!.id,
            name: picked.dish!.name,
            price: picked.dish!.price,
            calories: picked.dish!.calories,
            imageUrl: picked.dish!.imageUrl,
            categoryId: picked.dish!.categoryId,
            dietaryTags: picked.dish!.dietaryTags,
            bestSeller: picked.dish!.bestSeller,
          )
        : (r.recommendation?.featuredDish ??
            FeaturedDish(
              id: 0,
              name: r.displayName,
              price: 0,
            ));

    final restaurantWithMeta = r.copyWith(
      distanceKm: distKm,
      recommendation: RestaurantRecommendation(
        score: r.recommendation?.score ?? 75.0,
        featuredDish: featuredDish,
        badges: const ['Ngoại tuyến'],
        explanation: explanationText,
      ),
    );

    return LuckyPickResponse(
      context: RecommendationContext(
        mealPeriod: 'Ngoại tuyến',
        mealTimeRange: '',
        weatherDesc: cachedWeather?.description ?? '',
        targetCaloriesDisplay: '',
        disclaimer: 'Đề xuất ngoại tuyến từ dữ liệu đã lưu trên thiết bị.',
      ),
      restaurant: restaurantWithMeta,
      quote: picked.dish != null
          ? 'Ngoại tuyến vẫn có món ngon: ${picked.dish!.displayName}!'
          : 'Gợi ý ngoại tuyến dành cho bạn: ${r.displayName}!',
    );
  }
}
