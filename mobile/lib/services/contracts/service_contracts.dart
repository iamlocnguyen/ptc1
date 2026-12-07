import 'package:flutter/foundation.dart' hide Category;
import '../../models/models.dart';

/// Narrow ISP contract for restaurant queries.
abstract interface class RestaurantApiPort {
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200});
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  });
}

/// Narrow ISP contract for weather queries.
abstract interface class WeatherApiPort {
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon});
}

/// Narrow ISP contract for favorite restaurants storage/sync.
abstract interface class FavoriteRestaurantsPort implements Listenable {
  Future<List<Restaurant>> getFavorites(int userId);
  Future<bool> isFavorite(int userId, int restaurantId);
}

/// Narrow ISP contract for favorite dishes storage/sync.
abstract interface class FavoriteDishesPort implements Listenable {
  Future<List<FavouriteDish>> getFavorites(int userId);
  Future<bool> isFavorite(int userId, int dishId);
}
