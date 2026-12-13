import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/models.dart';
import 'api_service.dart';
import 'contracts/service_contracts.dart';
import 'offline_cache_service.dart';
import 'offline_sync_queue.dart';

/// Dịch vụ quản lý danh sách món ăn yêu thích của người dùng
/// Hỗ trợ lưu trữ offline bền vững (SharedPreferences) + hợp nhất (merge) đồng bộ 2 chiều với Backend API
/// Kế thừa ChangeNotifier để cập nhật tức thì trên tất cả màn hình
class FavoriteDishesService extends ChangeNotifier implements FavoriteDishesPort {
  static final FavoriteDishesService _instance = FavoriteDishesService._internal();
  factory FavoriteDishesService() => _instance;
  FavoriteDishesService._internal();

  static const String _keyPrefix = 'fav_dishes_v1_';

  // Cache in-memory theo userId
  final Map<int, List<FavouriteDish>> _userFavoritesCache = {};
  final Set<int> _syncedUsersInSession = {};
  final Map<int, Future<List<FavouriteDish>>> _inFlightSync = {};
  int _cacheGeneration = 0;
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

  Future<List<FavouriteDish>> _getLocalFavorites(int userId) async {
    if (_userFavoritesCache.containsKey(userId)) {
      return List<FavouriteDish>.from(_userFavoritesCache[userId]!);
    }
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        final key = '$_keyPrefix$userId';
        final raw = prefs.getString(key);
        if (raw != null && raw.isNotEmpty) {
          final List<dynamic> list = jsonDecode(raw);
          final favs = list.map((e) => FavouriteDish.fromJson(e as Map<String, dynamic>)).toList();
          _userFavoritesCache[userId] = favs;
          return favs;
        }
      }
    } catch (e) {
      debugPrint('Error loading favorite dishes from storage: $e');
    }
    _userFavoritesCache[userId] = [];
    return [];
  }

  Future<void> _saveToStorage(int userId, List<FavouriteDish> list) async {
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        final key = '$_keyPrefix$userId';
        final jsonStr = jsonEncode(list.map((f) => f.toJson()).toList());
        await prefs.setString(key, jsonStr);
      }
    } catch (e) {
      debugPrint('Error saving favorite dishes to storage: $e');
    }
  }

  /// Lấy danh sách món ăn yêu thích của người dùng
  /// Hợp nhất dữ liệu giữa thiết bị cục bộ và Backend API
  @override
  Future<List<FavouriteDish>> getFavorites(int userId, {ApiService? api}) {
    if (api != null && !_syncedUsersInSession.contains(userId)) {
      final existing = _inFlightSync[userId];
      if (existing != null) {
        return existing;
      }

      final gen = _cacheGeneration;
      late final Future<List<FavouriteDish>> syncFuture;
      syncFuture = () async {
        final localFavs = await _getLocalFavorites(userId);
        try {
          // Đẩy hàng đợi thao tác món yêu thích lúc offline TRƯỚC khi tải danh sách mới từ Backend
          final flushed = await OfflineSyncQueue.instance.flushForUser(api, userId);
          if (!flushed) {
            _userFavoritesCache[userId] = localFavs;
            return List<FavouriteDish>.unmodifiable(localFavs);
          }
          final remoteFavs = await api.getUserFavourites(userId);
          if (gen != _cacheGeneration) {
            return List<FavouriteDish>.unmodifiable(_userFavoritesCache[userId] ?? localFavs);
          }
          final Map<int, FavouriteDish> map = {};
          for (final f in remoteFavs) {
            map[f.dishId] = f;
          }
          for (final f in localFavs) {
            if (!map.containsKey(f.dishId)) {
              map[f.dishId] = f;
            }
          }
          final merged = map.values.toList();
          _userFavoritesCache[userId] = merged;
          _syncedUsersInSession.add(userId);
          await _saveToStorage(userId, merged);
          notifyListeners();
          return List<FavouriteDish>.unmodifiable(merged);
        } catch (e) {
          debugPrint('Error syncing favorite dishes from API: $e');
        } finally {
          if (gen == _cacheGeneration && identical(_inFlightSync[userId], syncFuture)) {
            _inFlightSync.remove(userId);
          }
        }
        _userFavoritesCache[userId] = localFavs;
        return List<FavouriteDish>.unmodifiable(localFavs);
      }();

      _inFlightSync[userId] = syncFuture;
      return syncFuture;
    }

    return () async {
      final localFavs = await _getLocalFavorites(userId);
      _userFavoritesCache[userId] = localFavs;
      return List<FavouriteDish>.unmodifiable(localFavs);
    }();
  }

  /// Kiểm tra xem món ăn đã được lưu vào yêu thích chưa
  @override
  Future<bool> isFavorite(int userId, int dishId) async {
    final list = await getFavorites(userId);
    return list.any((f) => f.dishId == dishId);
  }

  /// Bật/tắt lưu món ăn yêu thích
  Future<bool> toggleFavorite(int userId, Dish dish, {ApiService? api}) async {
    final current = await _getLocalFavorites(userId);
    final list = List<FavouriteDish>.from(current);
    final index = list.indexWhere((f) => f.dishId == dish.id);
    bool added = false;

    if (index >= 0) {
      list.removeAt(index);
      added = false;
      if (api != null) {
        api.removeFavouriteDish(userId, dish.id).catchError((e) async {
          if (OfflineCacheService.isTransportError(e)) {
            await OfflineSyncQueue.instance.enqueue(
              OfflineFavOp(
                entity: 'dish',
                userId: userId,
                entityId: dish.id,
                action: 'remove',
              ),
            );
          }
          debugPrint('Error calling remote removeFavouriteDish: $e');
        });
      }
    } else {
      final newFav = FavouriteDish(
        id: DateTime.now().millisecondsSinceEpoch,
        userId: userId,
        dishId: dish.id,
        createdAt: DateTime.now().toIso8601String(),
        dish: dish,
      );
      list.insert(0, newFav);
      added = true;
      if (api != null) {
        api.addFavouriteDish(userId, dish.id).catchError((e) async {
          if (OfflineCacheService.isTransportError(e)) {
            await OfflineSyncQueue.instance.enqueue(
              OfflineFavOp(
                entity: 'dish',
                userId: userId,
                entityId: dish.id,
                action: 'add',
              ),
            );
          }
          debugPrint('Error calling remote addFavouriteDish: $e');
        });
      }
    }

    _userFavoritesCache[userId] = list;
    await _saveToStorage(userId, list);
    notifyListeners();
    return added;
  }

  /// Xóa món khỏi danh sách yêu thích
  Future<void> removeFavorite(int userId, int dishId, {ApiService? api}) async {
    final current = await _getLocalFavorites(userId);
    final list = List<FavouriteDish>.from(current);
    final index = list.indexWhere((f) => f.dishId == dishId);
    if (index >= 0) {
      list.removeAt(index);
      _userFavoritesCache[userId] = list;

      if (api != null) {
        try {
          await api.removeFavouriteDish(userId, dishId);
        } catch (e) {
          if (OfflineCacheService.isTransportError(e)) {
            await OfflineSyncQueue.instance.enqueue(
              OfflineFavOp(
                entity: 'dish',
                userId: userId,
                entityId: dishId,
                action: 'remove',
              ),
            );
          }
          debugPrint('Error calling remote removeFavouriteDish: $e');
        }
      }

      await _saveToStorage(userId, list);
      notifyListeners();
    }
  }

  /// Cập nhật cache trực tiếp từ kết quả API
  void updateCache(int userId, List<FavouriteDish> list) {
    _userFavoritesCache[userId] = list;
    _saveToStorage(userId, list).ignore();
  }

  /// Xóa cache (khi đăng xuất hoặc test)
  void clearCache() {
    _cacheGeneration++;
    _userFavoritesCache.clear();
    _syncedUsersInSession.clear();
    _inFlightSync.clear();
    notifyListeners();
  }
}
