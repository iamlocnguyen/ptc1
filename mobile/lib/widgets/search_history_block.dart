import 'package:flutter/material.dart';
import '../theme/app_typography.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../l10n/app_language.dart';
import '../utils/display_format.dart';
import 'app_animations.dart';

class SearchHistoryManager {
  static const String _legacyStorageKey = 'search_history';
  static const String _storageKeyPrefix = 'search_history_v1';
  static int? _currentUserId;
  static List<String> history = [];
  static SharedPreferences? _customPrefs;

  static String get _storageKey => '${_storageKeyPrefix}_${_currentUserId ?? 'guest'}';

  static Future<void> switchUser(int? userId) async {
    if (_currentUserId == userId) return;
    _currentUserId = userId;
    history = [];
    await init();
  }

  static void setMockPrefs(SharedPreferences prefs) {
    _customPrefs = prefs;
  }

  static bool get _shouldSkipPrefs {
    if (_customPrefs != null) return false;
    try {
      final binding = WidgetsBinding.instance;
      return binding.runtimeType.toString().contains('Test');
    } catch (_) {
      return false;
    }
  }

  static Future<SharedPreferences?> _getPrefs() async {
    if (_customPrefs != null) return _customPrefs;
    if (_shouldSkipPrefs) return null;
    try {
      return await SharedPreferences.getInstance();
    } catch (_) {
      return null;
    }
  }

  /// Nạp lịch sử tìm kiếm thực tế đã lưu từ SharedPreferences
  static Future<void> init([SharedPreferences? customPrefs]) async {
    if (customPrefs != null) _customPrefs = customPrefs;
    if (_shouldSkipPrefs) return;
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        var saved = prefs.getStringList(_storageKey);
        if (saved == null && _currentUserId == null) {
          saved = prefs.getStringList(_legacyStorageKey);
        }
        history = saved != null ? List<String>.from(saved) : [];
      }
    } catch (_) {}
  }

  static const int maxHistoryQueryLength = 60;
  static final RegExp _hasLetterOrDigitRegex = RegExp(r'[\p{L}\p{N}]', unicode: true);

  static void add(String query) {
    final trimmed = query.trim();
    if (trimmed.isEmpty) return;
    if (trimmed.length > maxHistoryQueryLength) return;
    if (!_hasLetterOrDigitRegex.hasMatch(trimmed)) return;
    history.remove(trimmed);
    history.insert(0, trimmed);
    if (history.length > 10) {
      history.removeLast();
    }
    _save();
  }

  static void remove(String query) {
    history.remove(query);
    _save();
  }

  static void clear() {
    history.clear();
    _save();
  }

  static Future<void> _save() async {
    try {
      final prefs = await _getPrefs();
      if (prefs != null) {
        await prefs.setStringList(_storageKey, history);
      }
    } catch (_) {}
  }
}

class SearchHistoryBlock extends StatelessWidget {
  final ValueChanged<String> onSelectQuery;
  final VoidCallback onClear;

  const SearchHistoryBlock({
    super.key,
    required this.onSelectQuery,
    required this.onClear,
  });

  @override
  Widget build(BuildContext context) {
    if (SearchHistoryManager.history.isEmpty) {
      return const SizedBox.shrink();
    }
    return EditorialSheetEntrance(
      child: Container(
        margin: const EdgeInsets.only(top: 8),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: const Color(0xFFE2EBE9)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.08),
              blurRadius: 10,
              offset: const Offset(0, 3),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    const Icon(Icons.history_rounded, size: 16, color: Color(0xFF64748B)),
                    const SizedBox(width: 6),
                    Text(
                      tr('search_history'),
                      style: appFont(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: const Color(0xFF1E293B),
                      ),
                    ),
                  ],
                ),
                InkWell(
                  onTap: onClear,
                  borderRadius: BorderRadius.circular(4),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
                    child: Text(
                      tr('clear_history'),
                      style: appFont(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: const Color(0xFFEF4444),
                      ),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: SearchHistoryManager.history.map((query) {
                final displayLabel = DisplayFormat.searchTagLabel(query);
                return PressableScale(
                  scale: 0.95,
                  child: InkWell(
                    onTap: () => onSelectQuery(displayLabel),
                    borderRadius: BorderRadius.circular(18),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                      decoration: BoxDecoration(
                        color: const Color(0xFFF1F5F9),
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(color: const Color(0xFFE2E8F0)),
                      ),
                      child: Text(
                        displayLabel,
                        style: appFont(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: const Color(0xFF334155),
                        ),
                      ),
                    ),
                  ),
                );
              }).toList(),
            ),
          ],
        ),
      ),
    );
  }
}
