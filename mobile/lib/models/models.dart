import '../config/env.dart';
import '../l10n/app_language.dart';
import '../utils/display_format.dart';

enum RestaurantImageSource { store, dish, none }

/// Nhãn chứng nhận / giấy phép động của quán ăn (ATTP, PCCC hoặc nhãn do Admin tạo trên Web).
class LicenseBadgeInfo {
  final String code;
  final String label;
  final String? imageUrl;
  final String? proofImageUrl;

  const LicenseBadgeInfo({
    required this.code,
    required this.label,
    this.imageUrl,
    this.proofImageUrl,
  });

  /// Trả `true` khi nhãn có URL ảnh minh chứng giấy phép hợp lệ đã chuẩn hoá.
  bool get hasProofImage => proofImageUrl != null && proofImageUrl!.trim().isNotEmpty;

  /// Parse JSON `LicenseBadge` từ Backend, tự động chuẩn hoá URL tương đối `/uploads/...`
  /// thành URL tuyệt đối an toàn qua [Env.resolveMediaUrl].
  factory LicenseBadgeInfo.fromJson(Map<String, dynamic> json) {
    final code = (json['code'] ?? '').toString().trim();
    final label = (json['label'] ?? code).toString().trim();
    final resolvedIcon = Env.resolveMediaUrl(json['image_url']?.toString());
    final resolvedProof = Env.resolveMediaUrl(json['proof_image_url']?.toString());
    return LicenseBadgeInfo(
      code: code,
      label: label.isNotEmpty ? label : code,
      imageUrl: resolvedIcon,
      proofImageUrl: resolvedProof,
    );
  }

  Map<String, dynamic> toJson() => {
        'code': code,
        'label': label,
        if (imageUrl != null) 'image_url': imageUrl,
        if (proofImageUrl != null) 'proof_image_url': proofImageUrl,
      };
}

class Restaurant {
  final int id;
  final String name;
  final String? address;
  final String? phone;
  final String? description;
  final String? openTime;
  final String? closeTime;
  final double latitude;
  final double longitude;
  final bool isSponsor;
  final double? rating;
  final double? adminRating;
  final bool isActive;
  final double? distanceMeters;
  final double? distanceKm;
  final double? appliedRadiusKm;
  final bool isFallback;
  final List<String> serviceLicenses;
  final List<LicenseBadgeInfo> licenseBadges;
  final Map<String, String> serviceLicenseImages;
  final String? mapsUrl;
  final String? coordsSource;
  final int reviewsCount;
  final bool? isOpen;
  final String? openStatus;
  final String? openStatusRaw;
  final int closureReportsCount;
  final bool isClosureHighlighted;
  final String? rawImageUrl;
  final RestaurantRecommendation? recommendation;

  int? get categoryId => recommendation?.featuredDish.categoryId;
  bool get hasStoreImage => storeImageUrl != null;
  String? get storeImageUrl => sanitizeStoreImageUrl(rawImageUrl);
  String? get dishFallbackImageUrl => null;

  RestaurantImageSource get imageSource {
    if (hasStoreImage) return RestaurantImageSource.store;
    return RestaurantImageSource.none;
  }

  String? get imageUrl => storeImageUrl;
  double get lat => latitude;
  double get lon => longitude;
  String? get openingHours => openTime != null && closeTime != null ? '$openTime - $closeTime' : (openTime ?? closeTime);
  List<String> get specialDiets => serviceLicenses;

  /// Danh sách nhãn chứng nhận hiển thị trên giao diện (ưu tiên `licenseBadges` từ danh mục động,
  /// tương thích ngược với `serviceLicenses` nếu backend chưa trả `license_badges`).
  List<LicenseBadgeInfo> get displayLicenseBadges {
    if (licenseBadges.isNotEmpty) {
      return licenseBadges.where((b) => b.label.trim().isNotEmpty).toList(growable: false);
    }
    return serviceLicenses
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .map((e) => LicenseBadgeInfo(code: e, label: e))
        .toList(growable: false);
  }
  /// Danh sách chứng chỉ đang kích hoạt CÓ ảnh minh chứng hợp lệ của quán ăn (REQ-136).
  ///
  /// Chỉ suy ra từ [licenseBadges] (không đọc trực tiếp [serviceLicenseImages]) để
  /// đảm bảo không bao giờ lộ ảnh của loại chứng chỉ đã bị Admin ẩn/bỏ chọn;
  /// tự loại trùng theo `code` và giữ nguyên thứ tự `sort_order` từ Backend.
  List<LicenseBadgeInfo> get licenseProofs {
    if (licenseBadges.isEmpty) return const [];
    final seenCodes = <String>{};
    final result = <LicenseBadgeInfo>[];
    for (final badge in licenseBadges) {
      if (!badge.hasProofImage) continue;
      final normalizedCode = badge.code.trim().toUpperCase();
      if (normalizedCode.isEmpty || !seenCodes.add(normalizedCode)) continue;
      result.add(badge);
    }
    return List.unmodifiable(result);
  }
  String get displayName => DisplayFormat.restaurantName(name);
  String? get displayAddress => DisplayFormat.address(address);
  String? get displayDescription => description;

  bool matchesQuery(String query) {
    final q = query.trim().toLowerCase();
    if (q.isEmpty) return true;
    return name.toLowerCase().contains(q) ||
        (description?.toLowerCase().contains(q) ?? false);
  }

  Restaurant({
    required this.id,
    required this.name,
    this.address,
    this.phone,
    this.description,
    this.openTime,
    this.closeTime,
    required this.latitude,
    required this.longitude,
    this.isSponsor = false,
    this.rating,
    this.adminRating,
    this.isActive = true,
    this.distanceMeters,
    this.distanceKm,
    this.appliedRadiusKm,
    this.isFallback = false,
    this.serviceLicenses = const [],
    this.licenseBadges = const [],
    this.serviceLicenseImages = const {},
    this.mapsUrl,
    this.coordsSource,
    this.reviewsCount = 0,
    this.isOpen,
    this.openStatus,
    this.openStatusRaw,
    this.closureReportsCount = 0,
    this.isClosureHighlighted = false,
    this.rawImageUrl,
    this.recommendation,
  });

