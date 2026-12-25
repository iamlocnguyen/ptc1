import 'dart:async';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

import 'network_status.dart';

/// Disk cache tối giản cho ảnh quán ăn và món ăn phục vụ chế độ ngoại tuyến.
///
/// - Lưu file ảnh trong `ApplicationSupportDirectory/offline_images_v1`.
/// - Ghi nguyên tử qua file `.tmp` rồi `rename` để tránh file hỏng khi tắt app đột ngột.
/// - Giữ map bộ nhớ nhỏ để lookup đồng bộ (`getCachedFileSync`) không bị nháy ảnh.
/// - Chạy nền `prefetch` với giới hạn đồng thời để không làm nghẽn mạng.
class OfflineImageCacheService {
  OfflineImageCacheService._();

  static final OfflineImageCacheService instance = OfflineImageCacheService._();

  static const String _cacheFolderName = 'offline_images_v1';
  static const int _maxCachedFiles = 250;
  static const int _maxConcurrentPrefetches = 3;
  static const Duration _downloadTimeout = Duration(seconds: 12);

  final Map<String, File> _memoryFiles = {};
  final Set<String> _missingMemory = {};
  final Map<String, Future<File?>> _inFlight = {};

  Directory? _cacheDir;
  bool _dirInitFailed = false;
  Future<Directory?>? _dirInitFuture;

  int _activePrefetches = 0;
  final List<String> _prefetchQueue = [];
  final Set<String> _queuedUrls = {};

  /// Checks whether [url] is a valid `http`/`https` URL eligible for caching.
  static bool isCacheableUrl(String? url) {
    if (kIsWeb || url == null) return false;
    final trimmed = url.trim();
    if (trimmed.isEmpty) return false;
    final uri = Uri.tryParse(trimmed);
    return uri != null && (uri.scheme == 'http' || uri.scheme == 'https') && uri.host.isNotEmpty;
  }

  /// Deterministic 64-bit hash (two 32-bit FNV-1a lanes) for safe filenames.
  static String _urlKey(String url) {
    int h1 = 0x811c9dc5;
    int h2 = 0x9e3779b9;
    for (final unit in url.codeUnits) {
      h1 ^= unit;
      h1 = (h1 * 0x01000193) & 0xFFFFFFFF;
      h2 ^= unit;
      h2 = (h2 * 0x85ebca6b) & 0xFFFFFFFF;
    }
    return '${h1.toRadixString(16).padLeft(8, '0')}${h2.toRadixString(16).padLeft(8, '0')}';
  }

  Future<Directory?> _getCacheDir() {
    if (kIsWeb || _dirInitFailed) return Future<Directory?>.value(null);
    if (_cacheDir != null) return Future<Directory?>.value(_cacheDir);
    return _dirInitFuture ??= _initCacheDir();
  }

  Future<Directory?> _initCacheDir() async {
    try {
      final base = await getApplicationSupportDirectory();
      final dir = Directory('${base.path}${Platform.pathSeparator}$_cacheFolderName');
      if (!await dir.exists()) {
        await dir.create(recursive: true);
      }
      _cacheDir = dir;
      return dir;
    } catch (e) {
      _dirInitFailed = true;
      debugPrint('OfflineImageCacheService init failed: $e');
      return null;
    }
  }

  /// Synchronous memory lookup for flicker-free rendering.
  File? getCachedFileSync(String? url) {
    if (!isCacheableUrl(url)) return null;
    final normalized = url!.trim();
    return _memoryFiles[normalized];
  }

  /// Checks if [url] already exists on disk (and populates the memory cache).
  Future<File?> getCachedFile(String? url) async {
    if (!isCacheableUrl(url)) return null;
    final normalized = url!.trim();
    final mem = _memoryFiles[normalized];
    if (mem != null) return mem;
    if (_missingMemory.contains(normalized)) return null;

    final dir = await _getCacheDir();
    if (dir == null) return null;

    try {
      final file = File('${dir.path}${Platform.pathSeparator}${_urlKey(normalized)}.img');
      if (await file.exists() && await file.length() > 0) {
        _memoryFiles[normalized] = file;
        return file;
      }
      _missingMemory.add(normalized);
    } catch (_) {}
    return null;
  }

