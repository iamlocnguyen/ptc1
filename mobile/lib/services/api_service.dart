import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart' hide Category;
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../l10n/app_language.dart';
import '../models/models.dart';
import 'api/domain_apis.dart';
import 'api/http_transport.dart';
import 'contracts/service_contracts.dart';
import 'favorite_restaurants_service.dart';
import 'offline_cache_service.dart';
import 'offline_sync_queue.dart';

class ApiService implements RestaurantApiPort, WeatherApiPort {
  final http.Client _client;
  final HttpTransport? _injectedTransport;
  late final HttpTransport _transport = _injectedTransport ??
      DefaultHttpTransport(
        client: _client,
        onUnauthorizedProvider: () => onUnauthorized,
        onOnlineRecovered: () => unawaited(OfflineSyncQueue.instance.flushCurrentUser(this)),
      );
  late final RestaurantApi _restaurantApi = RestaurantApi(_transport);
  late final WeatherApi _weatherApi = WeatherApi(_transport);

  /// Callback toàn cục khi JWT hết hạn (HTTP 401 ngoài endpoint auth).
  static VoidCallback? onUnauthorized;

  /// Nhãn thời tiết gần nhất để tự động đính kèm khi ghi nhận user_history.
  static String? latestWeatherLabel;

  /// Đồng bộ điểm đánh giá mới ngay lập tức giữa Chi tiết quán, Trang chủ và Bản đồ.
  static final ValueNotifier<Map<int, ({double? rating, int reviewsCount})>>
      ratingOverrides = ValueNotifier({});

  /// Đồng bộ trạng thái đăng nhập hiện tại cho các màn hình con đã push lên Navigator.
  static final ValueNotifier<RoleLoginResponse?> currentUserNotifier =
      ValueNotifier(null);

  static void updateRatingOverride(int restaurantId, double? rating, int reviewsCount) {
    final next = Map<int, ({double? rating, int reviewsCount})>.from(ratingOverrides.value);
    next[restaurantId] = (rating: rating, reviewsCount: reviewsCount);
    ratingOverrides.value = next;
  }

  // In-memory cache cho master data ít biến động nhằm tối ưu độ trễ (0ms)
  static List<Category>? _cachedCategories;
  static DateTime? _categoriesCacheTime;
  static List<String>? _cachedAllergens;
  static DateTime? _allergensCacheTime;
  static List<String>? _cachedDishTags;
  static DateTime? _dishTagsCacheTime;
  static const Duration _masterCacheTtl = Duration(minutes: 5);

  ApiService({http.Client? client, HttpTransport? transport})
      : _client = client ?? http.Client(),
        _injectedTransport = transport;

  /// Narrow domain API clients (ISP) sharing this service's [HttpTransport].
  RestaurantApiPort get restaurantApi => _restaurantApi;
  WeatherApiPort get weatherApi => _weatherApi;

  Map<String, String> _headers([String? token]) => _transport.buildHeaders(token);

  // ============================================================================
  // NHÓM 1: CƠ CHẾ HTTP CLIENT & FALLBACK PORT (CORE HTTP & FALLBACK)
  // ============================================================================
  Future<http.Response> _requestWithFallback(
    Future<http.Response> Function(String baseUrl) makeRequest,
  ) =>
      _transport.sendWithFallback((baseUrl, _) => makeRequest(baseUrl));