  Restaurant copyWith({
    int? id,
    String? name,
    String? address,
    String? phone,
    String? description,
    String? openTime,
    String? closeTime,
    double? latitude,
    double? longitude,
    bool? isSponsor,
    double? rating,
    double? adminRating,
    bool? isActive,
    double? distanceMeters,
    double? distanceKm,
    List<String>? serviceLicenses,
    List<LicenseBadgeInfo>? licenseBadges,
    Map<String, String>? serviceLicenseImages,
    String? mapsUrl,
    String? coordsSource,
    int? reviewsCount,
    bool? isOpen,
    String? openStatus,
    String? openStatusRaw,
    int? closureReportsCount,
    bool? isClosureHighlighted,
    String? rawImageUrl,
    RestaurantRecommendation? recommendation,
  }) {
    return Restaurant(
      id: id ?? this.id,
      name: name ?? this.name,
      address: address ?? this.address,
      phone: phone ?? this.phone,
      description: description ?? this.description,
      openTime: openTime ?? this.openTime,
      closeTime: closeTime ?? this.closeTime,
      latitude: latitude ?? this.latitude,
      longitude: longitude ?? this.longitude,
      isSponsor: isSponsor ?? this.isSponsor,
      rating: rating ?? this.rating,
      adminRating: adminRating ?? this.adminRating,
      isActive: isActive ?? this.isActive,
      distanceMeters: distanceMeters ?? this.distanceMeters,
      distanceKm: distanceKm ?? this.distanceKm,
      serviceLicenses: serviceLicenses ?? this.serviceLicenses,
      licenseBadges: licenseBadges ?? this.licenseBadges,
      serviceLicenseImages: serviceLicenseImages ?? this.serviceLicenseImages,
      mapsUrl: mapsUrl ?? this.mapsUrl,
      coordsSource: coordsSource ?? this.coordsSource,
      reviewsCount: reviewsCount ?? this.reviewsCount,
      isOpen: isOpen ?? this.isOpen,
      openStatus: openStatus ?? this.openStatus,
      openStatusRaw: openStatusRaw ?? this.openStatusRaw,
      closureReportsCount: closureReportsCount ?? this.closureReportsCount,
      isClosureHighlighted: isClosureHighlighted ?? this.isClosureHighlighted,
      rawImageUrl: rawImageUrl ?? this.rawImageUrl,
      recommendation: recommendation ?? this.recommendation,
    );
  }

  factory Restaurant.fromJson(Map<String, dynamic> json) {
    double? distKm;
    double? distM;

    if (json['distance_km'] != null) {
      distKm = (json['distance_km'] as num).toDouble();
      distM = distKm * 1000;
    } else if (json['distance_meters'] != null) {
      distM = (json['distance_meters'] as num).toDouble();
      distKm = distM / 1000;
    }

    var rawLicenses = json['service_licenses'];
    List<String> licensesList = [];
    if (rawLicenses is List) {
      licensesList = rawLicenses.map((e) => e.toString()).toList();
    }

    var rawBadges = json['license_badges'];
    List<LicenseBadgeInfo> badgesList = [];
    if (rawBadges is List) {
      for (final item in rawBadges) {
        if (item is Map<String, dynamic>) {
          final parsed = LicenseBadgeInfo.fromJson(item);
          if (parsed.label.isNotEmpty) badgesList.add(parsed);
        } else if (item is Map) {
          final parsed = LicenseBadgeInfo.fromJson(Map<String, dynamic>.from(item));
          if (parsed.label.isNotEmpty) badgesList.add(parsed);
        }
      }
    }

    final licenseImagesMap = <String, String>{};
    if (json['service_license_images'] is Map) {
      for (final entry in (json['service_license_images'] as Map).entries) {
        final code = entry.key.toString().trim();
        final resolvedUrl = Env.resolveMediaUrl(entry.value?.toString());
        if (code.isNotEmpty && resolvedUrl != null) {
          licenseImagesMap[code] = resolvedUrl;
        }
      }
    }

    return Restaurant(
      id: json['id'] as int,
      name: json['name'] as String,
      address: DisplayFormat.address(json['address'] as String?),
      phone: json['phone'] as String?,
      description: json['description'] as String?,
      openTime: json['open_time'] as String?,
      closeTime: json['close_time'] as String?,
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      isSponsor: json['is_sponsor'] as bool? ?? false,
      rating: json['rating'] != null ? (json['rating'] as num).toDouble() : null,
      adminRating: json['admin_rating'] != null ? (json['admin_rating'] as num).toDouble() : null,
      isActive: json['is_active'] as bool? ?? true,
      distanceMeters: distM,
      distanceKm: distKm,
      appliedRadiusKm: (json['applied_radius_km'] as num?)?.toDouble(),
      isFallback: json['is_fallback'] as bool? ?? false,
      serviceLicenses: licensesList,
      licenseBadges: badgesList,
      serviceLicenseImages: licenseImagesMap,
      mapsUrl: json['maps_url'] as String?,
      coordsSource: json['coords_source'] as String?,
      reviewsCount: (json['reviews_count'] as num?)?.toInt() ?? 0,
      isOpen: json['is_open'] as bool?,
      openStatus: json['open_status'] as String?,
      openStatusRaw: json['open_status_raw'] as String?,
      closureReportsCount: (json['closure_reports_count'] as num?)?.toInt() ?? 0,
      isClosureHighlighted: json['is_closure_highlighted'] as bool? ?? false,
      rawImageUrl: (json['image_url'] as String?)?.trim().isNotEmpty == true
          ? (json['image_url'] as String).trim()
          : (json['imageUrl'] as String?)?.trim(),
      recommendation: json['recommendation'] != null && json['recommendation'] is Map
          ? RestaurantRecommendation.fromJson(json['recommendation'] as Map<String, dynamic>)
          : null,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'name': name,
    'address': address,
    'phone': phone,
    'description': description,
    'open_time': openTime,
    'close_time': closeTime,
    'latitude': latitude,
    'longitude': longitude,
    'is_sponsor': isSponsor,
    'rating': rating,
    'admin_rating': adminRating,
    'is_active': isActive,
    'distance_meters': distanceMeters,
    'distance_km': distanceKm,
    'applied_radius_km': appliedRadiusKm,
    'is_fallback': isFallback,
    'service_licenses': serviceLicenses,
    if (licenseBadges.isNotEmpty) 'license_badges': licenseBadges.map((b) => b.toJson()).toList(),
    if (serviceLicenseImages.isNotEmpty) 'service_license_images': serviceLicenseImages,
    'maps_url': mapsUrl,
    'coords_source': coordsSource,
    'reviews_count': reviewsCount,
    'is_open': isOpen,
    'open_status': openStatus,
    'open_status_raw': openStatusRaw,
    if (rawImageUrl != null) 'image_url': rawImageUrl,
    if (recommendation != null) 'recommendation': recommendation!.toJson(),
  };
}

bool isValidImageUrl(String? raw) {
  if (raw == null) return false;
  final trimmed = raw.trim();
  if (trimmed.isEmpty || trimmed.length > 1000) return false;
  if (RegExp(r'[\x00-\x20\x7f-\x9f\\]').hasMatch(trimmed)) return false;
  final uri = Uri.tryParse(trimmed);
  if (uri == null || !uri.hasScheme) return false;
  final scheme = uri.scheme.toLowerCase();
  if (scheme != 'http' && scheme != 'https') return false;
  if (uri.host.isEmpty) return false;
  if (uri.userInfo.isNotEmpty) return false;
  return true;
}

bool isDishAssetUrl(String? raw) {
  if (raw == null) return false;
  final trimmed = raw.trim();
  if (trimmed.isEmpty) return false;
  final uri = Uri.tryParse(trimmed);
  final rawSegments = uri != null ? uri.pathSegments : trimmed.split('/');
  final segments = rawSegments.map((s) => s.trim().toLowerCase()).where((s) => s.isNotEmpty).toList();
  for (var i = 0; i + 1 < segments.length; i++) {
    if ((segments[i] == 'ptc1' || segments[i] == 'uploads') && segments[i + 1] == 'dishes') {
      return true;
    }
  }
  return false;
}

String? sanitizeStoreImageUrl(String? raw) {
  if (!isValidImageUrl(raw)) return null;
  final trimmed = raw!.trim();
  if (isDishAssetUrl(trimmed)) return null;
  return trimmed;
}

bool isValidAvatarUrl(String? raw) => isValidImageUrl(raw);

class RoleLoginResponse {
  final String role;
  final int id;
  final String email;
  final String? fullName;
  final String? shopName;
  final String? phone;
  final String? avatarUrl;
  final String sessionId;
  final String accessToken;
  final DateTime? expiresAt;

