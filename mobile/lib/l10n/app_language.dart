import 'package:flutter/material.dart';
import 'app_strings.dart';

/// Quản lý trạng thái ngôn ngữ toàn ứng dụng bằng cơ chế Reactive ChangeNotifier thuần Flutter.
class AppLanguage extends ChangeNotifier {
  AppLanguage._();

  /// Singleton toàn cục duy nhất
  static final AppLanguage instance = AppLanguage._();

  static const Locale _fixedLocale = Locale('vi');

  /// Mã locale hiện tại (cố định duy nhất 'vi' theo REQ-070)
  Locale get locale => _fixedLocale;

  /// Luôn là Tiếng Việt
  bool get isVietnamese => true;

  /// Đã loại bỏ hỗ trợ English
  bool get isEnglish => false;

  /// Nhãn hiển thị ngôn ngữ hiện tại
  String get currentLanguageLabel => 'Tiếng Việt';

  /// Cố định Tiếng Việt, không cho phép đổi sang ngôn ngữ khác
  void setLocale(Locale newLocale) {
    // REQ-070: Loại bỏ chuyển đổi ngôn ngữ, app luôn chạy Tiếng Việt
  }

  /// Không thao tác
  void toggleLanguage() {}
}

/// Hàm tiện ích toàn cục tra cứu văn bản đa ngôn ngữ siêu ngắn gọn
String tr(String key) => AppStrings.get(AppLanguage.instance.locale.languageCode, key);

/// Tra cứu chuỗi đa ngôn ngữ có chèn tham số dạng `{name}`
String trArgs(String key, Map<String, Object> args) {
  var value = tr(key);
  args.forEach((k, v) {
    value = value.replaceAll('{$k}', '$v');
  });
  return value;
}
