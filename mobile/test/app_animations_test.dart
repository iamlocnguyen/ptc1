import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/widgets/app_animations.dart';

void main() {
  group('REQ-043: App Animations & Micro-interactions Test Suite', () {
    testWidgets(
      'Happy Path 1: StaggeredFadeSlide renders child and settles cleanly with pumpAndSettle',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          const MaterialApp(
            home: Scaffold(
              body: Column(
                children: [
                  StaggeredFadeSlide(
                    index: 0,
                    child: Text('Item 0'),
                  ),
                  StaggeredFadeSlide(
                    index: 2,
                    child: Text('Item 2'),
                  ),
                ],
              ),
            ),
          ),
        );

        expect(find.text('Item 0'), findsOneWidget);
        expect(find.text('Item 2'), findsOneWidget);

        await tester.pumpAndSettle();
        expect(find.text('Item 0'), findsOneWidget);
        expect(find.text('Item 2'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Happy Path 2: PressableScale shrinks to target scale on pointer down and restores to 1.0 on release while preserving InkWell onTap',
      (WidgetTester tester) async {
        int tapCount = 0;

        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: Center(
                child: PressableScale(
                  scale: 0.95,
                  child: Material(
                    child: InkWell(
                      key: const ValueKey('inner_inkwell'),
                      onTap: () => tapCount++,
                      child: const SizedBox(
                        width: 120,
                        height: 60,
                        child: Center(child: Text('Press Me')),
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        );

        double currentPressableScale() {
          final t = tester.widget<Transform>(
            find.descendant(
              of: find.byType(PressableScale),
              matching: find.byType(Transform),
            ),
          );
          expect(t.transformHitTests, isFalse);
          return t.transform.storage[0];
        }

        expect(currentPressableScale(), closeTo(1.0, 0.001));

        // Bắt đầu nhấn giữ
        final center = tester.getCenter(find.byKey(const ValueKey('inner_inkwell')));
        final gesture = await tester.startGesture(center);
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 140));

        expect(currentPressableScale(), closeTo(0.95, 0.01));

        // Nhả tay -> phục hồi scale 1.0 và kích hoạt onTap của InkWell bên trong
        await gesture.up();
        await tester.pumpAndSettle();

        expect(currentPressableScale(), closeTo(1.0, 0.001));
        expect(tapCount, equals(1));
      },
    );

    testWidgets(
      'Happy Path 3: AnimatedFavoriteHeart switches icon/color and triggers elastic pop on toggle',
      (WidgetTester tester) async {
        bool isSaved = false;

        await tester.pumpWidget(
          MaterialApp(
            home: StatefulBuilder(
              builder: (context, setState) {
                return Scaffold(
                  body: Center(
                    child: InkWell(
                      key: const ValueKey('fav_btn'),
                      onTap: () => setState(() => isSaved = !isSaved),
                      child: AnimatedFavoriteHeart(
                        isFavorite: isSaved,
                        size: 24,
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
        );

        // Ban đầu chưa lưu: hiện icon viền, chưa tạo TweenAnimationBuilder
        expect(find.byIcon(Icons.favorite_border_rounded), findsOneWidget);
        expect(find.byIcon(Icons.favorite_rounded), findsNothing);
        expect(find.byType(TweenAnimationBuilder<double>), findsNothing);

        // Bấm lưu -> đổi sang icon đầy và kích hoạt TweenAnimationBuilder
        await tester.tap(find.byKey(const ValueKey('fav_btn')));
        await tester.pump();
        expect(find.byIcon(Icons.favorite_rounded), findsOneWidget);
        expect(find.byType(TweenAnimationBuilder<double>), findsOneWidget);

        await tester.pumpAndSettle();
        expect(find.byIcon(Icons.favorite_rounded), findsOneWidget);

        // Bấm bỏ lưu -> đổi về icon viền
        await tester.tap(find.byKey(const ValueKey('fav_btn')));
        await tester.pumpAndSettle();
        expect(find.byIcon(Icons.favorite_border_rounded), findsOneWidget);
      },
    );

    testWidgets(
      'Happy Path 4: AnimatedNavIcon, ShimmerLoadingWrapper, SmoothContentSwitcher & AppPageRoutes.fadeSlide work and settle cleanly',
      (WidgetTester tester) async {
        int tabIdx = 0;

        await tester.pumpWidget(
          MaterialApp(
            home: StatefulBuilder(
              builder: (context, setState) {
                return Scaffold(
                  body: Column(
                    children: [
                      AnimatedNavIcon(
                        icon: Icons.home_rounded,
                        isActive: tabIdx == 0,
                      ),
                      const ShimmerLoadingWrapper(
                        isLoading: true,
                        child: SizedBox(width: 100, height: 40, child: Text('Skeleton')),
                      ),
                      SmoothContentSwitcher(
                        child: Text(
                          'TabContent $tabIdx',
                          key: ValueKey('tab_$tabIdx'),
                        ),
                      ),
                      ElevatedButton(
                        key: const ValueKey('switch_tab_btn'),
                        onPressed: () => setState(() => tabIdx = 1),
                        child: const Text('Switch'),
                      ),
                      ElevatedButton(
                        key: const ValueKey('open_route_btn'),
                        onPressed: () {
                          Navigator.of(context).push(
                            AppPageRoutes.fadeSlide(
                              const Scaffold(body: Center(child: Text('Destination Page'))),
                            ),
                          );
                        },
                        child: const Text('Navigate'),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.text('TabContent 0'), findsOneWidget);

        // Chuyển nội dung qua SmoothContentSwitcher
        await tester.tap(find.byKey(const ValueKey('switch_tab_btn')));
        await tester.pumpAndSettle();
        expect(find.text('TabContent 1'), findsOneWidget);

        // Chuyển trang qua AppPageRoutes.fadeSlide
        await tester.tap(find.byKey(const ValueKey('open_route_btn')));
        await tester.pumpAndSettle();
        expect(find.text('Destination Page'), findsOneWidget);
      },
    );

    testWidgets(
      'Case SAI (S1 & S2 - Out-of-range / Boundary inputs): Negative or huge index and out-of-range scale are safely clamped without errors',
      (WidgetTester tester) async {
        const negStagger = StaggeredFadeSlide(
          index: -99,
          slideOffsetY: 9.9,
          child: Text('Negative Index'),
        );
        const hugeStagger = StaggeredFadeSlide(
          index: 9999,
          slideOffsetY: -9.9,
          child: Text('Huge Index'),
        );
        const tooSmallScale = PressableScale(
          scale: -2.0,
          child: Text('Clamped Min Scale'),
        );
        const tooLargeScale = PressableScale(
          scale: 5.0,
          child: Text('Clamped Max Scale'),
        );

        expect(negStagger.effectiveIndex, equals(0));
        expect(hugeStagger.effectiveIndex, equals(AppAnimationConfig.maxStaggerIndex));
        expect(tooSmallScale.effectiveScale, equals(AppAnimationConfig.minAllowedScale));
        expect(tooLargeScale.effectiveScale, equals(AppAnimationConfig.maxAllowedScale));

        await tester.pumpWidget(
          const MaterialApp(
            home: Scaffold(
              body: Column(
                children: [
                  negStagger,
                  hugeStagger,
                  tooSmallScale,
                  tooLargeScale,
                ],
              ),
            ),
          ),
        );

        await tester.pumpAndSettle();
        expect(find.text('Negative Index'), findsOneWidget);
        expect(find.text('Huge Index'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Case SAI (S4 - Lifecycle / Early Dispose during active pointer & animation): Unmounting mid-gesture causes zero setState-after-dispose or ticker leaks',
      (WidgetTester tester) async {
        bool mountedChild = true;

        await tester.pumpWidget(
          MaterialApp(
            home: StatefulBuilder(
              builder: (context, setState) {
                return Scaffold(
                  body: Column(
                    children: [
                      ElevatedButton(
                        key: const ValueKey('unmount_btn'),
                        onPressed: () => setState(() => mountedChild = false),
                        child: const Text('Unmount'),
                      ),
                      if (mountedChild)
                        const PressableScale(
                          key: ValueKey('pressable_target'),
                          child: StaggeredFadeSlide(
                            index: 1,
                            child: SizedBox(
                              width: 100,
                              height: 50,
                              child: Text('Active Animated Target'),
                            ),
                          ),
                        ),
                    ],
                  ),
                );
              },
            ),
          ),
        );

        // Giữ pointerDown ngay trên PressableScale khi StaggeredFadeSlide vẫn đang chạy
        final targetCenter = tester.getCenter(find.byKey(const ValueKey('pressable_target')));
        final gesture = await tester.startGesture(targetCenter);
        await tester.pump(const Duration(milliseconds: 30));

        // Unmount đột ngột trong lúc đang giữ gesture và chạy animation
        await tester.tap(find.byKey(const ValueKey('unmount_btn')));
        await tester.pump();
        await gesture.up();
        await tester.pumpAndSettle();

        expect(find.text('Active Animated Target'), findsNothing);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Case SAI (S6 - Accessibility disableAnimations & enabled=false): Animations bypass cleanly with zero side effects',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          MediaQuery(
            data: const MediaQueryData(disableAnimations: true),
            child: MaterialApp(
              builder: (context, child) {
                return MediaQuery(
                  data: MediaQuery.of(context).copyWith(disableAnimations: true),
                  child: child!,
                );
              },
              home: const Scaffold(
                body: Column(
                  children: [
                    StaggeredFadeSlide(
                      index: 3,
                      child: Text('Reduced Motion Item'),
                    ),
                    PressableScale(
                      child: Text('Reduced Motion Pressable'),
                    ),
                    ShimmerLoadingWrapper(
                      isLoading: true,
                      child: Text('Reduced Motion Shimmer'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        );

        // Khi disableAnimations = true, PressableScale không bọc AnimatedScale/Transform
        expect(find.byType(AnimatedScale), findsNothing);
        expect(
          find.descendant(of: find.byType(PressableScale), matching: find.byType(Transform)),
          findsNothing,
        );
        expect(find.text('Reduced Motion Item'), findsOneWidget);
        expect(find.text('Reduced Motion Pressable'), findsOneWidget);
        expect(find.text('Reduced Motion Shimmer'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
    );

    testWidgets(
      'Case SAI (S8 - Concurrency / Rapid Pointer Cancel & Spam Toggles): Recovers to resting scale 1.0 and final favorite state accurately',
      (WidgetTester tester) async {
        bool isSaved = false;

        await tester.pumpWidget(
          MaterialApp(
            home: StatefulBuilder(
              builder: (context, setState) {
                return Scaffold(
                  body: Center(
                    child: PressableScale(
                      key: const ValueKey('spam_pressable'),
                      scale: 0.94,
                      child: InkWell(
                        key: const ValueKey('spam_fav_btn'),
                        onTap: () => setState(() => isSaved = !isSaved),
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: AnimatedFavoriteHeart(isFavorite: isSaved),
                        ),
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
        );

        final center = tester.getCenter(find.byKey(const ValueKey('spam_fav_btn')));
        double spamScale() => tester
            .widget<Transform>(
              find
                  .descendant(
                    of: find.byKey(const ValueKey('spam_pressable')),
                    matching: find.byType(Transform),
                  )
                  .first,
            )
            .transform
            .storage[0];

        // 1. Giả lập pointerDown rồi bị hệ thống cancel đột ngột (onPointerCancel)
        final g1 = await tester.startGesture(center);
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 140));
        expect(spamScale(), closeTo(0.94, 0.01));
        await g1.cancel();
        await tester.pumpAndSettle();
        expect(spamScale(), closeTo(1.0, 0.001));

        // 2. Spam tap 5 lần liên tiếp (lẻ -> trạng thái cuối phải là true)
        for (int i = 0; i < 5; i++) {
          await tester.tap(find.byKey(const ValueKey('spam_fav_btn')));
          await tester.pump(const Duration(milliseconds: 15));
        }
        await tester.pumpAndSettle();

        expect(isSaved, isTrue);
        expect(find.byIcon(Icons.favorite_rounded), findsOneWidget);
        expect(spamScale(), closeTo(1.0, 0.001));
        expect(tester.takeException(), isNull);
      },
    );
  });
}