  RoleLoginResponse({
    required this.role,
    required this.id,
    required this.email,
    this.fullName,
    this.shopName,
    this.phone,
    this.avatarUrl,
    required this.sessionId,
    String? accessToken,
    this.expiresAt,
  }) : accessToken = accessToken ?? sessionId;

  factory RoleLoginResponse.fromJson(Map<String, dynamic> json) {
    final Map<String, dynamic> data = (json['data'] != null && json['data'] is Map<String, dynamic>)
        ? json['data'] as Map<String, dynamic>
        : json;

    final String sid = (json['session_id'] ??
        data['session_id'] ??
        json['access_token'] ??
        data['access_token'] ??
        '') as String;

    DateTime? parsedExpiresAt;
    if (json['expires_at'] != null) {
      parsedExpiresAt = DateTime.tryParse(json['expires_at'].toString());
    } else if (data['expires_at'] != null) {
      parsedExpiresAt = DateTime.tryParse(data['expires_at'].toString());
    }

    return RoleLoginResponse(
      role: json['role'] as String? ?? 'user',
      id: (data['id'] ?? json['id'] ?? 0) as int,
      email: (data['email'] ?? json['email'] ?? '') as String,
      fullName: (data['full_name'] ?? json['full_name']) as String?,
      shopName: (data['shop_name'] ?? json['shop_name']) as String?,
      phone: (data['phone'] ?? json['phone']) as String?,
      avatarUrl: (data['avatar_url'] ?? json['avatar_url']) as String?,
      sessionId: sid,
      accessToken: sid,
      expiresAt: parsedExpiresAt,
    );
  }

  RoleLoginResponse copyWith({
    String? role,
    int? id,
    String? email,
    String? fullName,
    String? shopName,
    String? phone,
    String? avatarUrl,
    bool clearAvatarUrl = false,
    String? sessionId,
    String? accessToken,
    DateTime? expiresAt,
  }) {
    return RoleLoginResponse(
      role: role ?? this.role,
      id: id ?? this.id,
      email: email ?? this.email,
      fullName: fullName ?? this.fullName,
      shopName: shopName ?? this.shopName,
      phone: phone ?? this.phone,
      avatarUrl: clearAvatarUrl ? null : (avatarUrl ?? this.avatarUrl),
      sessionId: sessionId ?? this.sessionId,
      accessToken: accessToken ?? this.accessToken,
      expiresAt: expiresAt ?? this.expiresAt,
    );
  }

  Map<String, dynamic> toJson() => {
    'role': role,
    'id': id,
    'email': email,
    'full_name': fullName,
    'shop_name': shopName,
    'phone': phone,
    'avatar_url': avatarUrl,
    'session_id': sessionId,
    'access_token': accessToken,
    'expires_at': expiresAt?.toIso8601String(),
  };
}

class GeocodePlace {
  final String displayName;
  final double latitude;
  final double longitude;

  GeocodePlace({
    required this.displayName,
    required this.latitude,
    required this.longitude,
  });

