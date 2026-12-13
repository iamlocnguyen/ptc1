import 'dart:async';
import 'dart:convert';
import '../../l10n/app_language.dart';
import '../../models/models.dart';
import '../contracts/service_contracts.dart';
import '../offline_cache_service.dart';
import 'http_transport.dart';

/// SRP/DIP domain client for Restaurant endpoints.
class RestaurantApi implements RestaurantApiPort {
  final HttpTransport _transport;

  const RestaurantApi(this._transport);

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    if (skip < 0 || limit <= 0) {
      throw ArgumentError('skip must be >= 0 and limit must be > 0');
    }
    try {
      final res = await _transport.sendWithFallback((base, client) {
        final uri = Uri.parse('$base/restaurants?skip=$skip&limit=$limit');
        return client.get(uri).timeout(const Duration(seconds: 5));
      });

      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final decoded = jsonDecode(rawBody);
        if (decoded is! List) {
          throw const FormatException('Expected JSON list for restaurants');
        }
        final list = decoded
            .map((e) => Restaurant.fromJson(e as Map<String, dynamic>))
            .toList();
        if (skip == 0) {
          unawaited(OfflineCacheService.instance.saveRestaurantsRaw(rawBody));
        }
        return list;
      }
      throw Exception(trArgs('err_load_restaurants', {'code': res.statusCode}));
    } catch (e) {
      if (skip == 0 && OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadRestaurants();
        if (cached != null) {
          OfflineCacheService.instance.markOffline();
          return cached.take(limit).toList();
        }
      }
      rethrow;
    }
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    if (!lat.isFinite || !lon.isFinite || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
      throw ArgumentError('Coordinates out of range: lat=$lat, lon=$lon');
    }
    if (!radiusKm.isFinite || radiusKm <= 0) {
      throw ArgumentError('radiusKm must be finite and > 0');
    }
    final res = await _transport.sendWithFallback((base, client) {
      final uri = Uri.parse(
        '$base/restaurants/nearby?lat=$lat&lon=$lon&radius=$radiusKm&auto_expand=$autoExpand',
      );
      return client.get(uri).timeout(const Duration(seconds: 10));
    });

    if (res.statusCode == 200) {
      final decoded = jsonDecode(utf8.decode(res.bodyBytes));
      if (decoded is! List) {
        throw const FormatException('Expected JSON list for nearby restaurants');
      }
      return decoded
          .map((e) => Restaurant.fromJson(e as Map<String, dynamic>))
          .toList();
    }
    throw Exception(trArgs('err_search_nearby', {'code': res.statusCode}));
  }
}

/// SRP/DIP domain client for Weather endpoints.
class WeatherApi implements WeatherApiPort {
  final HttpTransport _transport;

  const WeatherApi(this._transport);

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    if (lat != null && (!lat.isFinite || lat < -90 || lat > 90)) {
      throw ArgumentError('lat out of range: $lat');
    }
    if (lon != null && (!lon.isFinite || lon < -180 || lon > 180)) {
      throw ArgumentError('lon out of range: $lon');
    }
    final query = (lat != null && lon != null) ? '?lat=$lat&lon=$lon' : '';
    try {
      final res = await _transport.sendWithFallback((base, client) {
        final uri = Uri.parse('$base/weather/current$query');
        return client.get(uri).timeout(const Duration(seconds: 5));
      });

      if (res.statusCode == 200) {
        final rawBody = utf8.decode(res.bodyBytes);
        final decoded = jsonDecode(rawBody);
        if (decoded is! Map<String, dynamic>) {
          throw const FormatException('Expected JSON object for current weather');
        }
        final weather = CurrentWeather.fromJson(decoded);
        unawaited(OfflineCacheService.instance.saveWeatherRaw(rawBody));
        return weather;
      }
      throw Exception('Failed to load current weather (HTTP ${res.statusCode})');
    } catch (e) {
      if (OfflineCacheService.isTransportError(e)) {
        final cached = await OfflineCacheService.instance.loadWeather();
        if (cached != null) {
          OfflineCacheService.instance.markOffline();
          return cached;
        }
      }
      rethrow;
    }
  }
}
