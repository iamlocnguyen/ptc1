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

class ApiService implements RestaurantApiPort, WeatherApiPort {
  final http.Client _client;
  final HttpTransport? _injectedTransport;
  late final HttpTransport _transport = _injectedTransport ??
      DefaultHttpTransport(
        client: _client,
        onUnauthorizedProvider: () => onUnauthorized,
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

  String? get _activeToken {
    final sid = currentUserNotifier.value?.sessionId.trim();
    return (sid != null && sid.isNotEmpty) ? sid : null;
  }

  Map<String, String> _headers([String? token]) =>
      _transport.buildHeaders(token ?? _activeToken);

  Map<String, String> _authHeaders([String? token]) {
    final effective = token ?? _activeToken;
    if (effective == null || effective.isEmpty) {
      return const {};
    }
    return {'Authorization': 'Bearer $effective'};
  }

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
  /// `licenses` và `license_badges`). Trả `null` nếu lỗi mạng hoặc không tìm thấy.
  Future<Restaurant?> getRestaurantById(int restaurantId) async {
    if (restaurantId <= 0) return null;
    try {
      final response = await _requestWithFallback(
        (base) => _client
            .get(Uri.parse('$base/restaurants/$restaurantId'), headers: _authHeaders())
            .timeout(const Duration(seconds: 10)),
      );
      if (response.statusCode == 200) {
        final decoded = jsonDecode(utf8.decode(response.bodyBytes));
        if (decoded is Map<String, dynamic>) {
          return Restaurant.fromJson(decoded);
        }
      }
    } catch (_) {}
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
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
  Map<String, String> _buildRecommendationQueryParams({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    num? humidity,
    double? precipitation,
    String? condition,
    int? weatherLabel,
    int? seed,
    int? excludeRestaurantId,
  }) {
    final queryParams = <String, String>{
      'lat': lat.toString(),
      'lon': lon.toString(),
    };
    if (userId != null) queryParams['user_id'] = userId.toString();
    if (temp != null) queryParams['temp'] = temp.toString();
    if (weatherCode != null && weatherCode.trim().isNotEmpty) {
      queryParams['weather_code'] = weatherCode.trim();
    }
    if (humidity != null) queryParams['humidity'] = humidity.toString();
    if (precipitation != null) {
      queryParams['precipitation'] = precipitation.toString();
    }
    if (condition != null && condition.trim().isNotEmpty) {
      queryParams['condition'] = condition.trim();
    }
    if (weatherLabel != null) {
      queryParams['weather_label'] = weatherLabel.toString();
    }
    if (seed != null) queryParams['seed'] = seed.toString();
    if (excludeRestaurantId != null) {
      queryParams['exclude_restaurant_id'] = excludeRestaurantId.toString();
    }
    return queryParams;
  }

  Future<ContextualRecommendation?> getContextualRecommendations({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    num? humidity,
    double? precipitation,
    String? condition,
    int? weatherLabel,
    int? seed,
  }) async {
    final queryParams = _buildRecommendationQueryParams(
      lat: lat,
      lon: lon,
      userId: userId,
      temp: temp,
      weatherCode: weatherCode,
      humidity: humidity,
      precipitation: precipitation,
      condition: condition,
      weatherLabel: weatherLabel,
      seed: seed,
    );

    final queryString = Uri(queryParameters: queryParams).query;

    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/recommendations/contextual?$queryString');
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 5));
    });

    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
      return ContextualRecommendation.fromJson(data);
    }
    return null;
  }

  Future<LuckyPickResponse?> getLuckyPick({
    required double lat,
    required double lon,
    int? userId,
    double? temp,
    String? weatherCode,
    num? humidity,
    double? precipitation,
    String? condition,
    int? weatherLabel,
    int? seed,
    int? excludeRestaurantId,
  }) async {
    final queryParams = _buildRecommendationQueryParams(
      lat: lat,
      lon: lon,
      userId: userId,
      temp: temp,
      weatherCode: weatherCode,
      humidity: humidity,
      precipitation: precipitation,
      condition: condition,
      weatherLabel: weatherLabel,
      seed: seed,
      excludeRestaurantId: excludeRestaurantId,
    );

    final queryString = Uri(queryParameters: queryParams).query;
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/recommendations/lucky-pick?$queryString');
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
    num? humidity,
    double? precipitation,
    String? condition,
    int? weatherLabel,
    int? seed,
  }) async {
    final queryParams = _buildRecommendationQueryParams(
      lat: lat,
      lon: lon,
      userId: userId,
      temp: temp,
      weatherCode: weatherCode,
      humidity: humidity,
      precipitation: precipitation,
      condition: condition,
      weatherLabel: weatherLabel,
      seed: seed,
    );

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
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/recommendations/curated-hub?$queryString');
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 5));
    });

    if (res.statusCode == 200) {
      final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes));
      return CuratedHubResponse.fromJson(data);
    }
    return null;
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
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'email': email, 'password': password}),
      );
    });

    if (res.statusCode == 200) {
      return RoleLoginResponse.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  Future<RoleLoginResponse> registerUser(
    String email,
    String password, [
    String? fullName,
    String? phone,
    String? confirmPassword,
    bool consentAccepted = true,
  ]) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/auth/user/register');
      return _client.post(
        uri,
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({
          'email': email.trim().toLowerCase(),
          'password': password,
          'accepted_terms': consentAccepted,
          if (fullName != null && fullName.trim().isNotEmpty) 'full_name': fullName.trim(),
          if (phone != null && phone.trim().isNotEmpty) 'phone': phone.trim(),
          if (confirmPassword != null && confirmPassword.isNotEmpty) 'confirm_password': confirmPassword,
        }),
      );
    });

    if (res.statusCode == 200 || res.statusCode == 201) {
      return RoleLoginResponse.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  /// Change the authenticated user's password and revoke all other sessions (FR-U04).
  Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
  }) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/auth/user/change-password');
      return _client.post(
        uri,
        headers: _headers(),
        body: jsonEncode({
          'current_password': currentPassword,
          'new_password': newPassword,
        }),
      );
    });
    if (res.statusCode == 200) return;
    _throwError(res);
  }

  /// Permanently delete the authenticated user's account after password confirmation (FR-U04).
  Future<void> deleteOwnAccount({required String password}) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/auth/user/account');
      final req = http.Request('DELETE', uri)
        ..headers.addAll(_headers())
        ..body = jsonEncode({'password': password});
      return _client.send(req).then(http.Response.fromStream);
    });
    if (res.statusCode == 200) return;
    _throwError(res);
  }

  /// Erase sensitive health metrics, allergies, and withdraw health consent (FR-U04).
  Future<UserProfile> clearHealthData(int userId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/health-data');
      return _client.delete(uri, headers: _headers());
    });
    if (res.statusCode == 200) {
      return UserProfile.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  /// Delete the user's avatar file and clear `users.avatar_url` (FR-U04).
  Future<UserProfile> deleteUserAvatar(int userId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/avatar');
      return _client.delete(uri, headers: _headers());
    });
    if (res.statusCode == 200) {
      return UserProfile.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  /// Revoke the current session token on the backend during logout.
  Future<void> logoutSession({String? token}) async {
    final effective = token ?? _activeToken;
    if (effective == null || effective.isEmpty) return;
    try {
      await _requestWithFallback((base) {
        final uri = Uri.parse('$base/auth/logout');
        return _client
            .post(uri, headers: _authHeaders(effective))
            .timeout(const Duration(seconds: 5));
      });
    } catch (_) {}
  }

  /// Verify whether a restored session token is still valid on the server.
  /// Returns true if valid or offline/unreachable; returns false on 401/403.
  Future<bool> verifySession({String? token}) async {
    final effective = token ?? _activeToken;
    if (effective == null || effective.isEmpty) return false;
    try {
      final res = await _requestWithFallback((base) {
        final uri = Uri.parse('$base/auth/me');
        return _client
            .get(uri, headers: _authHeaders(effective))
            .timeout(const Duration(seconds: 5));
      });
      if (res.statusCode == 401 || res.statusCode == 403) {
        return false;
      }
      return true;
    } catch (_) {
      return true;
    }
  }

  // --- MAP GEOCODING ---
  // ============================================================================
  // NHÓM 5: APIS THỜI TIẾT & BẢN ĐỒ / GEOCODING (WEATHER & GEOCODING)
  // ============================================================================
  Future<List<GeocodePlace>> searchMap(String query) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/map/search?q=${Uri.encodeComponent(query)}&limit=5');
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 8));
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
        return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 8));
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
        return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 8));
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
        return weather;
      }
      throw Exception(tr('err_fetch_weather'));
    } catch (_) {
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
      return _client.get(uri, headers: _authHeaders());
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
      return _client.get(uri, headers: _authHeaders());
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
        return _client.get(Uri.parse(url), headers: _authHeaders()).timeout(const Duration(seconds: 10));
      });
      if (res.statusCode == 200) {
        final List list = jsonDecode(utf8.decode(res.bodyBytes)) as List;
        return list.map((e) => Dish.fromJson(e as Map<String, dynamic>)).toList();
      }
      return [];
    } catch (_) {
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
      return _client.get(uri, headers: _authHeaders());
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
      return _client.post(uri, headers: _authHeaders());
    });
    if (res.statusCode == 200 || res.statusCode == 201) return;
    _throwError(res);
  }

  Future<void> removeFavouriteDish(int userId, int dishId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourites/$dishId');
      return _client.delete(uri, headers: _authHeaders());
    });
    if (res.statusCode == 200) return;
    _throwError(res);
  }

  Future<void> removeFavourite(int userId, int favId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourites/by-id/$favId');
      return _client.delete(uri, headers: _authHeaders());
    });
    if (res.statusCode == 200 || res.statusCode == 204) return;
    final res2 = await _requestWithFallback((base) {
      final fallbackUri = Uri.parse('$base/users/$userId/favourites/$favId');
      return _client.delete(fallbackUri, headers: _authHeaders());
    });
    if (res2.statusCode == 200 || res2.statusCode == 204) return;
    _throwError(res);
  }

  // --- USER CATEGORY PREFERENCES (Table 3.49) ---
  Future<List<Opinion>> getUserOpinions(int userId, {bool? hide}) async {
    final res = await _requestWithFallback((base) {
      String url = '$base/users/$userId/category-preferences';
      if (hide != null) {
        url += '?is_favourite=${!hide}';
      }
      return _client.get(Uri.parse(url), headers: _authHeaders());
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
      final uri = Uri.parse('$base/users/$userId/category-preferences/increment');
      return _client.post(
        uri,
        headers: _headers(),
        body: jsonEncode({
          'category_id': categoryId,
          'delta': delta,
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
      return _client.get(uri, headers: _authHeaders());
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
        headers: _headers(),
        body: jsonEncode(data),
      );
    });
    if (res.statusCode == 200) {
      return UserProfile.fromJson(jsonDecode(utf8.decode(res.bodyBytes)));
    }
    _throwError(res);
  }

  /// Maximum avatar size: 2 MB (JPG/PNG only per Section 3.3.1 & Table 3.56).
  static const int maxAvatarBytes = 2 * 1024 * 1024;

  static String resolveAvatarMimeType(String? mimeType, String filename) {
    final normalized = mimeType?.trim().toLowerCase();
    if (normalized == 'image/jpeg' || normalized == 'image/jpg') {
      return 'image/jpeg';
    }
    if (normalized == 'image/png') {
      return normalized!;
    }
    final ext = filename.split('.').last.trim().toLowerCase();
    switch (ext) {
      case 'jpg':
      case 'jpeg':
        return 'image/jpeg';
      case 'png':
        return 'image/png';
      default:
        throw Exception('Ảnh không đúng định dạng hoặc quá lớn. Chỉ hỗ trợ JPG hoặc PNG tối đa 2 MB.');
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
      final effectiveToken = token ?? _activeToken;
      if (effectiveToken != null && effectiveToken.isNotEmpty) {
        req.headers['Authorization'] = 'Bearer $effectiveToken';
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
          return _client.get(Uri.parse('$base$path'), headers: _authHeaders()).timeout(const Duration(seconds: 5));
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
        return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 5));
      });
      if (res.statusCode == 200) {
        final Map<String, dynamic> data =
            jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
        final rawList = <dynamic>[
          ...(data['context_tags'] as List? ?? const []),
          ...(data['dietary_types'] as List? ?? const []),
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
          headers: _headers(),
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
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
      return _client.post(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
    });
    if (res.statusCode == 200 || res.statusCode == 201) return;
    _throwError(res);
  }

  Future<void> removeFavouriteRestaurant(int userId, int restaurantId) async {
    final res = await _requestWithFallback((base) {
      final uri = Uri.parse('$base/users/$userId/favourite-restaurants/$restaurantId');
      return _client.delete(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
      return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
      return _client.delete(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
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
        return _client.get(uri, headers: _authHeaders()).timeout(const Duration(seconds: 10));
      });
      if (res.statusCode == 200) {
        final Map<String, dynamic> data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
        final rawItems = data['items'] as List? ?? [];
        return rawItems
            .whereType<Map<String, dynamic>>()
            .map(UserHistoryItem.fromJson)
            .toList();
      }
      _throwError(res);
    } catch (_) {
      rethrow;
    }
  }
}