  factory GeocodePlace.fromJson(Map<String, dynamic> json) {
    return GeocodePlace(
      displayName: json['display_name'] as String? ?? json['address'] as String? ?? tr('place_default'),
      latitude: (json['latitude'] ?? json['lat'] as num).toDouble(),
      longitude: (json['longitude'] ?? json['lon'] as num).toDouble(),
    );
  }
}

class Category {
  final int id;
  final int? restaurantId;
  final String name;
  final String? description;
  final int displayOrder;
  final bool isActive;
  final int dishCount;

  Category({
    required this.id,
    this.restaurantId,
    required this.name,
    this.description,
    this.displayOrder = 0,
    this.isActive = true,
    this.dishCount = 0,
  });

  factory Category.fromJson(Map<String, dynamic> json) {
    return Category(
      id: json['id'] as int,
      restaurantId: json['restaurant_id'] as int?,
      name: json['name'] as String,
      description: json['description'] as String?,
      displayOrder: json['display_order'] as int? ?? 0,
      isActive: json['is_active'] as bool? ?? true,
      dishCount: json['dish_count'] as int? ?? 0,
    );
  }
}

/// Một mốc dự báo thời tiết theo giờ trả về từ Backend (Open-Meteo).
class HourlyWeatherPoint {
  final String time;
  final double temperature;
  final int? precipitationProbability;
  final double precipitation;
  final int weatherCode;
  final String description;
  final String? iconUrl;
  final double? uvIndex;

  const HourlyWeatherPoint({
    required this.time,
    required this.temperature,
    this.precipitationProbability,
    this.precipitation = 0.0,
    this.weatherCode = 0,
    this.description = '',
    this.iconUrl,
    this.uvIndex,
  });

  factory HourlyWeatherPoint.fromJson(Map<String, dynamic> json) {
    return HourlyWeatherPoint(
      time: json['time'] as String? ?? '',
      temperature: (json['temperature'] as num?)?.toDouble() ?? 0.0,
      precipitationProbability: (json['precipitation_probability'] as num?)?.toInt(),
      precipitation: (json['precipitation'] as num?)?.toDouble() ?? 0.0,
      weatherCode: (json['weather_code'] as num?)?.toInt() ?? 0,
      description: json['description'] as String? ?? '',
      iconUrl: json['icon_url'] as String?,
      uvIndex: (json['uv_index'] as num?)?.toDouble(),
    );
  }
}

class CurrentWeather {
  final double temperature;
  final double? feelsLike;
  final int? humidity;
  final double? precipitation;
  final int? precipitationProbability;
  final double? windSpeedKmh;
  final double? uvIndex;
  final int? cloudCover;
  final String condition;
  final String description;
  final String? icon;
  final String? iconUrl;
  final double latitude;
  final double longitude;
  final String? locationName;
  final String? dbCondition;
  final int? weatherLabel;
  final String? weatherLabelName;
  final bool isLive;
  final String? provider;
  final List<HourlyWeatherPoint> hourlyForecast;

  CurrentWeather({
    required this.temperature,
    this.feelsLike,
    this.humidity,
    this.precipitation,
    this.precipitationProbability,
    this.windSpeedKmh,
    this.uvIndex,
    this.cloudCover,
    required this.condition,
    required this.description,
    this.icon,
    this.iconUrl,
    required this.latitude,
    required this.longitude,
    this.locationName,
    this.dbCondition,
    this.weatherLabel,
    this.weatherLabelName,
    this.isLive = true,
    this.provider,
    this.hourlyForecast = const [],
  });

  factory CurrentWeather.fromJson(Map<String, dynamic> json) {
    final rawHourly = json['hourly_forecast'];
    final hourlyList = rawHourly is List
        ? rawHourly
            .whereType<Map<String, dynamic>>()
            .map(HourlyWeatherPoint.fromJson)
            .toList()
        : <HourlyWeatherPoint>[];
    return CurrentWeather(
      temperature: (json['temperature'] as num).toDouble(),
      feelsLike: (json['feels_like'] as num?)?.toDouble(),
      humidity: (json['humidity'] as num?)?.toInt(),
      precipitation: (json['precipitation'] as num?)?.toDouble(),
      precipitationProbability: (json['precipitation_probability'] as num?)?.toInt(),
      windSpeedKmh: (json['wind_speed_kmh'] as num?)?.toDouble(),
      uvIndex: (json['uv_index'] as num?)?.toDouble(),
      cloudCover: (json['cloud_cover'] as num?)?.toInt(),
      condition: json['condition'] as String? ?? 'Clear',
      description: json['description'] as String? ?? tr('wx.troi_dep'),
      icon: json['icon'] as String?,
      iconUrl: json['icon_url'] as String?,
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      locationName: json['location_name'] as String?,
      dbCondition: json['db_condition'] as String?,
      weatherLabel: (json['weather_label'] as num?)?.toInt(),
      weatherLabelName: json['weather_label_name'] as String?,
      isLive: json['is_live'] as bool? ?? true,
      provider: json['provider'] as String?,
      hourlyForecast: hourlyList,
    );
  }
}

class Dish {
  final int id;
  final int restaurantId;
  final int? categoryId;
  final String? category;
  final String? categoryName;
  final int? mealTypeId;
  final String? mealTypeName;
  final String name;
  final double price;
  final int? calories;
  final String? description;
  final String? imageUrl;
  final int spicyLevel;
  final List<String> dietaryTags;
  final List<String> mealTypes;
  final List<String> allergens;
  final String mealType;
  final List<String> ingredients;
  final bool isAvailable;
  final bool bestSeller;
  final double? rating;
  final MacroEstimate? macroEstimate;
  int get spiceLevel => spicyLevel;
  List<String> get tags => dietaryTags;
  String get displayName => name;
  String? get displayDescription => description;

  bool matchesQuery(String query) {
    final q = query.trim().toLowerCase();
    if (q.isEmpty) return true;
    return name.toLowerCase().contains(q) ||
        (description?.toLowerCase().contains(q) ?? false);
  }

