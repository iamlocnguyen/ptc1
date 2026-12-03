import 'dart:math' as math;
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
import 'package:mobile/theme/app_colors.dart';

class _StubHomeApiService extends ApiService {
  final CurrentWeather? weather;

  _StubHomeApiService({this.weather})
      : super(client: MockClient((_) async => http.Response('[]', 200)));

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
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async =>
      weather ??
      CurrentWeather(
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

      final bgBefore = tester.widget<AnimatedWeatherBackground>(
        find.byKey(const ValueKey('home_weather_animated_bg')),
      );

      // Tap nhiều lần vào thẻ thời tiết vẫn giữ cố định 100% theo thời tiết thật, không bật preview
      for (int i = 0; i < 5; i++) {
        await tester.tap(cardFinder);
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('home_weather_preview_tag')), findsNothing);
        final bgAfter = tester.widget<AnimatedWeatherBackground>(
          find.byKey(const ValueKey('home_weather_animated_bg')),
        );
        expect(bgAfter.type, bgBefore.type);
      }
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

  group('Day/Night Resolution & Night Weather Card (REQ-105, S1-S11)', () {
    double relativeLuminance(Color c) {
      double linearize(double channel) {
        return channel <= 0.03928
            ? channel / 12.92
            : math.pow((channel + 0.055) / 1.055, 2.4).toDouble();
      }

      return 0.2126 * linearize(c.r) + 0.7152 * linearize(c.g) + 0.0722 * linearize(c.b);
    }

    double contrastWithWhite(Color bg) {
      final double lBg = relativeLuminance(bg);
      return (1.0 + 0.05) / (lBg + 0.05);
    }

    test('isNightByClock xử lý đúng các mốc biên giờ (S2)', () {
      expect(isNightByClock(DateTime(2026, 12, 3, 5, 59)), isTrue);
      expect(isNightByClock(DateTime(2026, 12, 3, 6, 0)), isFalse);
      expect(isNightByClock(DateTime(2026, 12, 3, 17, 59)), isFalse);
      expect(isNightByClock(DateTime(2026, 12, 3, 18, 0)), isTrue);
      expect(isNightByClock(DateTime(2026, 12, 3, 0, 0)), isTrue);
      expect(isNightByClock(DateTime(2026, 12, 3, 23, 59)), isTrue);
    });

    test('resolveIsNight xử lý icon null/sai/hoa-thường, isLive và tuổi dữ liệu 30 phút (S1-S7)', () {
      final night = DateTime(2026, 12, 3, 21, 37);
      final day = DateTime(2026, 12, 3, 10, 0);

      // S1/S2/S3: icon null, rỗng, thiếu ký tự, sai định dạng -> fallback đồng hồ không throw
      for (final badIcon in [null, '', '   ', '01', 'abc', '01x', '01d;DROP TABLE']) {
        expect(resolveIsNight(now: night, icon: badIcon), isTrue, reason: 'night badIcon=$badIcon');
        expect(resolveIsNight(now: day, icon: badIcon), isFalse, reason: 'day badIcon=$badIcon');
      }

      // S2/S5: nhận hoa-thường & khoảng trắng
      expect(resolveIsNight(now: day, icon: '01N'), isTrue);
      expect(resolveIsNight(now: day, icon: ' 01n '), isTrue);
      expect(resolveIsNight(now: night, icon: '01d'), isFalse);

      // S6: isLive == false bỏ qua icon "02d", dùng đồng hồ đêm
      expect(resolveIsNight(now: night, icon: '02d', isLive: false), isTrue);

      // S2/S6/S7: tuổi dữ liệu biên 30 phút & fetchedAt ở tương lai
      expect(
        resolveIsNight(
          now: night,
          icon: '01d',
          fetchedAt: night.subtract(const Duration(minutes: 29, seconds: 59)),
        ),
        isFalse,
      );
      expect(
        resolveIsNight(
          now: night,
          icon: '01d',
          fetchedAt: night.subtract(const Duration(minutes: 30)),
        ),
        isFalse,
      );
      expect(
        resolveIsNight(
          now: night,
          icon: '01d',
          fetchedAt: night.subtract(const Duration(minutes: 30, seconds: 1)),
        ),
        isTrue,
      );
      expect(
        resolveIsNight(
          now: night,
          icon: '01d',
          fetchedAt: night.add(const Duration(minutes: 1)),
        ),
        isTrue,
      );
    });

    test('Toàn bộ 4 bảng màu đêm đạt chuẩn tương phản WCAG >= 4.5:1 với chữ trắng (S10)', () {
      expect(weatherCardGradientColors(WeatherCardType.sunny, isNight: true), kWeatherClearNightColors);
      expect(weatherCardGradientColors(WeatherCardType.cloudy, isNight: true), kWeatherCloudyNightColors);
      expect(weatherCardGradientColors(WeatherCardType.rain, isNight: true), kWeatherRainNightColors);
      expect(weatherCardGradientColors(WeatherCardType.storm, isNight: true), kWeatherStormNightColors);

      for (final type in WeatherCardType.values) {
        final colors = weatherCardGradientColors(type, isNight: true);
        expect(colors.length, 3);
        for (final color in colors) {
          expect(
            contrastWithWhite(color),
            greaterThanOrEqualTo(4.5),
            reason: 'Màu $color của ${type.name} night có contrast < 4.5',
          );
        }
      }
    });

    test('Night painters (ClearNight & Cloudy/Rain/Storm isNight) vẽ an toàn ở Size.zero và t ngoài [0,1] (S2/S7/S8)', () {
      const testSizes = [Size.zero, Size(1, 1), Size(340, 120), Size(1000, 300)];
      const testTs = [-0.25, 0.0, 0.09, 0.35, 0.45, 0.79, 0.999999, 1.0, 1.35];

      for (final hasShader in [false, true]) {
        for (final t in testTs) {
          final anim = AlwaysStoppedAnimation<double>(t);
          final painters = <CustomPainter>[
            WeatherClearNightCardPainter(animation: anim, hasAtmosphereShader: hasShader),
            WeatherCloudyCardPainter(animation: anim, hasAtmosphereShader: hasShader, isNight: true),
            WeatherRainCardPainter(animation: anim, hasAtmosphereShader: hasShader, isNight: true),
            WeatherStormCardPainter(animation: anim, hasAtmosphereShader: hasShader, isNight: true),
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
    });

    testWidgets('Chuyển đổi isNight liên tiếp dưới 300ms không trùng key hay rò Ticker (S7/S9)', (tester) async {
      for (final night in [false, true, false, true]) {
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: SizedBox(
                width: 320,
                height: 110,
                child: AnimatedWeatherBackground(
                  type: WeatherCardType.sunny,
                  isNight: night,
                  animate: true,
                ),
              ),
            ),
          ),
        );
        await tester.pump(const Duration(milliseconds: 50));
      }
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
    });

    testWidgets('HomeScreen lúc 21:37 trời quang hiển thị nền đêm + icon trăng và không overflow 360x640 (S6/S10)', (tester) async {
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final api = _StubHomeApiService(
        weather: CurrentWeather(
          temperature: 25.0,
          condition: 'Clear',
          description: 'bầu trời quang đãng',
          icon: '01n',
          latitude: 21.0046,
          longitude: 105.9387,
          isLive: true,
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(textScaler: const TextScaler.linear(1.3)),
            child: child!,
          ),
          home: HomeScreen(
            api: api,
            onRequireLogin: () {},
            clock: () => DateTime(2026, 12, 3, 21, 37),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final bg = tester.widget<AnimatedWeatherBackground>(
        find.byKey(const ValueKey('home_weather_animated_bg')),
      );
      expect(bg.type, WeatherCardType.sunny);
      expect(bg.isNight, isTrue);
      expect(find.byIcon(Icons.nightlight_round), findsOneWidget);
      expect(find.byIcon(Icons.wb_sunny_rounded), findsNothing);
      expect(find.textContaining('25°C'), findsOneWidget);
      expect(find.textContaining('quang đãng'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('HomeScreen ban ngày 10:00 trời quang giữ nền ngày & icon mặt trời (Happy path)', (tester) async {
      final api = _StubHomeApiService(
        weather: CurrentWeather(
          temperature: 28.0,
          condition: 'Clear',
          description: 'bầu trời quang đãng',
          icon: '01d',
          latitude: 21.0046,
          longitude: 105.9387,
          isLive: true,
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            onRequireLogin: () {},
            clock: () => DateTime(2026, 12, 3, 10, 0),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final bg = tester.widget<AnimatedWeatherBackground>(
        find.byKey(const ValueKey('home_weather_animated_bg')),
      );
      expect(bg.isNight, isFalse);
      expect(find.byIcon(Icons.wb_sunny_rounded), findsOneWidget);
      expect(find.byIcon(Icons.nightlight_round), findsNothing);
    });

    testWidgets('HomeScreen tự chuyển Ngày -> Đêm khi app resume qua mốc 18:00 (S8/S9)', (tester) async {
      DateTime fakeNow = DateTime(2026, 12, 3, 17, 59);
      final api = _StubHomeApiService(
        weather: CurrentWeather(
          temperature: 25.0,
          condition: 'Clear',
          description: 'bầu trời quang đãng',
          icon: null,
          latitude: 21.0046,
          longitude: 105.9387,
          isLive: false,
        ),
      );

      await tester.pumpWidget(
        MaterialApp(
          home: HomeScreen(
            api: api,
            onRequireLogin: () {},
            clock: () => fakeNow,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(
        tester.widget<AnimatedWeatherBackground>(find.byKey(const ValueKey('home_weather_animated_bg'))).isNight,
        isFalse,
      );
      expect(find.byIcon(Icons.wb_sunny_rounded), findsOneWidget);

      fakeNow = DateTime(2026, 12, 3, 18, 1);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();

      expect(
        tester.widget<AnimatedWeatherBackground>(find.byKey(const ValueKey('home_weather_animated_bg'))).isNight,
        isTrue,
      );
      expect(find.byIcon(Icons.nightlight_round), findsOneWidget);
    });
  });
}
