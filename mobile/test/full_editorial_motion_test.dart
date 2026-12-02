import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/nutrition_survey_screen.dart';
import 'package:mobile/screens/welcome_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/app_animations.dart';
import 'package:mobile/widgets/editorial/editorial_empty_state.dart';
import 'package:mobile/widgets/map/google_maps_pin.dart';
import 'package:mobile/widgets/map/marker_legend_sheet.dart';
import 'package:mobile/widgets/onboarding_survey_dialog.dart';
import 'package:shared_preferences/shared_preferences.dart';

ApiService _stubApi() {
  return ApiService(
    client: MockClient((req) async => http.Response('[]', 200)),
  );
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('REQ-102: Full Editorial Choreography & Micro-interactions (S1-S11)', () {
    test('S2 & S1: safeUnit chong NaN, Infinity, am, vuot bien va null', () {
      expect(safeUnit(0.45), 0.45);
      expect(safeUnit(null, fallback: 0.25), 0.25);
      expect(safeUnit(double.nan, fallback: 0.3), 0.3);
      expect(safeUnit(double.infinity, fallback: 0.5), 0.5);
      expect(safeUnit(double.negativeInfinity, fallback: 0.5), 0.5);
      expect(safeUnit(-12.0), 0.0);
      expect(safeUnit(99.0), 1.0);
      expect(safeUnit(15.0, min: 2.0, max: 10.0), 10.0);
      expect(safeUnit(-5.0, min: 2.0, max: 10.0), 2.0);
    });

    testWidgets('S8 & S10: AppMotionX va moi primitive dua duration ve zero khi disableAnimations=true', (
      WidgetTester tester,
    ) async {
      late Duration scaled;
      late bool reduced;

      await tester.pumpWidget(
        MediaQuery(
          data: const MediaQueryData(disableAnimations: true),
          child: MaterialApp(
            home: Builder(
              builder: (context) {
                scaled = context.motion(AppAnimationConfig.dialogDuration);
                reduced = context.reduceMotion;
                return const Scaffold(
                  body: Column(
                    children: [
                      FloatingIdleMotion(child: Icon(Icons.star)),
                      SmoothExpandCollapse(
                        expanded: true,
                        child: Text('Expanded content'),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),
        ),
      );

      expect(reduced, isTrue);
      expect(scaled, Duration.zero);
      expect(find.text('Expanded content'), findsOneWidget);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('Happy + S1/S2/S7: AnimatedDirectionalSwitcher doi index tang/giam/am va dispose giua chung an toan', (
      WidgetTester tester,
    ) async {
      int step = 0;
      late StateSetter setHostState;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StatefulBuilder(
              builder: (context, setState) {
                setHostState = setState;
                return Column(
                  children: [
                    AnimatedDirectionalSwitcher(
                      index: step,
                      child: Text('Step $step'),
                    ),
                    const SizedBox(key: ValueKey('pinned_footer_btn')),
                  ],
                );
              },
            ),
          ),
        ),
      );

      expect(find.text('Step 0'), findsOneWidget);
      expect(find.byKey(const ValueKey('pinned_footer_btn')), findsOneWidget);

      setHostState(() => step = 1);
      await tester.pump(const Duration(milliseconds: 60));
      setHostState(() => step = 2);
      await tester.pump(const Duration(milliseconds: 60));
      // S2: index am & trung khong crash, footer ngoai switcher khong bi nhan doi
      setHostState(() => step = -1);
      await tester.pump(const Duration(milliseconds: 40));
      expect(find.byKey(const ValueKey('pinned_footer_btn')), findsOneWidget);

      // S7: unmount ngay giua transition
      await tester.pumpWidget(const MaterialApp(home: Scaffold(body: SizedBox())));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('Happy + S1/S2: SmoothExpandCollapse & ScrollParallaxBox kẹp bien NaN/Infinity an toan', (
      WidgetTester tester,
    ) async {
      bool expanded = false;
      final scrollController = ScrollController();
      addTearDown(scrollController.dispose);
      late StateSetter setHostState;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StatefulBuilder(
              builder: (context, setState) {
                setHostState = setState;
                return ListView(
                  controller: scrollController,
                  children: [
                    ScrollParallaxBox(
                      controller: scrollController,
                      maxOffset: double.nan,
                      parallaxFactor: -3.0,
                      minScale: double.infinity,
                      child: const SizedBox(height: 120, child: Text('Hero Banner')),
                    ),
                    const ScrollParallaxBox(
                      controller: null,
                      child: Text('No Controller Safe'),
                    ),
                    SmoothExpandCollapse(
                      expanded: expanded,
                      child: const Text('Filter Body'),
                    ),
                  ],
                );
              },
            ),
          ),
        ),
      );

      expect(find.text('Filter Body'), findsNothing);
      setHostState(() => expanded = true);
      await tester.pumpAndSettle();
      expect(find.text('Filter Body'), findsOneWidget);

      await tester.drag(find.byType(ListView), const Offset(0, -140));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('Happy + S7: FavoriteBurstOverlay & AnimatedFavoriteHeart burst roi settle & dispose sach', (
      WidgetTester tester,
    ) async {
      bool fav = false;
      late StateSetter setHostState;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: StatefulBuilder(
              builder: (context, setState) {
                setHostState = setState;
                return Center(
                  child: AnimatedFavoriteHeart(
                    isFavorite: fav,
                    showBurst: true,
                    size: double.nan,
                  ),
                );
              },
            ),
          ),
        ),
      );

      setHostState(() => fav = true);
      await tester.pump(const Duration(milliseconds: 90));
      setHostState(() => fav = false);
      await tester.pump(const Duration(milliseconds: 40));
      setHostState(() => fav = true);
      await tester.pump(const Duration(milliseconds: 80));

      // Dispose giua burst
      await tester.pumpWidget(const MaterialApp(home: Scaffold(body: SizedBox())));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('Happy + S1/S8/S10: EditorialEmptyState & FloatingIdleMotion settle tuc thi trong test', (
      WidgetTester tester,
    ) async {
      int actionCount = 0;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                Expanded(
                  child: EditorialEmptyState(
                    icon: Icons.storefront_outlined,
                    title: 'Trống',
                    subtitle: 'Không có quán nào',
                    actionLabel: 'Thử lại',
                    onAction: () => actionCount++,
                  ),
                ),
                const TickerMode(
                  enabled: false,
                  child: FloatingIdleMotion(child: Text('Paused Idle')),
                ),
              ],
            ),
          ),
        ),
      );

      await tester.pumpAndSettle();
      await tester.tap(find.text('Thử lại'));
      await tester.pumpAndSettle();
      expect(actionCount, 1);

      // S1: actionLabel null khong render FilledButton
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: EditorialEmptyState(
              icon: Icons.info_outline,
              title: 'Rỗng',
              subtitle: 'Không có nút',
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byType(FilledButton), findsNothing);
    });

    testWidgets('Happy + S7/S9: showEditorialDialog, showEditorialSheet & MarkerLegendSheet dong mo muot', (
      WidgetTester tester,
    ) async {
      String? dialogResult;

      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (context) => Scaffold(
              body: Column(
                children: [
                  ElevatedButton(
                    onPressed: () async {
                      dialogResult = await showEditorialDialog<String>(
                        context: context,
                        builder: (ctx) => AlertDialog(
                          title: const Text('Dialog Editorial'),
                          actions: [
                            TextButton(
                              onPressed: () => Navigator.of(ctx).pop('ok_val'),
                              child: const Text('Confirm'),
                            ),
                          ],
                        ),
                      );
                    },
                    child: const Text('Open Dialog'),
                  ),
                  ElevatedButton(
                    onPressed: () => showMarkerLegendBottomSheet(context),
                    child: const Text('Open Legend'),
                  ),
                ],
              ),
            ),
          ),
        ),
      );

      await tester.tap(find.text('Open Dialog'));
      await tester.pumpAndSettle();
      expect(find.text('Dialog Editorial'), findsOneWidget);
      await tester.tap(find.text('Confirm'));
      await tester.pumpAndSettle();
      expect(dialogResult, 'ok_val');

      await tester.tap(find.text('Open Legend'));
      await tester.pumpAndSettle();
      expect(find.byType(EditorialSheetEntrance), findsOneWidget);
      expect(find.byType(StaggeredFadeSlide).evaluate().length <= 8, isTrue);
      await tester.tap(find.byIcon(Icons.close_rounded));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });

    testWidgets('S11: Bao toan widget count Welcome/Nutrition, Onboarding 360x640 & 60 GoogleMapsPinWidget', (
      WidgetTester tester,
    ) async {
      tester.view.physicalSize = const Size(412, 915);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });

      await tester.pumpWidget(
        const MaterialApp(home: WelcomeScreen()),
      );
      expect(find.byType(StaggeredFadeSlide), findsNWidgets(5));
      expect(find.byType(PressableScale), findsNWidgets(2));
      expect(find.byType(FloatingIdleMotion), findsOneWidget);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      tester.view.physicalSize = const Size(360, 640);

      await tester.pumpWidget(
        MaterialApp(home: NutritionSurveyScreen(api: _stubApi())),
      );
      expect(find.byType(StaggeredFadeSlide), findsNWidgets(2));
      expect(find.byType(PressableScale), findsOneWidget);
      expect(find.byType(FloatingIdleMotion), findsOneWidget);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(
        MaterialApp(
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: const TextScaler.linear(1.3),
            ),
            child: child!,
          ),
          home: Scaffold(
            body: OnboardingSurveyDialog(
              api: _stubApi(),
              userId: 1,
              initialProfile: UserProfile(id: 1, userId: 1),
              onCompleted: () {},
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byType(AnimatedProgressBar), findsOneWidget);
      expect(find.byKey(const ValueKey('onboarding_save_btn')), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Wrap(
              children: List.generate(
                60,
                (i) => GoogleMapsPinWidget(
                  pinColor: const Color(0xFF111111),
                  isSelected: i == 0,
                  isSponsor: i % 5 == 0,
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });
  });
}