  Dish({
    required this.id,
    required this.restaurantId,
    this.categoryId,
    this.category,
    this.categoryName,
    this.mealTypeId,
    this.mealTypeName,
    required this.name,
    required this.price,
    this.calories,
    this.description,
    this.imageUrl,
    this.spicyLevel = 0,
    this.dietaryTags = const [],
    this.mealTypes = const [],
    this.allergens = const [],
    this.mealType = 'all_day',
    this.ingredients = const [],
    this.isAvailable = true,
    this.bestSeller = false,
    this.rating,
    this.macroEstimate,
  });

  factory Dish.fromJson(Map<String, dynamic> json) {
    var rawIngredients = json['ingredients'];
    List<String> ingredientsList = [];
    if (rawIngredients is List) {
      ingredientsList = rawIngredients.map((e) => e.toString()).toList();
    }

    var rawDietary = json['dietary_tags'];
    List<String> dietaryList = [];
    if (rawDietary is List) {
      dietaryList = rawDietary.map((e) => e.toString()).toList();
    }

    var rawMealTypes = json['meal_types'];
    List<String> mealTypesList = [];
    if (rawMealTypes is List) {
      mealTypesList = rawMealTypes.map((e) => e.toString()).toList();
    }

    var rawAllergens = json['allergens'];
    List<String> allergensList = [];
    if (rawAllergens is List) {
      allergensList = rawAllergens.map((e) => e.toString()).toList();
    }

    String derivedMealType = json['meal_type'] as String? ??
        (mealTypesList.isNotEmpty ? mealTypesList.first : 'all_day');

    return Dish(
      id: json['id'] as int,
      restaurantId: json['restaurant_id'] as int,
      categoryId: json['category_id'] as int?,
      category: json['category'] as String?,
      categoryName: json['category_name'] as String?,
      mealTypeId: json['meal_type_id'] as int?,
      mealTypeName: json['meal_type_name'] as String?,
      name: json['name'] as String,
      price: (json['price'] as num).toDouble(),
      calories: json['calories'] as int?,
      description: json['description'] as String?,
      imageUrl: json['image_url'] as String?,
      spicyLevel: json['spicy_level'] as int? ?? 0,
      dietaryTags: dietaryList,
      mealTypes: mealTypesList,
      allergens: allergensList,
      mealType: derivedMealType,
      ingredients: ingredientsList,
      isAvailable: json['is_available'] as bool? ?? true,
      bestSeller: json['best_seller'] == true,
      macroEstimate: json['macro_estimate'] is Map<String, dynamic>
          ? MacroEstimate.fromJson(json['macro_estimate'] as Map<String, dynamic>)
          : null,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'restaurant_id': restaurantId,
    if (categoryId != null) 'category_id': categoryId,
    if (category != null) 'category': category,
    if (categoryName != null) 'category_name': categoryName,
    if (mealTypeId != null) 'meal_type_id': mealTypeId,
    if (mealTypeName != null) 'meal_type_name': mealTypeName,
    'name': name,
    'price': price,
    if (calories != null) 'calories': calories,
    if (description != null) 'description': description,
    if (imageUrl != null) 'image_url': imageUrl,
    'spicy_level': spicyLevel,
    'dietary_tags': dietaryTags,
    'meal_types': mealTypes,
    'allergens': allergens,
    'meal_type': mealType,
    'ingredients': ingredients,
    'is_available': isAvailable,
    'best_seller': bestSeller,
    if (rating != null) 'rating': rating,
    if (macroEstimate != null) 'macro_estimate': macroEstimate!.toJson(),
  };
}

class FavouriteDish {
  final int id;
  final int userId;
  final int dishId;
  final String createdAt;
  final Dish? dish;

  FavouriteDish({
    required this.id,
    required this.userId,
    required this.dishId,
    required this.createdAt,
    this.dish,
  });

  factory FavouriteDish.fromJson(Map<String, dynamic> json) {
    return FavouriteDish(
      id: json['id'] as int,
      userId: json['user_id'] as int,
      dishId: json['dish_id'] as int,
      createdAt: json['created_at'] as String? ?? '',
      dish: json['dish'] != null ? Dish.fromJson(json['dish'] as Map<String, dynamic>) : null,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'user_id': userId,
    'dish_id': dishId,
    'created_at': createdAt,
    if (dish != null) 'dish': dish!.toJson(),
  };
}

class Opinion {
  final int id;
  final int userId;
  final int categoryId;
  final bool hide;
  final int score;
  final String createdAt;
  final String updatedAt;

  Opinion({
    required this.id,
    required this.userId,
    required this.categoryId,
    this.hide = false,
    this.score = 0,
    required this.createdAt,
    required this.updatedAt,
  });

  factory Opinion.fromJson(Map<String, dynamic> json) {
    return Opinion(
      id: json['id'] as int,
      userId: json['user_id'] as int,
      categoryId: json['category_id'] as int,
      hide: json['hide'] as bool? ?? false,
      score: json['score'] as int? ?? 0,
      createdAt: json['created_at'] as String? ?? '',
      updatedAt: json['updated_at'] as String? ?? '',
    );
  }

  Map<String, dynamic> toJson() => {
    'category_id': categoryId,
    'hide': hide,
    'score': score,
  };
}

typedef OptionUser = Opinion;

class UserProfile {
  final int id;
  final int userId;
  final String? fullName;
  final String? phone;
  final String? avatarUrl;
  final double? heightCm;
  final double? weightKg;
  final String? gender;
  final int? birthYear;
  final String? activityLevel;
  final String? targetGoal;
  final List<int> favoriteCategoryIds;
  final List<String> dietaryPreferences;
  final String? spicyTolerance;
  final List<String> allergies;
  final String? budgetRange;
  final bool isOnboarded;
  final String? onboardedAt;
  final double? bmi;
  final String? bmiCategory;