  /// Returns the cached [File] or downloads it when online.
  Future<File?> ensureCached(String? url) async {
    if (!isCacheableUrl(url)) return null;
    final normalized = url!.trim();

    final cached = await getCachedFile(normalized);
    if (cached != null) return cached;

    if (NetworkStatus.instance.isOffline.value) return null;

    return _inFlight.putIfAbsent(normalized, () async {
      try {
        return await _downloadAndSave(normalized);
      } finally {
        _inFlight.remove(normalized);
      }
    });
  }

  /// Fire-and-forget background prefetch for restaurant and dish image URLs.
  void prefetch(Iterable<String?> urls) {
    if (kIsWeb || NetworkStatus.instance.isOffline.value) return;
    for (final raw in urls) {
      if (!isCacheableUrl(raw)) continue;
      final url = raw!.trim();
      if (_memoryFiles.containsKey(url) ||
          _inFlight.containsKey(url) ||
          _queuedUrls.contains(url)) {
        continue;
      }
      _queuedUrls.add(url);
      _prefetchQueue.add(url);
    }
    _pumpPrefetchQueue();
  }

  void _pumpPrefetchQueue() {
    while (_activePrefetches < _maxConcurrentPrefetches && _prefetchQueue.isNotEmpty) {
      final url = _prefetchQueue.removeAt(0);
      _queuedUrls.remove(url);
      if (NetworkStatus.instance.isOffline.value) {
        _prefetchQueue.clear();
        _queuedUrls.clear();
        return;
      }
      _activePrefetches++;
      unawaited(
        ensureCached(url).whenComplete(() {
          _activePrefetches--;
          _pumpPrefetchQueue();
        }),
      );
    }
  }

  Future<File?> _downloadAndSave(String url) async {
    final dir = await _getCacheDir();
    if (dir == null) return null;

    final uri = Uri.tryParse(url);
    if (uri == null) return null;

    final targetPath = '${dir.path}${Platform.pathSeparator}${_urlKey(url)}.img';
    final tmpFile = File('$targetPath.tmp');
    final targetFile = File(targetPath);

    try {
      final res = await http.get(uri).timeout(_downloadTimeout);
      if (res.statusCode != 200 || res.bodyBytes.isEmpty) return null;

      await tmpFile.writeAsBytes(res.bodyBytes, flush: true);
      if (await targetFile.exists()) {
        await targetFile.delete();
      }
      final saved = await tmpFile.rename(targetPath);
      _missingMemory.remove(url);
      _memoryFiles[url] = saved;
      unawaited(_evictIfNeeded(dir));
      return saved;
    } catch (_) {
      try {
        if (await tmpFile.exists()) await tmpFile.delete();
      } catch (_) {}
      return null;
    }
  }

  Future<void> _evictIfNeeded(Directory dir) async {
    try {
      final entities = await dir.list(followLinks: false).toList();
      final files = entities
          .whereType<File>()
          .where((f) => f.path.endsWith('.img'))
          .toList();
      if (files.length <= _maxCachedFiles) return;

      final withTime = <({File file, DateTime modified})>[];
      for (final f in files) {
        try {
          withTime.add((file: f, modified: await f.lastModified()));
        } catch (_) {}
      }
      withTime.sort((a, b) => a.modified.compareTo(b.modified));
      final removeCount = withTime.length - _maxCachedFiles;
      for (int i = 0; i < removeCount; i++) {
        final target = withTime[i].file;
        try {
          await target.delete();
          _memoryFiles.removeWhere((_, f) => f.path == target.path);
        } catch (_) {}
      }
    } catch (_) {}
  }
}
