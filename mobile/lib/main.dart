import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'app.dart';
import 'services/background_notification_sync.dart';
import 'services/preference_tracker.dart';
import 'services/system_notification_service.dart';
import 'widgets/search_history_block.dart';

// Tái xuất (re-export) toàn bộ module để đảm bảo tương thích ngược 100%
export 'app.dart';
export 'l10n/app_language.dart';
export 'l10n/app_strings.dart';
export 'painters/golden_moon.dart';
export 'painters/spark_painter.dart';
export 'painters/weather_painters.dart';
export 'painters/app_illustrations.dart';
export 'screens/account_screen.dart';
export 'screens/explore_screen.dart';
export 'screens/favourites_screen.dart';
export 'screens/home_screen.dart';
export 'screens/map_screen.dart';
export 'screens/nutrition_survey_screen.dart';
export 'screens/restaurant_detail_screen.dart';
export 'screens/welcome_screen.dart';
export 'services/preference_tracker.dart';
export 'shell/main_shell.dart';
export 'theme/app_colors.dart';
export 'utils/helpers.dart';
export 'widgets/auth_form_modal.dart';
export 'widgets/onboarding_survey_dialog.dart';
export 'widgets/restaurant_menu_widget.dart';

/// Điểm vào ứng dụng PTC1 Mobile.
///
/// Khởi tạo binding Flutter, bật chế độ toàn màn hình `immersiveSticky` (ẩn thanh giờ/pin
/// mặc định trên Android, chỉ hiện tạm khi vuốt từ mép màn hình xuống rồi tự ẩn lại),
/// giới hạn bộ nhớ cache ảnh và nạp dữ liệu tuỳ chọn/lịch sử tìm kiếm cục bộ trước khi chạy app.
void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Ẩn thanh trạng thái (giờ/pin) mặc định trên Android; vuốt từ mép trên xuống sẽ hiện tạm rồi tự ẩn lại
  await SystemChrome.setEnabledSystemUIMode(SystemUiMode.immersiveSticky);
  // Giới hạn cache ảnh 35 MB / 80 ảnh (thay vì 150 MB) để tránh phình VRAM/texture trên máy ảo RAM thấp (REQ-140)
  PaintingBinding.instance.imageCache.maximumSize = 80;
  PaintingBinding.instance.imageCache.maximumSizeBytes = 35 << 20;
  await PreferenceTracker.instance.init();
  await SearchHistoryManager.init();
  await SystemNotificationService.instance.initialize(
    onTap: Ptc1App.handleSystemNotificationTap,
  );
  await BackgroundNotificationSync.registerWorkerIfSupported();
  runApp(const Ptc1App());
}
