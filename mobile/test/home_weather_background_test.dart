import 'dart:ui' show PictureRecorder;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/painters/weather_card_painters.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/services/api_service.dart';

class _StubHomeApiService extends ApiService {
  _StubHomeApiService() : super(client: MockClient((_) async => http.Response('[]', 200)));

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async => [];

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async =>
      [];

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async => CurrentWeather(
        temperature: 26.0,
        condition: 'Clear',
        description: 'Trời nắng nhẹ',
        latitude: 21.0285,
        longitude: 105.8542,
      );

  Future<ContextualRecommendation> getContextualRecommendation({
    double? lat,
    double? lon,
    int? userId,
    int limit = 15,
  }) async =>
      ContextualRecommendation(
        context: RecommendationContext(
          mealPeriod: 'lunch',
          mealTimeRange: '11:00 - 14:00',
          weatherDesc: 'Trời nắng nhẹ',
          targetCaloriesDisplay: '650 kcal',
          disclaimer: '',
        ),
        recommendedRestaurants: const [],
      );
}

void main() {
  setUp(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  group('resolveWeatherCardType (S1/S2)', () {
    test('Ánh xạ đúng 4 loại thời tiết và fallback an toàn cho null/rỗng/chuỗi lạ', () {
      expect(resolveWeatherCardType('Clear'), WeatherCardType.sunny);
      expect(resolveWeatherCardType('Sunny'), WeatherCardType.sunny);
      expect(resolveWeatherCardType('Light Rain'), WeatherCardType.rain);
      expect(resolveWeatherCardType('Mưa rào'), WeatherCardType.rain);
      expect(resolveWeatherCardType('Thunderstorm'), WeatherCardType.storm);
      expect(resolveWeatherCardType('Dông bão'), WeatherCardType.storm);
      expect(resolveWeatherCardType('Overcast Clouds'), WeatherCardType.cloudy);
      expect(resolveWeatherCardType(null), WeatherCardType.cloudy);
      expect(resolveWeatherCardType('   '), WeatherCardType.cloudy);
      expect(resolveWeatherCardType('unknown_condition_xyz'), WeatherCardType.cloudy);
    });
  });

  group('AnimatedWeatherBackground (S1/S2/S3)', () {
    testWidgets('Render 4 loại thời tiết và Size.zero không lỗi, pumpAndSettle kết thúc ngay',
        (tester) async {
      for (final type in WeatherCardType.values) {
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: Column(
                children: [
                  SizedBox(
                    width: 320,
                    height: 90,
                    child: AnimatedWeatherBackground(type: type),
                  ),
                  SizedBox(
                    width: 0,
                    height: 0,
                    child: AnimatedWeatherBackground(type: type),
                  ),
                ],
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.byType(AnimatedWeatherBackground), findsNWidgets(2));
      }
    });

    testWidgets('Tap-to-cycle trên HomeScreen xoay vòng 5 bước & tap nhanh 10 lần không trùng key',
        (tester) async {
      final api = _StubHomeApiService();
      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pumpAndSettle();

      final cardFinder = find.byKey(const ValueKey('home_editorial_weather_card'));
      expect(cardFinder, findsOneWidget);
      expect(find.byKey(const ValueKey('home_weather_preview_tag')), findsNothing);

      // Bước 1..4: Mưa -> Nắng -> Mây -> Dông
      for (int i = 0; i < 4; i++) {
        await tester.tap(cardFinder);
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('home_weather_preview_tag')), findsOneWidget);
      }

      // Bước 5: quay lại Thực tế
      await tester.tap(cardFinder);
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('home_weather_preview_tag')), findsNothing);

      // Tap nhanh 10 lần liên tiếp không lỗi trùng key AnimatedSwitcher
      for (int i = 0; i < 10; i++) {
        await tester.tap(cardFinder);
        await tester.pump(const Duration(milliseconds: 30));
      }
      await tester.pumpAndSettle();
    });

    test('Các CustomPainter vẽ an toàn ở các mốc biên t=0, giữa chớp sét, t=0.999999 và Size.zero (S1/S2)', () {
      const testSizes = [Size.zero, Size(1, 1), Size(340, 120)];
      const testTs = [0.0, 0.09, 0.35, 0.45, 0.79, 0.999999];

      for (final t in testTs) {
        final anim = AlwaysStoppedAnimation<double>(t);
        final painters = <CustomPainter>[
          WeatherRainCardPainter(animation: anim),
          WeatherStormCardPainter(animation: anim),
          WeatherSunnyCardPainter(animation: anim),
          WeatherCloudyCardPainter(animation: anim),
        ];

        for (final size in testSizes) {
          for (final painter in painters) {
            final recorder = PictureRecorder();
            final canvas = Canvas(recorder);
            painter.paint(canvas, size);
            recorder.endRecording();
          }
        }
      }
    });

    testWidgets('Chạy animate: true ở 60fps rồi dispose không rò rỉ Ticker (S3)', (tester) async {
      for (final type in WeatherCardType.values) {
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: SizedBox(
                width: 320,
                height: 110,
                child: AnimatedWeatherBackground(type: type, animate: true),
              ),
            ),
          ),
        );
        for (int i = 0; i < 5; i++) {
          await tester.pump(const Duration(milliseconds: 16));
        }
      }
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    });

    test('WeatherShaderManager fallback an toàn khi forceFallback hoặc status=failed (S4)', () async {
      WeatherShaderManager.resetForTesting();
      expect(WeatherShaderManager.status, WeatherShaderStatus.idle);
      expect(await WeatherShaderManager.load(forceFallback: true), isNull);

      WeatherShaderManager.resetForTesting(status: WeatherShaderStatus.failed);
      expect(await WeatherShaderManager.load(), isNull);
      expect(WeatherShaderManager.cachedProgram, isNull);

      WeatherShaderManager.resetForTesting();
    });

    test('4 Painter hoạt động an toàn ở cả chế độ Hybrid và Fallback, kể cả t ngoài [0, 1] và size lớn/nhỏ (S2/S4)', () {
      const testSizes = [Size.zero, Size(1, 1), Size(340, 120), Size(1000, 300)];
      const testTs = [-0.25, 0.0, 0.09, 0.35, 0.45, 0.79, 0.999999, 1.35];

      for (final hasShader in [false, true]) {
        for (final t in testTs) {
          final anim = AlwaysStoppedAnimation<double>(t);
          final painters = <CustomPainter>[
            WeatherRainCardPainter(animation: anim, hasAtmosphereShader: hasShader),
            WeatherStormCardPainter(animation: anim, hasAtmosphereShader: hasShader),
            WeatherSunnyCardPainter(animation: anim, hasAtmosphereShader: hasShader),
            WeatherCloudyCardPainter(animation: anim, hasAtmosphereShader: hasShader),
          ];

          for (final size in testSizes) {
            for (final painter in painters) {
              final recorder = PictureRecorder();
              final canvas = Canvas(recorder);
              painter.paint(canvas, size);
              recorder.endRecording();
            }
          }
        }
      }

      for (final type in WeatherCardType.values) {
        expect(weatherCardGradientColors(type).length, 3);
      }
    });

    testWidgets('Chuyển đổi enableShader và animate không gây lỗi hay rò rỉ tài nguyên (S3/S4)', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: SizedBox(
              width: 320,
              height: 110,
              child: AnimatedWeatherBackground(
                type: WeatherCardType.sunny,
                animate: true,
                enableShader: false,
              ),
            ),
          ),
        ),
      );
      await tester.pump(const Duration(milliseconds: 16));

      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: SizedBox(
              width: 320,
              height: 110,
              child: AnimatedWeatherBackground(
                type: WeatherCardType.storm,
                animate: false,
                enableShader: true,
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byType(AnimatedWeatherBackground), findsOneWidget);
    });
  });
}
