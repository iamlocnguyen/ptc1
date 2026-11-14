import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';

/// Dịch vụ quản lý danh sách quán ăn yêu thích của người dùng
/// Lưu trữ bền vững qua SharedPreferences theo từng userId, đồng thời hoạt động như một ChangeNotifier
class FavoriteRestaurantsService extends ChangeNotifier {
  static final FavoriteRestaurantsService _instance = FavoriteRestaurantsService._internal();
  factory FavoriteRestaurantsService() => _instance;
  FavoriteRestaurantsService._internal();

  static const String _keyPrefix = 'fav_restaurants_v1_';
  
  // Cache in-memory theo userId
  final Map<int, List<Restaurant>> _userFavoritesCache = {};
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

  /// Lấy danh sách quán ăn yêu thích của người dùng
  Future<List<Restaurant>> getFavorites(int userId) async {
    if (_userFavoritesCache.containsKey(userId)) {
      return List.unmodifiable(_userFavoritesCache[userId]!);
    }
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        final key = '$_keyPrefix$userId';
        final raw = prefs.getString(key);
        if (raw != null && raw.isNotEmpty) {
          final List<dynamic> list = jsonDecode(raw);
          final restaurants = list.map((e) => Restaurant.fromJson(e as Map<String, dynamic>)).toList();
          _userFavoritesCache[userId] = restaurants;
          return List.unmodifiable(restaurants);
        }
      }
    } catch (e) {
      debugPrint('Error loading favorite restaurants: $e');
    }
    _userFavoritesCache[userId] = [];
    return [];
  }

  /// Kiểm tra xem quán đã được lưu vào yêu thích chưa
  Future<bool> isFavorite(int userId, int restaurantId) async {
    final list = await getFavorites(userId);
    return list.any((r) => r.id == restaurantId);
  }

  /// Bật/tắt lưu quán ăn yêu thích
  Future<bool> toggleFavorite(int userId, Restaurant restaurant) async {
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
    notifyListeners();
    return added;
  }

  /// Xóa quán khỏi danh sách yêu thích
  Future<void> removeFavorite(int userId, int restaurantId) async {
    final current = await getFavorites(userId);
    final list = List<Restaurant>.from(current);
    final index = list.indexWhere((r) => r.id == restaurantId);
    if (index >= 0) {
      list.removeAt(index);
      _userFavoritesCache[userId] = list;
      try {
        final prefs = await _getPrefs();
        if (prefs != null) {
          final key = '$_keyPrefix$userId';
          final jsonStr = jsonEncode(list.map((r) => r.toJson()).toList());
          await prefs.setString(key, jsonStr);
        }
      } catch (e) {
        debugPrint('Error removing favorite restaurant: $e');
      }
      notifyListeners();
    }
  }

  /// Xóa cache (dùng khi đăng xuất hoặc test)
  void clearCache() {
    _userFavoritesCache.clear();
    notifyListeners();
  }
}