  // ============================================================================
  // NHÓM 2: APIS QUÁN ĂN & ĐIỀU HƯỚNG BẢN ĐỒ (RESTAURANTS & MAP ROUTING)
  // ============================================================================
  // Lay danh sach tat ca quan an dang hoat dong trong he thong
  /// Goi API GET /restaurants de lay danh sach quan an theo phan trang [skip] va [limit].
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) =>
      _restaurantApi.getRestaurants(skip: skip, limit: limit);

  /// Gọi API `GET /restaurants/{restaurantId}` để lấy chi tiết quán mới nhất (bao gồm
  /// `license_badges` và `service_license_images`). Trả `null` nếu lỗi mạng hoặc không tìm thấy.
  Future<Restaurant?> getRestaurantById(int restaurantId) async {
    if (restaurantId <= 0) return null;
    try {
      final response = await _requestWithFallback(
        (base) => _client
            .get(Uri.parse('$base/restaurants/$restaurantId'))
            .timeout(const Duration(seconds: 10)),
      );
      if (response.statusCode == 200) {
        final decoded = jsonDecode(utf8.decode(response.bodyBytes));
        if (decoded is Map<String, dynamic>) {
          return Restaurant.fromJson(decoded);
        }
      }
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadRestaurants();
        if (cached != null) {
          for (final r in cached) {
            if (r.id == restaurantId) return r;
          }
        }
      }
    }
    return null;
  }

  // Tim kiem cac quan an xung quanh theo ban kinh khong gian PostGIS
  /// Goi API GET /restaurants/nearby voi toa do [lat], [lon] va ban kinh [radiusKm] (mac dinh 2.0 km).
  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) =>
      _restaurantApi.getNearbyRestaurants(
        lat: lat,
        lon: lon,
        radiusKm: radiusKm,
        autoExpand: autoExpand,
      );

  /// Lấy danh sách quán ăn tiền tính toán theo cự ly đi bộ <= 2km quanh 2 trung tâm (HVNN, Ocean Park 1)
  Future<List<Restaurant>> getPresetHubRestaurants({
    String? hub,
    int limit = 100,
  }) async {
    final res = await _requestWithFallback((base) {
      final q = hub != null ? '?hub=$hub&limit=$limit' : '?limit=$limit';
      final uri = Uri.parse('$base/restaurants/presets$q');
      return _client.get(uri).timeout(const Duration(seconds: 10));
    });

    if (res.statusCode == 200) {
      final List data = jsonDecode(utf8.decode(res.bodyBytes));
      return data.map((e) => Restaurant.fromJson(e as Map<String, dynamic>)).toList();
    }
    throw Exception(trArgs('err_search_nearby', {'code': res.statusCode}));
  }

  Future<RestaurantRouteData> getRestaurantWalkingRoute({
    required int restaurantId,
    required double userLat,
    required double userLon,
    String mode = 'walk',
  }) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse(
        '$base/restaurants/$restaurantId/route?user_lat=$userLat&user_lon=$userLon&mode=$mode',
      );
      return _client.get(uri).timeout(const Duration(seconds: 10));
    });

    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
      return RestaurantRouteData.fromJson(data);
    }
    _throwError(res);
  }


  // --- CONTEXT-AWARE RECOMMENDATION SYSTEM (CARS) ---
  // ============================================================================
  // NHÓM 3: APIS ĐỀ XUẤT ẨM THỰC & GACHA (RECOMMENDATIONS & HUB)
  // ============================================================================
  Future<ContextualRecommendation?> getContextualRecommendations({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
  }) async {
    final queryParams = <String, String>{
      'lat': lat.toString(),
      'lon': lon.toString(),
    };
    if (userId != null) queryParams['user_id'] = userId.toString();
    if (temp != null) queryParams['temp'] = temp.toString();
    if (weatherCode != null) queryParams['weather_code'] = weatherCode;
    if (humidity != null) queryParams['humidity'] = humidity.toString();
    if (precipitation != null) {
      queryParams['precipitation'] = precipitation.toString();
    }
    if (condition != null && condition.trim().isNotEmpty) {
      queryParams['condition'] = condition.trim();
    }

    final queryString = Uri(queryParameters: queryParams).query;

    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/recommendations/contextual?$queryString');
        return _client.get(uri).timeout(const Duration(seconds: 5));
      });

      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final Map<String, dynamic> data = jsonDecode(rawBody);
        final parsed = ContextualRecommendation.fromJson(data);
        unawaited(OfflineCacheService.instance.saveContextualRaw(rawBody));
        return parsed;
      }
      return null;
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        return await OfflineCacheService.instance.loadContextual();
      }
      rethrow;
    }
  }

  Future<LuckyPickResponse?> getLuckyPick({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async {
    final queryParams = <String, String>{
      'lat': lat.toString(),
      'lon': lon.toString(),
    };
    if (userId != null) queryParams['user_id'] = userId.toString();
    if (temp != null) queryParams['temp'] = temp.toString();
    if (weatherCode != null) queryParams['weather_code'] = weatherCode;
    if (humidity != null) queryParams['humidity'] = humidity.toString();
    if (precipitation != null) {
      queryParams['precipitation'] = precipitation.toString();
    }
    if (condition != null && condition.trim().isNotEmpty) {
      queryParams['condition'] = condition.trim();
    }
    if (seed != null) queryParams['seed'] = seed.toString();

    final queryString = Uri(queryParameters: queryParams).query;
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/recommendations/lucky-pick?$queryString');
      return _client.get(uri).timeout(const Duration(seconds: 10));
    });

    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
      return LuckyPickResponse.fromJson(data);
    }
    throw Exception(trArgs('err_server_generic', {'code': res.statusCode}));
  }

  Future<CuratedHubResponse?> getCuratedHub({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    int? humidity,
    double? precipitation,
    String? condition,
    int? seed,
  }) async {
    final queryParams = <String, String>{
      'lat': lat.toString(),
      'lon': lon.toString(),
    };
    if (userId != null) queryParams['user_id'] = userId.toString();
    if (temp != null) queryParams['temp'] = temp.toString();
    if (weatherCode != null) queryParams['weather_code'] = weatherCode;
    if (humidity != null) queryParams['humidity'] = humidity.toString();
    if (precipitation != null) {
      queryParams['precipitation'] = precipitation.toString();
    }
    if (condition != null && condition.trim().isNotEmpty) {
      queryParams['condition'] = condition.trim();
    }
    if (seed != null) queryParams['seed'] = seed.toString();

    // Đọc trần giá Bữa ăn tiết kiệm đã lưu (nếu có) để giữ nguyên signature tương thích ngược.
    try {
      final prefs = await SharedPreferences.getInstance();
      final budgetMealMax = prefs.getDouble('student_budget_meal_max');
      if (budgetMealMax != null &&
          budgetMealMax.isFinite &&
          budgetMealMax >= 10000 &&
          budgetMealMax <= 500000) {
        queryParams['budget_meal_max'] = budgetMealMax.round().toString();
      }
    } catch (_) {}

    final queryString = Uri(queryParameters: queryParams).query;
    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/recommendations/curated-hub?$queryString');
        return _client.get(uri).timeout(const Duration(seconds: 5));
      });

      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final Map<String, dynamic> data = jsonDecode(rawBody);
        final parsed = CuratedHubResponse.fromJson(data);
        unawaited(OfflineCacheService.instance.saveCuratedHubRaw(rawBody));
        return parsed;
      }
      return null;
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        return await OfflineCacheService.instance.loadCuratedHub();
      }
      rethrow;
    }
  }

  Future<void> trackUserInteraction({
    int? userId,
    int? categoryId,
  }) async {
    if (userId != null && categoryId != null) {
      try {
        // Cộng +1 điểm thể loại vào bảng opinion
        await incrementUserOpinion(userId: userId, categoryId: categoryId);
      } catch (_) {}
    }
  }

  // --- AUTH ---
  // ============================================================================
  // NHÓM 4: APIS XÁC THỰC NGƯỜI DÙNG (AUTHENTICATION)
  // ============================================================================
  Future<RoleLoginResponse> loginUser(String email, String password) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/auth/user/login');
      return _client.post(
        uri,
        headers: _headers(),
        body: jsonEncode({'email': email, 'password': password}),
      );
    });

    if (res.statusCode == 200) {
      return RoleLoginResponse.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  Future<RoleLoginResponse> registerUser(String email, String password, [String? fullName, String? phone, String? confirmPassword]) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/auth/user/register');
      return _client.post(
        uri,
        headers: _headers(),
        body: jsonEncode({
          'email': email,
          'password': password,
          if (fullName != null && fullName.isNotEmpty) 'full_name': fullName,
          if (phone != null && phone.isNotEmpty) 'phone': phone,
          if (confirmPassword != null && confirmPassword.isNotEmpty) 'confirm_password': confirmPassword,
        }),
      );
    });

    if (res.statusCode == 200 || res.statusCode == 201) {
      return RoleLoginResponse.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  // --- MAP GEOCODING ---
  // ============================================================================
  // NHÓM 5: APIS THỜI TIẾT & BẢN ĐỒ / GEOCODING (WEATHER & GEOCODING)
  // ============================================================================
  Future<List<GeocodePlace>> searchMap(String query) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/map/search?q=${Uri.encodeComponent(query)}&limit=5');
      return _client.get(uri).timeout(const Duration(seconds: 8));
    });

    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
      final List places = data['places'] as List? ?? [];
      return places.map((e) => GeocodePlace.fromJson(e as Map<String, dynamic>)).toList();
    }
    return [];
  }

  Future<String> reverseMap(double lat, double lon) async {
    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/map/reverse?lat=$lat&lon=$lon');
        return _client.get(uri).timeout(const Duration(seconds: 8));
      });

      if (res.statusCode == 200) {
        final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
        if (data['display_name'] is String && (data['display_name'] as String).isNotEmpty) {
          return data['display_name'] as String;
        }
        if (data['address'] is Map) {
          final addrMap = data['address'] as Map;
          final parts = <String>[];
          for (final k in ['road', 'suburb', 'city_district', 'district', 'city', 'state']) {
            if (addrMap[k] != null && addrMap[k].toString().isNotEmpty) {
              parts.add(addrMap[k].toString());
            }
          }
          if (parts.isNotEmpty) return parts.join(', ');
        }
        return tr('your_location');
      }
    } catch (_) {}

    // Fallback an toàn khi mạng hoặc server gián đoạn
    if (lat >= 20.5 && lat <= 21.6 && lon >= 105.2 && lon <= 106.3) {
      return tr('hanoi_vn_default');
    }
    return tr('your_location');
  }

  // --- WEATHER ---
  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    final query = <String>[];
    if (lat != null) query.add('lat=$lat');
    if (lon != null) query.add('lon=$lon');
    final qStr = query.isNotEmpty ? '?${query.join('&')}' : '';

    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/weather/current$qStr');
        return _client.get(uri).timeout(const Duration(seconds: 8));
      });

      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final Map<String, dynamic> data = jsonDecode(rawBody);
        final weather = CurrentWeather.fromJson(data);
        final label = weather.description.trim().isNotEmpty
            ? weather.description.trim()
            : weather.condition.trim();
        if (label.isNotEmpty) {
          latestWeatherLabel = label;
        }
        unawaited(OfflineCacheService.instance.saveWeatherRaw(rawBody));
        return weather;
      }
      throw Exception(tr('err_fetch_weather'));
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadWeather();
        if (cached != null) {
          return cached;
        }
      }
      rethrow;
    }
  }

  // --- CATEGORIES ---
  // ============================================================================
  // NHÓM 6: APIS THỰC ĐƠN & DANH MỤC MÓN ĂN (CATEGORIES & DISHES)
  // ============================================================================
  Future<List<Category>> getRestaurantCategories(int restaurantId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/restaurants/$restaurantId/categories?is_active_only=true');
      return _client.get(uri);
    });
    if (res.statusCode == 200) {
      final List list = jsonDecode(utf8.decode(res.bodyBytes)) as List;
      return list.map((e) => Category.fromJson(e as Map<String, dynamic>)).toList();
    }
    return [];
  }

  Future<List<Category>> getAllCategories({bool isActiveOnly = true, bool forceRefresh = false}) async {
    if (!forceRefresh &&
        _cachedCategories != null &&
        _categoriesCacheTime != null &&
        DateTime.now().difference(_categoriesCacheTime!) < _masterCacheTtl) {
      return _cachedCategories!;
    }

    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/categories?is_active_only=$isActiveOnly');
      return _client.get(uri);
    });
    if (res.statusCode == 200) {
      final List list = jsonDecode(utf8.decode(res.bodyBytes)) as List;
      final result = list.map((e) => Category.fromJson(e as Map<String, dynamic>)).toList();
      _cachedCategories = result;
      _categoriesCacheTime = DateTime.now();
      return result;
    }
    return _cachedCategories ?? [];
  }

  // --- DISHES ---
  Future<List<Dish>> getRestaurantDishes(int restaurantId, {int? categoryId}) async {
    try {
      final res = await _requestWithFallback((base) {
        String url = '$base/restaurants/$restaurantId/dishes';
        if (categoryId != null) {
          url += '?category_id=$categoryId';
        }
        return _client.get(Uri.parse(url)).timeout(const Duration(seconds: 10));
      });
      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final List list = jsonDecode(rawBody) as List;
        final parsed = list.map((e) => Dish.fromJson(e as Map<String, dynamic>)).toList();
        if (categoryId == null) {
          final pinnedIds = FavoriteRestaurantsService().cachedIdsFor(currentUserNotifier.value?.id);
          unawaited(
            OfflineCacheService.instance.saveRestaurantDishesRaw(
              restaurantId,
              rawBody,
              pinnedRestaurantIds: pinnedIds,
            ),
          );
        }
        return parsed;
      }
      return [];
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadRestaurantDishes(
          restaurantId,
          categoryId: categoryId,
        );
        if (cached != null) return cached;
      }
      rethrow;
    }
  }

  // --- FAVOURITES ---
  // ============================================================================
  // NHÓM 7: APIS MÓN ĂN YÊU THÍCH (FAVOURITES)
  // ============================================================================
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourites');
      return _client.get(uri);
    });
    if (res.statusCode == 200) {
      final List list = jsonDecode(utf8.decode(res.bodyBytes)) as List;
      return list.map((e) => FavouriteDish.fromJson(e as Map<String, dynamic>)).toList();
    }
    return [];
  }

  Future<void> addFavouriteDish(int userId, int dishId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourites/$dishId');
      return _client.post(uri);
    });
    if (res.statusCode == 200 || res.statusCode == 201) return;
    _throwError(res);
  }

  Future<void> removeFavouriteDish(int userId, int dishId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourites/$dishId');
      return _client.delete(uri);
    });
    if (res.statusCode == 200) return;
    _throwError(res);
  }

  Future<void> removeFavourite(int userId, int favId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourites/by-id/$favId');
      return _client.delete(uri);
    });
    if (res.statusCode == 200 || res.statusCode == 204) return;
    final res2 = await _requestWithFallback((base) {
      final fallbackUri = Uri.parse('$base/users/$userId/favourites/$favId');
      return _client.delete(fallbackUri);
    });
    if (res2.statusCode == 200 || res2.statusCode == 204) return;
    _throwError(res);
  }

  // --- USER OPINIONS (Opinion) ---
  // ============================================================================
  // NHÓM 8: APIS Ý KIẾN & TÙY CHỌN NGƯỜI DÙNG (OPINIONS, PROFILE & ALLERGENS)
  // ============================================================================
  Future<List<Opinion>> getUserOpinions(int userId, {bool? hide}) async {
    final res = await _requestWithFallback((base) {
      String url = '$base/users/$userId/opinions';
      if (hide != null) {
        url += '?hide=$hide';
      }
      return _client.get(Uri.parse(url));
    });
    if (res.statusCode == 200) {
      final List list = jsonDecode(utf8.decode(res.bodyBytes)) as List;
      return list.map((e) => Opinion.fromJson(e as Map<String, dynamic>)).toList();
    }
    return [];
  }

  Future<Opinion> incrementUserOpinion({
    required int userId,
    required int categoryId,
    int delta = 1,
    bool hide = false,
  }) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/opinions/increment');
      return _client.post(
        uri,
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'category_id': categoryId,
          'delta': delta,
          'hide': hide,
        }),
      );
    });
    if (res.statusCode == 200 || res.statusCode == 201) {
      return Opinion.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  // Alias tương thích ngược
  Future<List<Opinion>> getUserOptions(int userId, {bool? hide}) =>
      getUserOpinions(userId, hide: hide);

  Never _throwError(http.Response res) {
    String? message;
    try {
      final err = jsonDecode(utf8.decode(res.bodyBytes));
      if (err is Map) {
        final msg = err['detail'] ?? err['message'];
        if (msg != null && msg.toString().isNotEmpty) {
          message = msg.toString();
        }
      }
    } catch (_) {}

    if (res.statusCode == 401) {
      if (message != null &&
          (message.toLowerCase().contains('incorrect') ||
           message.toLowerCase().contains('sai') ||
           message.toLowerCase().contains('password') ||
           message.toLowerCase().contains('email'))) {
        throw Exception(tr('err_login_credentials'));
      }
      throw Exception(message ?? tr('err_login_credentials'));
    }

    if (message != null) {
      throw Exception(message);
    }
    if (res.statusCode == 403) {
      throw Exception(tr('err_forbidden'));
    }
    if (res.statusCode == 404) {
      throw Exception(tr('err_not_found'));
    }
    if (res.statusCode >= 500) {
      throw Exception(trArgs('err_server_5xx', {'code': res.statusCode}));
    }

    throw Exception(trArgs('err_server_generic', {'code': res.statusCode}));
  }
  // --- USER PROFILE & ONBOARDING ---
  Future<UserProfile> getUserProfile(int userId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/profile');
      return _client.get(uri);
    });
    if (res.statusCode == 200) {
      return UserProfile.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  Future<UserProfile> updateUserProfile(int userId, Map<String, dynamic> data) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/profile');
      return _client.put(
        uri,
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode(data),
      );
    });
    if (res.statusCode == 200) {
      return UserProfile.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  static const int maxAvatarBytes = 10 * 1024 * 1024;

  static String resolveAvatarMimeType(String? mimeType, String filename) {
    final normalized = mimeType?.trim().toLowerCase();
    if (normalized == 'image/jpeg' || normalized == 'image/jpg') {
      return 'image/jpeg';
    }
    if (normalized == 'image/png' || normalized == 'image/webp') {
      return normalized!;
    }
    final ext = filename.split('.').last.trim().toLowerCase();
    switch (ext) {
      case 'jpg':
      case 'jpeg':
        return 'image/jpeg';
      case 'png':
        return 'image/png';
      case 'webp':
        return 'image/webp';
      default:
        throw Exception(tr('avatar_unsupported_format'));
    }
  }

  /// Upload ảnh đại diện người dùng từ thiết bị (JPG/PNG/WEBP, tối đa 10MB).
  Future<UserProfile> uploadUserAvatar(
    int userId,
    Uint8List bytes, {
    required String filename,
    String? mimeType,
    String? token,
  }) async {
    if (bytes.isEmpty) {
      throw Exception(tr('avatar_update_err'));
    }
    if (bytes.lengthInBytes > maxAvatarBytes) {
      throw Exception(tr('avatar_file_too_large'));
    }
    final resolvedMime = resolveAvatarMimeType(mimeType, filename);

    final res = await _requestWithFallback((base) async {
      final uri = Uri.parse('$base/users/$userId/avatar');
      final req = http.MultipartRequest('POST', uri);
      if (token != null && token.isNotEmpty) {
        req.headers['Authorization'] = 'Bearer $token';
      }
      req.files.add(
        http.MultipartFile.fromBytes(
          'file',
          bytes,
          filename: filename.isNotEmpty ? filename : 'avatar.jpg',
          contentType: MediaType.parse(resolvedMime),
        ),
      );
      final streamed = await _client.send(req).timeout(const Duration(seconds: 40));
      return http.Response.fromStream(streamed);
    });

    if (res.statusCode == 200 || res.statusCode == 201) {
      return UserProfile.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  // --- ALLERGENS ---
  Future<List<String>> getAllergens({bool forceRefresh = false}) async {
    if (!forceRefresh &&
        _cachedAllergens != null &&
        _allergensCacheTime != null &&
        DateTime.now().difference(_allergensCacheTime!) < _masterCacheTtl) {
      return _cachedAllergens!;
    }

    for (final path in const [
      '/allergens?canonical_only=true',
      '/ingredients/allergens?canonical_only=true',
    ]) {
      try {
        final res = await _requestWithFallback((base) {
          return _client.get(Uri.parse('$base$path')).timeout(const Duration(seconds: 5));
        });
        if (res.statusCode == 200) {
          final List<dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
          final result = data.map((e) => e.toString().trim()).where((e) => e.isNotEmpty).toList();
          _cachedAllergens = result;
          _allergensCacheTime = DateTime.now();
          return result;
        }
      } catch (_) {}
    }
    return _cachedAllergens ?? [];
  }

  // --- DISH TAGS (ĐỘNG TỪ ADMIN) ---
  Future<List<String>> getDishTags({bool forceRefresh = false}) async {
    if (!forceRefresh &&
        _cachedDishTags != null &&
        _dishTagsCacheTime != null &&
        DateTime.now().difference(_dishTagsCacheTime!) < _masterCacheTtl) {
      return _cachedDishTags!;
    }

    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/dishes/tags');
        return _client.get(uri).timeout(const Duration(seconds: 5));
      });
      if (res.statusCode == 200) {
        final Map<String, dynamic> data =
            jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
        final rawList = <dynamic>[
          ...(data['context_tags'] as List? ?? const []),
          ...(data['dietary_tags'] as List? ?? const []),
          ...(data['custom_tags'] as List? ?? const []),
        ];
        final seen = <String>{};
        final result = <String>[];
        for (final item in rawList) {
          final clean = item.toString().trim();
          if (clean.isEmpty) continue;
          final cf = clean.toLowerCase();
          if (seen.add(cf)) {
            result.add(clean);
          }
        }
        _cachedDishTags = result;
        _dishTagsCacheTime = DateTime.now();
        return result;
      }
    } catch (_) {}
    return _cachedDishTags ?? [];
  }

  // --- NOTIFICATIONS ---
  // ============================================================================
  // NHÓM 9: APIS THÔNG BÁO HỆ THỐNG (NOTIFICATIONS)
  // ============================================================================
  Future<List<AppNotification>> getNotifications({int skip = 0, int limit = 50}) async {
    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/notifications?skip=$skip&limit=$limit');
        return _client.get(uri).timeout(const Duration(seconds: 10));
      });
      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final List<dynamic> data = jsonDecode(rawBody) as List<dynamic>;
        final list = data.map((e) => AppNotification.fromJson(e as Map<String, dynamic>)).toList();
        if (skip == 0) {
          unawaited(OfflineCacheService.instance.saveNotificationsRaw(rawBody));
        }
        return list;
      }
      return [];
    } catch (e) {
      if (skip == 0 && OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadNotifications();
        if (cached != null) return cached;
      }
      rethrow;
    }
  }

  // ============================================================================
  // ============================================================================
  // NHÓM 10: BÁO CÁO QUÁN ĐÓNG CỬA / SAI PHẠM (RESTAURANT REPORTS)
  // ============================================================================
  Future<Map<String, dynamic>> reportRestaurantClosure(
    int restaurantId, {
    String reportType = 'CLOSED',
    String? note,
    int? userId,
    String? userName,
    String? deviceId,
  }) async {
    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/restaurants/$restaurantId/reports');
        return _client.post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'report_type': reportType,
            if (note != null) 'note': note,
            if (userId != null) 'user_id': userId,
            if (userName != null) 'user_name': userName,
            if (deviceId != null) 'device_id': deviceId,
          }),
        ).timeout(const Duration(seconds: 10));
      });

      Map<String, dynamic> data = {};
      try {
        final decoded = jsonDecode(utf8.decode(res.bodyBytes));
        if (decoded is Map<String, dynamic>) {
          data = decoded;
        }
      } catch (_) {}

      if (res.statusCode == 201 || res.statusCode == 200) {
        return {
          'success': true,
          'message': data['message'] ?? 'Báo cáo của bạn đã được ghi nhận.',
          'is_highlighted': data['is_highlighted'] ?? false,
          'pending_reports_count': data['pending_reports_count'] ?? 1,
        };
      } else {
        return {
          'success': false,
          'message': data['detail'] ?? 'Không thể gửi báo cáo vào lúc này (Mã lỗi ${res.statusCode}).',
        };
      }
    } catch (e) {
      return {
        'success': false,
        'message': 'Lỗi kết nối máy chủ. Vui lòng thử lại sau.',
      };
    }
  }

  // ============================================================================
  // NHÓM 11: QUÁN ĂN YÊU THÍCH ĐỒNG BỘ BACKEND (FAVOURITE RESTAURANTS)
  // ============================================================================
  Future<List<Restaurant>> getUserFavouriteRestaurants(int userId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourite-restaurants?limit=200');
      return _client.get(uri).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200) {
      final List list = jsonDecode(utf8.decode(res.bodyBytes)) as List;
      final restaurants = <Restaurant>[];
      for (final item in list) {
        if (item is Map<String, dynamic> && item['restaurant'] is Map<String, dynamic>) {
          restaurants.add(Restaurant.fromJson(item['restaurant'] as Map<String, dynamic>));
        }
      }
      return restaurants;
    }
    return [];
  }

  Future<void> addFavouriteRestaurant(int userId, int restaurantId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourite-restaurants/$restaurantId');
      return _client.post(uri).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200 || res.statusCode == 201) return;
    _throwError(res);
  }

  Future<void> removeFavouriteRestaurant(int userId, int restaurantId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourite-restaurants/$restaurantId');
      return _client.delete(uri).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200 || res.statusCode == 204) return;
    _throwError(res);
  }

  Future<List<Restaurant>> syncFavouriteRestaurants(int userId, List<int> restaurantIds) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourite-restaurants/sync');
      return _client.post(
        uri,
        headers: _headers(),
        body: jsonEncode({'restaurant_ids': restaurantIds}),
      ).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      final List favs = data['favourites'] as List? ?? [];
      final restaurants = <Restaurant>[];
      for (final item in favs) {
        if (item is Map<String, dynamic> && item['restaurant'] is Map<String, dynamic>) {
          restaurants.add(Restaurant.fromJson(item['restaurant'] as Map<String, dynamic>));
        }
      }
      return restaurants;
    }
    return [];
  }

  // ============================================================================
  // NHÓM 12: ĐÁNH GIÁ & BÌNH LUẬN QUÁN ĂN (RESTAURANT REVIEWS)
  // ============================================================================
  Future<RestaurantReviewsData> getRestaurantReviews(
    int restaurantId, {
    int skip = 0,
    int limit = 20,
  }) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/restaurants/$restaurantId/reviews?skip=$skip&limit=$limit');
      return _client.get(uri).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      return RestaurantReviewsData.fromJson(data);
    }
    return RestaurantReviewsData(restaurantId: restaurantId);
  }

  Future<Map<String, dynamic>> submitRestaurantReview({
    required int restaurantId,
    required int userId,
    required int rating,
    String? comment,
  }) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/restaurants/$restaurantId/reviews');
      return _client.post(
        uri,
        headers: _headers(),
        body: jsonEncode({
          'user_id': userId,
          'rating': rating,
          if (comment != null && comment.trim().isNotEmpty) 'comment': comment.trim(),
        }),
      ).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200 || res.statusCode == 201) {
      return jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
    }
    _throwError(res);
  }

  Future<Map<String, dynamic>> deleteRestaurantReview({
    required int restaurantId,
    required int userId,
  }) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/restaurants/$restaurantId/reviews/user/$userId');
      return _client.delete(uri).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200) {
      return jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
    }
    _throwError(res);
  }

  Future<void> recordUserHistory({
    required int userId,
    required int restaurantId,
    required String actionType,
    String? weatherLabel,
  }) async {
    try {
      final effectiveWeather = (weatherLabel ?? latestWeatherLabel)?.trim();
      await _requestWithFallback((base) {
        final uri = Uri.parse('$base/history');
        return _client.post(
          uri,
          headers: _headers(),
          body: jsonEncode({
            'user_id': userId,
            'restaurant_id': restaurantId,
            'action_type': actionType,
            if (effectiveWeather != null && effectiveWeather.isNotEmpty)
              'weather_label': effectiveWeather,
          }),
        ).timeout(const Duration(seconds: 6));
      });
    } catch (_) {
      // Ghi lịch sử ngầm: không làm gián đoạn trải nghiệm người dùng nếu mạng chập chờn
    }
  }

  Future<List<UserHistoryItem>> getUserHistory({
    required int userId,
    String? actionType,
    int skip = 0,
    int limit = 50,
  }) async {
    final query = <String, String>{
      'user_id': '$userId',
      'skip': '$skip',
      'limit': '$limit',
      if (actionType != null && actionType.isNotEmpty) 'action_type': actionType,
    };
    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/users/me/history').replace(queryParameters: query);
        return _client.get(uri).timeout(const Duration(seconds: 10));
      });
      if (res.statusCode == 200) {
        final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
        final rawItems = data['items'] as List? ?? [];
        final items = rawItems
            .whereType<Map<String, dynamic>>()
            .map(UserHistoryItem.fromJson)
            .toList();
        if (skip == 0 && (actionType == null || actionType.isEmpty)) {
          unawaited(OfflineCacheService.instance.saveUserHistory(userId, items));
        }
        return items;
      }
      _throwError(res);
    } catch (e) {
      if (skip == 0 && OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadUserHistory(
          userId,
          actionType: actionType,
        );
        if (cached != null) return cached;
      }
      rethrow;
    }
  }
}