  UserProfile({
    required this.id,
    required this.userId,
    this.fullName,
    this.phone,
    this.avatarUrl,
    this.heightCm,
    this.weightKg,
    this.gender,
    this.birthYear,
    this.activityLevel,
    this.targetGoal,
    this.favoriteCategoryIds = const [],
    this.dietaryPreferences = const [],
    this.spicyTolerance,
    this.allergies = const [],
    this.budgetRange,
    this.isOnboarded = false,
    this.onboardedAt,
    this.bmi,
    this.bmiCategory,
  });

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    List<int> catIds = [];
    if (json['favorite_category_ids'] != null && json['favorite_category_ids'] is List) {
      catIds = (json['favorite_category_ids'] as List).map((e) => (e as num).toInt()).toList();
    }

    List<String> diets = [];
    if (json['dietary_preferences'] != null && json['dietary_preferences'] is List) {
      diets = (json['dietary_preferences'] as List).map((e) => e.toString()).toList();
    }

    List<String> algs = [];
    if (json['allergies'] != null && json['allergies'] is List) {
      algs = (json['allergies'] as List).map((e) => e.toString()).toList();
    }

    return UserProfile(
      id: json['id'] as int? ?? 0,
      userId: json['user_id'] as int? ?? 0,
      fullName: json['full_name'] as String?,
      phone: json['phone'] as String?,
      avatarUrl: json['avatar_url'] as String?,
      heightCm: json['height_cm'] != null ? (json['height_cm'] as num).toDouble() : null,
      weightKg: json['weight_kg'] != null ? (json['weight_kg'] as num).toDouble() : null,
      gender: json['gender'] as String?,
      birthYear: json['birth_year'] != null ? (json['birth_year'] as num).toInt() : null,
      activityLevel: json['activity_level'] as String?,
      targetGoal: json['target_goal'] as String?,
      favoriteCategoryIds: catIds,
      dietaryPreferences: diets,
      spicyTolerance: json['spicy_tolerance'] as String?,
      allergies: algs,
      budgetRange: json['budget_range'] as String?,
      isOnboarded: json['is_onboarded'] as bool? ?? false,
      onboardedAt: json['onboarded_at'] as String?,
      bmi: json['bmi'] != null ? (json['bmi'] as num).toDouble() : null,
      bmiCategory: json['bmi_category'] as String?,
    );
  }

  Map<String, dynamic> toJson({bool completeOnboarding = false}) => {
    if (heightCm != null) 'height_cm': heightCm,
    if (weightKg != null) 'weight_kg': weightKg,
    if (gender != null) 'gender': gender,
    if (birthYear != null) 'birth_year': birthYear,
    if (activityLevel != null) 'activity_level': activityLevel,
    if (targetGoal != null) 'target_goal': targetGoal,
    'favorite_category_ids': favoriteCategoryIds,
    'dietary_preferences': dietaryPreferences,
    if (spicyTolerance != null) 'spicy_tolerance': spicyTolerance,
    'allergies': allergies,
    if (budgetRange != null) 'budget_range': budgetRange,
    'complete_onboarding': completeOnboarding,
  };
}





class FeaturedDish {
  final int id;
  final String name;
  final double price;
  final int? calories;
  final String? imageUrl;
  final int? categoryId;
  final List<String> dietaryTags;
  final bool bestSeller;

  String get displayName => name;

  FeaturedDish({
    required this.id,
    required this.name,
    required this.price,
    this.calories,
    this.imageUrl,
    this.categoryId,
    this.dietaryTags = const [],
    this.bestSeller = false,
  });

  factory FeaturedDish.fromJson(Map<String, dynamic> json) {
    return FeaturedDish(
      id: json['id'] as int? ?? 0,
      name: json['name'] as String? ?? '',
      price: (json['price'] as num?)?.toDouble() ?? 0.0,
      calories: (json['calories'] as num?)?.toInt(),
      imageUrl: json['image_url'] as String?,
      categoryId: (json['category_id'] as num?)?.toInt(),
      dietaryTags: (json['dietary_tags'] as List?)?.map((e) => e.toString()).toList() ?? const [],
      bestSeller: json['best_seller'] == true,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'name': name,
    'price': price,
    'calories': calories,
    'image_url': imageUrl,
    'category_id': categoryId,
    'dietary_tags': dietaryTags,
    'best_seller': bestSeller,
  };
}

class RestaurantRecommendation {
  final double score;
  final FeaturedDish featuredDish;
  final List<String> badges;
  final String? explanation;

  RestaurantRecommendation({
    required this.score,
    required this.featuredDish,
    this.badges = const [],
    this.explanation,
  });

  factory RestaurantRecommendation.fromJson(Map<String, dynamic> json) {
    return RestaurantRecommendation(
      score: (json['score'] as num?)?.toDouble() ?? 0.0,
      featuredDish: FeaturedDish.fromJson(json['featured_dish'] as Map<String, dynamic>? ?? {}),
      badges: (json['badges'] as List?)?.map((e) => e.toString()).toList() ?? const [],
      explanation: json['explanation'] as String?,
    );
  }

  Map<String, dynamic> toJson() => {
    'score': score,
    'featured_dish': featuredDish.toJson(),
    'badges': badges,
    'explanation': explanation,
  };
}

class RecommendationContext {
  final String mealPeriod;
  final String mealTimeRange;
  final String weatherDesc;
  final int? weatherLabel;
  final String? weatherLabelName;
  final String? seasonName;
  final List<String> activeContextTags;
  final String targetCaloriesDisplay;
  final List<String> unverifiedAllergies;
  final String? guestNotice;
  final String disclaimer;

  RecommendationContext({
    required this.mealPeriod,
    required this.mealTimeRange,
    required this.weatherDesc,
    this.weatherLabel,
    this.weatherLabelName,
    this.seasonName,
    this.activeContextTags = const [],
    required this.targetCaloriesDisplay,
    this.unverifiedAllergies = const [],
    this.guestNotice,
    required this.disclaimer,
  });

