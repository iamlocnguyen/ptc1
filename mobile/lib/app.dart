import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'l10n/app_language.dart';
import 'constants/app_constants.dart';

import 'screens/nutrition_survey_screen.dart';
import 'screens/restaurant_detail_screen.dart';
import 'screens/welcome_screen.dart';
import 'services/api_service.dart';
import 'shell/main_shell.dart';
import 'theme/app_colors.dart';
import 'theme/app_typography.dart';

class Ptc1App extends StatelessWidget {
  final ApiService? apiService;

  const Ptc1App({
    super.key,
    this.apiService,
  });

  @override
  Widget build(BuildContext context) {
    final effectiveApiService = apiService ?? ApiService();

    return ListenableBuilder(
      listenable: AppLanguage.instance,
      builder: (context, _) {
        return MaterialApp(
          title: '${AppConstants.brandName} Spatial Food',
          debugShowCheckedModeBanner: false,
          locale: AppLanguage.instance.locale,
          scrollBehavior: const MaterialScrollBehavior().copyWith(
            dragDevices: {
              PointerDeviceKind.mouse,
              PointerDeviceKind.touch,
              PointerDeviceKind.stylus,
              PointerDeviceKind.trackpad,
            },
          ),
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
                return MaterialPageRoute(builder: (_) => const WelcomeScreen());
              case '/survey':
                return MaterialPageRoute(
                  builder: (_) => NutritionSurveyScreen(api: effectiveApiService),
                );
              case '/detail':
                return MaterialPageRoute(
                  builder: (_) => RestaurantDetailScreen(api: effectiveApiService),
                );
              case '/home':
                return MaterialPageRoute(
                  builder: (_) => MainShell(apiService: effectiveApiService, initialIndex: 0),
                );
              case '/explore':
                return MaterialPageRoute(
                  builder: (_) => MainShell(apiService: effectiveApiService, initialIndex: 1),
                );
              case '/map':
                return MaterialPageRoute(
                  builder: (_) => MainShell(apiService: effectiveApiService, initialIndex: 2),
                );
              case '/favourites':
                return MaterialPageRoute(
                  builder: (_) => MainShell(apiService: effectiveApiService, initialIndex: 3),
                );
              case '/account':
                return MaterialPageRoute(
                  builder: (_) => MainShell(apiService: effectiveApiService, initialIndex: 4),
                );
              default:
                return MaterialPageRoute(
                  builder: (_) => MainShell(apiService: effectiveApiService, initialIndex: 0),
                );
            }
          },
        );
      },
    );
  }
}
