import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'l10n/app_language.dart';
import 'constants/app_constants.dart';

import 'screens/notification_screen.dart';
import 'screens/nutrition_survey_screen.dart';
import 'screens/restaurant_detail_screen.dart';
import 'screens/welcome_screen.dart';
import 'services/api_service.dart';
import 'shell/main_shell.dart';
import 'theme/app_colors.dart';
import 'theme/app_typography.dart';
import 'widgets/app_animations.dart';

class AppScrollBehavior extends MaterialScrollBehavior {
  const AppScrollBehavior();

  @override
  Set<PointerDeviceKind> get dragDevices => const {
        PointerDeviceKind.touch,
        PointerDeviceKind.stylus,
        PointerDeviceKind.trackpad,
      };
}

class Ptc1App extends StatelessWidget {
  final ApiService? apiService;

  static final GlobalKey<NavigatorState> navigatorKey = GlobalKey<NavigatorState>();
  static ApiService? _activeApiService;

  const Ptc1App({
    super.key,
    this.apiService,
  });

  /// Điều hướng tới màn hình Thông báo khi người dùng bấm thông báo hệ thống ngoài app.
  static void handleSystemNotificationTap(Map<String, dynamic> payload) {
    final nav = navigatorKey.currentState;
    if (nav == null) return;
    final route = payload['route'] as String?;
    if (route == null || route == 'notifications') {
      nav.push(
        AppPageRoutes.fadeSlide(
          NotificationScreen(api: _activeApiService ?? ApiService()),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final effectiveApiService = apiService ?? ApiService();
    _activeApiService = effectiveApiService;

    return ListenableBuilder(
      listenable: AppLanguage.instance,
      builder: (context, _) {
        return MaterialApp(
          navigatorKey: navigatorKey,
          title: '${AppConstants.brandName} Spatial Food',
          debugShowCheckedModeBanner: false,
          locale: AppLanguage.instance.locale,
          scrollBehavior: const AppScrollBehavior(),
          builder: (context, child) {
            final mq = MediaQuery.of(context);
            final insets = mq.viewInsets;
            final clampedInsets = EdgeInsets.only(
              left: insets.left < 0 ? 0.0 : insets.left,
              top: insets.top < 0 ? 0.0 : insets.top,
              right: insets.right < 0 ? 0.0 : insets.right,
              bottom: insets.bottom < 0 ? 0.0 : insets.bottom,
            );
            return MediaQuery(
              data: mq.copyWith(
                viewInsets: clampedInsets,
                textScaler: mq.textScaler.clamp(minScaleFactor: 1.0, maxScaleFactor: 1.30),
              ),
              child: child ?? const SizedBox.shrink(),
            );
          },
          theme: ThemeData(
            useMaterial3: true,
            scaffoldBackgroundColor: kScaffoldBg,
            colorScheme: ColorScheme.fromSeed(
              seedColor: kPrimaryGreen,
              primary: kPrimaryGreen,
              surface: Colors.white,
            ),
            fontFamily: kAppFontFamily,
            textTheme: buildAppTextTheme(),
            appBarTheme: const AppBarTheme(
              centerTitle: false,
              elevation: 0,
              backgroundColor: Colors.white,
              surfaceTintColor: Colors.transparent,
              foregroundColor: kTextDark,
              titleTextStyle: TextStyle(
                fontFamily: kAppFontFamily,
                color: kTextDark,
                fontSize: kFontTitle,
                fontWeight: FontWeight.w700,
                letterSpacing: 0,
              ),
              iconTheme: IconThemeData(color: kTextDark),
            ),
            filledButtonTheme: FilledButtonThemeData(
              style: FilledButton.styleFrom(
                backgroundColor: kBtnPrimaryBg,
                foregroundColor: kBtnPrimaryFg,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                textStyle: const TextStyle(
                  fontFamily: kAppFontFamily,
                  fontSize: kFontBody,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
            outlinedButtonTheme: OutlinedButtonThemeData(
              style: OutlinedButton.styleFrom(
                foregroundColor: kBtnPrimaryBg,
                side: const BorderSide(color: kBtnPrimaryBg),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                textStyle: const TextStyle(
                  fontFamily: kAppFontFamily,
                  fontSize: kFontBody,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
            inputDecorationTheme: InputDecorationTheme(
              filled: true,
              fillColor: Colors.white,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(12),
                borderSide: const BorderSide(color: kBorderColor),
              ),
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(12),
                borderSide: const BorderSide(color: kBorderColor),
              ),
              focusedBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(12),
                borderSide: const BorderSide(color: kPrimaryGreen, width: 1.8),
              ),
              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
            ),
          ),
          initialRoute: '/',
          onGenerateRoute: (settings) {
            final uri = Uri.parse(settings.name ?? '/');
            switch (uri.path) {
              case '/welcome':
                return AppPageRoutes.fadeSlide(const WelcomeScreen());
              case '/survey':
                return AppPageRoutes.fadeSlide(
                  NutritionSurveyScreen(api: effectiveApiService),
                );
              case '/detail':
                return AppPageRoutes.fadeSlide(
                  RestaurantDetailScreen(api: effectiveApiService),
                );
              case '/home':
                return AppPageRoutes.fadeSlide(
                  MainShell(apiService: effectiveApiService, initialIndex: 0),
                );
              case '/explore':
                return AppPageRoutes.fadeSlide(
                  MainShell(apiService: effectiveApiService, initialIndex: 1),
                );
              case '/map':
                return AppPageRoutes.fadeSlide(
                  MainShell(apiService: effectiveApiService, initialIndex: 2),
                );
              case '/favourites':
                return AppPageRoutes.fadeSlide(
                  MainShell(apiService: effectiveApiService, initialIndex: 3),
                );
              case '/account':
                return AppPageRoutes.fadeSlide(
                  MainShell(apiService: effectiveApiService, initialIndex: 4),
                );
              case '/notifications':
                return AppPageRoutes.fadeSlide(
                  NotificationScreen(api: effectiveApiService),
                );
              default:
                return AppPageRoutes.fadeSlide(
                  MainShell(apiService: effectiveApiService, initialIndex: 0),
                );
            }
          },
        );
      },
    );
  }
}