  factory RecommendationContext.fromJson(Map<String, dynamic> json) {
    return RecommendationContext(
      mealPeriod: json['meal_period'] as String? ?? '',
      mealTimeRange: json['meal_time_range'] as String? ?? '',
      weatherDesc: json['weather_desc'] as String? ?? '',
      weatherLabel: (json['weather_label'] as num?)?.toInt(),
      weatherLabelName: json['weather_label_name'] as String?,
      seasonName: json['season_name'] as String?,
      activeContextTags: (json['active_context_tags'] as List?)?.map((e) => e.toString()).toList() ?? const [],
      targetCaloriesDisplay: json['target_calories_display'] as String? ?? '',
      unverifiedAllergies: (json['unverified_allergies'] as List?)?.map((e) => e.toString()).toList() ?? const [],
      guestNotice: json['guest_notice'] as String?,
      disclaimer: json['disclaimer'] as String? ?? '',
    );
  }
}

class ContextualRecommendation {
  final RecommendationContext context;
  final Restaurant? heroRestaurant;
  final List<Restaurant> recommendedRestaurants;

  ContextualRecommendation({
    required this.context,
    this.heroRestaurant,
    this.recommendedRestaurants = const [],
  });

  factory ContextualRecommendation.fromJson(Map<String, dynamic> json) {
    Restaurant? hero;
    if (json['hero_restaurant'] != null && json['hero_restaurant'] is Map) {
      hero = Restaurant.fromJson(json['hero_restaurant'] as Map<String, dynamic>);
    }
    List<Restaurant> list = [];
    if (json['recommended_restaurants'] != null && json['recommended_restaurants'] is List) {
      list = (json['recommended_restaurants'] as List)
          .map((e) => Restaurant.fromJson(e as Map<String, dynamic>))
          .toList();
    }
    return ContextualRecommendation(
      context: RecommendationContext.fromJson(json['context'] as Map<String, dynamic>? ?? {}),
      heroRestaurant: hero,
      recommendedRestaurants: list,
    );
  }
}


class LuckyPickResponse {
  final RecommendationContext context;
  final Restaurant? restaurant;
  final String quote;

  LuckyPickResponse({
    required this.context,
    this.restaurant,
    required this.quote,
  });

  factory LuckyPickResponse.fromJson(Map<String, dynamic> json) {
    return LuckyPickResponse(
      context: RecommendationContext.fromJson(json['context'] as Map<String, dynamic>? ?? {}),
      restaurant: json['restaurant'] != null && json['restaurant'] is Map
          ? Restaurant.fromJson(json['restaurant'] as Map<String, dynamic>)
          : null,
      quote: json['quote'] as String? ?? tr('lucky_pick_quote_default'),
    );
  }
}

class CuratedHubResponse {
  final RecommendationContext context;
  final List<Restaurant> top3QuickPicks;
  final List<Restaurant> nutritionPicks;
  final List<Restaurant> criticPicks;
  final List<Restaurant> budgetPicks;

  CuratedHubResponse({
    required this.context,
    this.top3QuickPicks = const [],
    this.nutritionPicks = const [],
    this.criticPicks = const [],
    this.budgetPicks = const [],
  });

  factory CuratedHubResponse.fromJson(Map<String, dynamic> json) {
    List<Restaurant> parseList(dynamic raw) {
      if (raw is List) {
        return raw.map((e) => Restaurant.fromJson(e as Map<String, dynamic>)).toList();
      }
      return [];
    }

    return CuratedHubResponse(
      context: RecommendationContext.fromJson(json['context'] as Map<String, dynamic>? ?? {}),
      top3QuickPicks: parseList(json['top3_quick_picks']),
      nutritionPicks: parseList(json['nutrition_picks']),
      criticPicks: parseList(json['critic_picks']),
      budgetPicks: parseList(json['budget_picks']),
    );
  }
}


class RestaurantRouteData {
  final int restaurantId;
  final String restaurantName;
  final double distanceMeters;
  final double durationSeconds;
  final List<List<double>> rawCoordinates; // [[lon, lat], ...]
  final bool isFallback;

  RestaurantRouteData({
    required this.restaurantId,
    required this.restaurantName,
    required this.distanceMeters,
    required this.durationSeconds,
    required this.rawCoordinates,
    required this.isFallback,
  });

  factory RestaurantRouteData.fromJson(Map<String, dynamic> json) {
    var rawCoords = json['coordinates'] as List? ?? [];
    List<List<double>> coords = [];
    for (var c in rawCoords) {
      if (c is List && c.length >= 2) {
        coords.add([
          (c[0] as num).toDouble(),
          (c[1] as num).toDouble(),
        ]);
      }
    }
    return RestaurantRouteData(
      restaurantId: json['restaurant_id'] as int? ?? 0,
      restaurantName: json['restaurant_name'] as String? ?? '',
      distanceMeters: (json['distance_meters'] as num?)?.toDouble() ?? 0.0,
      durationSeconds: (json['duration_seconds'] as num?)?.toDouble() ?? 0.0,
      rawCoordinates: coords,
      isFallback: json['is_fallback'] as bool? ?? false,
    );
  }
}

class MacroEstimate {
  final int proteinG;
  final int carbsG;
  final int fatG;
  final int proteinPct;
  final int carbsPct;
  final int fatPct;
  final String source;

  const MacroEstimate({
    required this.proteinG,
    required this.carbsG,
    required this.fatG,
    required this.proteinPct,
    required this.carbsPct,
    required this.fatPct,
    required this.source,
  });

  factory MacroEstimate.fromJson(Map<String, dynamic> json) {
    return MacroEstimate(
      proteinG: (json['protein_g'] as num?)?.toInt() ?? 0,
      carbsG: (json['carbs_g'] as num?)?.toInt() ?? 0,
      fatG: (json['fat_g'] as num?)?.toInt() ?? 0,
      proteinPct: (json['protein_pct'] as num?)?.toInt() ?? 0,
      carbsPct: (json['carbs_pct'] as num?)?.toInt() ?? 0,
      fatPct: (json['fat_pct'] as num?)?.toInt() ?? 0,
      source: json['source'] as String? ?? 'ingredients',
    );
  }

