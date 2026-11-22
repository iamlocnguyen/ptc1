import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';
import 'api_service.dart';

/// Dịch vụ quản lý danh sách quán ăn yêu thích của người dùng
/// Lưu trữ bền vững qua SharedPreferences theo từng userId, đồng bộ 2 chiều với Backend API
class FavoriteRestaurantsService extends ChangeNotifier {
  static final FavoriteRestaurantsService _instance = FavoriteRestaurantsService._internal();
  factory FavoriteRestaurantsService() => _instance;
  FavoriteRestaurantsService._internal();

  static const String _keyPrefix = 'fav_restaurants_v1_';
  static const String _syncedPrefix = 'fav_restaurants_synced_v1_';

  // Cache in-memory theo userId
  final Map<int, List<Restaurant>> _userFavoritesCache = {};
  final Set<int> _syncedUsersInSession = {};
  SharedPreferences? _customPrefs;

  /// Cho phép inject mock SharedPreferences khi kiểm thử
  void setMockPrefs(SharedPreferences prefs) {
    _customPrefs = prefs;
  }

  Future<SharedPreferences?> _getPrefs() async {
    if (_customPrefs != null) return _customPrefs;
    try {
      return await SharedPreferences.getInstance();
    } catch (_) {
      return null;
    }
  }

  Future<void> _saveLocal(int userId, List<Restaurant> list) async {
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        final key = '$_keyPrefix$userId';
        final jsonStr = jsonEncode(list.map((r) => r.toJson()).toList());
        await prefs.setString(key, jsonStr);
      }
    } catch (e) {
      debugPrint('Error saving favorite restaurants: $e');
    }
  }

  /// Lấy danh sách quán ăn yêu thích của người dùng (hỗ trợ đồng bộ 2 chiều với Backend khi truyền [api])
  Future<List<Restaurant>> getFavorites(int userId, {ApiService? api}) async {
    if (!_userFavoritesCache.containsKey(userId)) {
      try {
        final prefs = await _getPrefs();
        if (prefs != null) {
          final key = '$_keyPrefix$userId';
          final raw = prefs.getString(key);
          if (raw != null && raw.isNotEmpty) {
            final List<dynamic> list = jsonDecode(raw);
            _userFavoritesCache[userId] = list
                .map((e) => Restaurant.fromJson(e as Map<String, dynamic>))
                .toList();
          } else {
            _userFavoritesCache[userId] = [];
          }
        } else {
          _userFavoritesCache[userId] = [];
        }
      } catch (e) {
        debugPrint('Error loading favorite restaurants: $e');
        _userFavoritesCache[userId] = [];
      }
    }

    if (api != null && !_syncedUsersInSession.contains(userId)) {
      _syncedUsersInSession.add(userId);
      try {
        final localIds = (_userFavoritesCache[userId] ?? []).map((r) => r.id).toList();
        final prefs = await _getPrefs();
        final alreadySynced = prefs?.getBool('$_syncedPrefix$userId') ?? false;
        final remoteList = (!alreadySynced && localIds.isNotEmpty)
            ? await api.syncFavouriteRestaurants(userId, localIds)
            : await api.getUserFavouriteRestaurants(userId);
        if (remoteList.isNotEmpty || alreadySynced) {
          _userFavoritesCache[userId] = remoteList;
          await _saveLocal(userId, remoteList);
        }
        await prefs?.setBool('$_syncedPrefix$userId', true);
      } catch (e) {
        _syncedUsersInSession.remove(userId);
        debugPrint('Error syncing favorite restaurants with backend: $e');
      }
    }

    return List.unmodifiable(_userFavoritesCache[userId] ?? []);
  }

  /// Kiểm tra xem quán đã được lưu vào yêu thích chưa
  Future<bool> isFavorite(int userId, int restaurantId, {ApiService? api}) async {
    final list = await getFavorites(userId, api: api);
    return list.any((r) => r.id == restaurantId);
  }

  /// Bật/tắt lưu quán ăn yêu thích (optimistic local + đồng bộ nền lên Backend)
  Future<bool> toggleFavorite(int userId, Restaurant restaurant, {ApiService? api}) async {
    final current = await getFavorites(userId);
    final list = List<Restaurant>.from(current);
    final index = list.indexWhere((r) => r.id == restaurant.id);
    bool added = false;
    if (index >= 0) {
      list.removeAt(index);
      added = false;
    } else {
      list.insert(0, restaurant);
      added = true;
    }
    _userFavoritesCache[userId] = list;
    await _saveLocal(userId, list);
    notifyListeners();

    if (api != null) {
      try {
        if (added) {
          await api.addFavouriteRestaurant(userId, restaurant.id);
        } else {
          await api.removeFavouriteRestaurant(userId, restaurant.id);
        }
      } catch (e) {
        debugPrint('Error syncing toggleFavorite to backend: $e');
      }
    }
    return added;
  }

  /// Xóa quán khỏi danh sách yêu thích
  Future<void> removeFavorite(int userId, int restaurantId, {ApiService? api}) async {
    final current = await getFavorites(userId);
    final list = List<Restaurant>.from(current);
    final index = list.indexWhere((r) => r.id == restaurantId);
    if (index >= 0) {
      list.removeAt(index);
      _userFavoritesCache[userId] = list;
      await _saveLocal(userId, list);
      notifyListeners();
    }
    if (api != null) {
      try {
        await api.removeFavouriteRestaurant(userId, restaurantId);
      } catch (e) {
        debugPrint('Error syncing removeFavorite to backend: $e');
      }
    }
  }

  /// Xóa cache (dùng khi đăng xuất hoặc test)
  void clearCache() {
    _userFavoritesCache.clear();
    _syncedUsersInSession.clear();
    notifyListeners();
  }
}
