import 'package:flutter/material.dart';
import 'app.dart';
import 'services/preference_tracker.dart';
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

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  PaintingBinding.instance.imageCache.maximumSize = 200;
  PaintingBinding.instance.imageCache.maximumSizeBytes = 150 << 20;
  await PreferenceTracker.instance.init();
  await SearchHistoryManager.init();
  runApp(const Ptc1App());
}