  /// Serializes this macro estimate for persistent offline dish caching.
  Map<String, dynamic> toJson() => {
        'protein_g': proteinG,
        'carbs_g': carbsG,
        'fat_g': fatG,
        'protein_pct': proteinPct,
        'carbs_pct': carbsPct,
        'fat_pct': fatPct,
        'source': source,
      };
}

class RestaurantReview {
  final int id;
  final int userId;
  final String userName;
  final int restaurantId;
  final int rating;
  final String? comment;
  final String createdAt;
  final String updatedAt;

  const RestaurantReview({
    required this.id,
    required this.userId,
    required this.userName,
    required this.restaurantId,
    required this.rating,
    this.comment,
    required this.createdAt,
    required this.updatedAt,
  });

  factory RestaurantReview.fromJson(Map<String, dynamic> json) {
    return RestaurantReview(
      id: (json['id'] as num?)?.toInt() ?? 0,
      userId: (json['user_id'] as num?)?.toInt() ?? 0,
      userName: json['user_name'] as String? ?? 'Thực khách',
      restaurantId: (json['restaurant_id'] as num?)?.toInt() ?? 0,
      rating: (json['rating'] as num?)?.toInt() ?? 5,
      comment: json['comment'] as String?,
      createdAt: json['created_at'] as String? ?? '',
      updatedAt: json['updated_at'] as String? ?? '',
    );
  }

  /// Serializes this review for persistent offline caching.
  Map<String, dynamic> toJson() => {
        'id': id,
        'user_id': userId,
        'user_name': userName,
        'restaurant_id': restaurantId,
        'rating': rating,
        if (comment != null) 'comment': comment,
        'created_at': createdAt,
        'updated_at': updatedAt,
      };
}

class RestaurantReviewsData {
  final int restaurantId;
  final double? averageRating;
  final int reviewsCount;
  final int userReviewsCount;
  final List<RestaurantReview> reviews;

  const RestaurantReviewsData({
    required this.restaurantId,
    this.averageRating,
    this.reviewsCount = 0,
    this.userReviewsCount = 0,
    this.reviews = const [],
  });

  factory RestaurantReviewsData.fromJson(Map<String, dynamic> json) {
    final rawList = json['reviews'] as List? ?? [];
    return RestaurantReviewsData(
      restaurantId: (json['restaurant_id'] as num?)?.toInt() ?? 0,
      averageRating: (json['average_rating'] as num?)?.toDouble(),
      reviewsCount: (json['reviews_count'] as num?)?.toInt() ?? 0,
      userReviewsCount: (json['user_reviews_count'] as num?)?.toInt() ?? 0,
      reviews: rawList
          .whereType<Map<String, dynamic>>()
          .map(RestaurantReview.fromJson)
          .toList(),
    );
  }

  /// Serializes reviews data for persistent offline caching, capping stored items to [maxReviews].
  Map<String, dynamic> toJson({int maxReviews = 20}) => {
        'restaurant_id': restaurantId,
        'average_rating': averageRating,
        'reviews_count': reviewsCount,
        'user_reviews_count': userReviewsCount,
        'reviews': reviews.take(maxReviews).map((r) => r.toJson()).toList(),
      };
}

class UserHistoryItem {
  final int id;
  final int userId;
  final int restaurantId;
  final String actionType;
  final String createdAt;
  final String restaurantName;
  final String restaurantAddress;
  final String? restaurantImageUrl;
  final double? restaurantRating;
  final int restaurantReviewsCount;
  final double? latitude;
  final double? longitude;

  const UserHistoryItem({
    required this.id,
    required this.userId,
    required this.restaurantId,
    required this.actionType,
    required this.createdAt,
    required this.restaurantName,
    this.restaurantAddress = '',
    this.restaurantImageUrl,
    this.restaurantRating,
    this.restaurantReviewsCount = 0,
    this.latitude,
    this.longitude,
  });

  factory UserHistoryItem.fromJson(Map<String, dynamic> json) {
    return UserHistoryItem(
      id: (json['id'] as num?)?.toInt() ?? 0,
      userId: (json['user_id'] as num?)?.toInt() ?? 0,
      restaurantId: (json['restaurant_id'] as num?)?.toInt() ?? 0,
      actionType: json['action_type'] as String? ?? 'view',
      createdAt: json['created_at'] as String? ?? '',
      restaurantName: json['restaurant_name'] as String? ?? '',
      restaurantAddress: DisplayFormat.address(json['restaurant_address'] as String?) ?? '',
      restaurantImageUrl: json['restaurant_image_url'] as String?,
      restaurantRating: (json['restaurant_rating'] as num?)?.toDouble(),
      restaurantReviewsCount: (json['restaurant_reviews_count'] as num?)?.toInt() ?? 0,
      latitude: (json['latitude'] as num?)?.toDouble(),
      longitude: (json['longitude'] as num?)?.toDouble(),
    );
  }

  String? get safeRestaurantImageUrl => sanitizeStoreImageUrl(restaurantImageUrl);

  Map<String, dynamic> toJson() => {
        'id': id,
        'user_id': userId,
        'restaurant_id': restaurantId,
        'action_type': actionType,
        'created_at': createdAt,
        'restaurant_name': restaurantName,
        'restaurant_address': restaurantAddress,
        'restaurant_image_url': restaurantImageUrl,
        'restaurant_rating': restaurantRating,
        'restaurant_reviews_count': restaurantReviewsCount,
        'latitude': latitude,
        'longitude': longitude,
      };

  Restaurant toRestaurant() {
    return Restaurant(
      id: restaurantId,
      name: restaurantName,
      address: restaurantAddress,
      rawImageUrl: safeRestaurantImageUrl,
      rating: restaurantRating,
      reviewsCount: restaurantReviewsCount,
      latitude: latitude ?? 21.0285,
      longitude: longitude ?? 105.8542,
    );
  }
}
