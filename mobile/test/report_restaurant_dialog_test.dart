import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/report_restaurant_dialog.dart';

void main() {
  final sampleRestaurant = Restaurant(
    id: 42,
    name: 'Phở Bò Test',
    latitude: 21.0,
    longitude: 105.9,
  );
  final api = ApiService();

  setUp(() {
    AppLanguage.instance.setLocale(const Locale('vi'));
  });

  testWidgets('displays all 6 report types and submits selected violation', (tester) async {
    String? submittedType;
    String? submittedNote;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => ElevatedButton(
              onPressed: () => showReportRestaurantDialog(
                context: context,
                restaurant: sampleRestaurant,
                api: api,
                onSubmit: ({required String reportType, String? note}) async {
                  submittedType = reportType;
                  submittedNote = note;
                  return {'success': true, 'message': 'OK'};
                },
              ),
              child: const Text('Open'),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();

    for (final opt in kReportTypeOptions) {
      expect(find.byKey(ValueKey('report_type_${opt.code}')), findsOneWidget);
    }

    await tester.tap(find.byKey(const ValueKey('report_type_FOOD_SAFETY')));
    await tester.pumpAndSettle();

    await tester.enterText(find.byKey(const ValueKey('report_note_field')), '  Quán mất vệ sinh  ');
    await tester.tap(find.byKey(const ValueKey('report_submit_btn')));
    await tester.pumpAndSettle();

    expect(submittedType, 'FOOD_SAFETY');
    expect(submittedNote, 'Quán mất vệ sinh');
  });

  testWidgets('S1/S2: OTHER requires at least 5 trimmed characters and does not submit on invalid note', (tester) async {
    bool called = false;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => ElevatedButton(
              onPressed: () => showReportRestaurantDialog(
                context: context,
                restaurant: sampleRestaurant,
                api: api,
                onSubmit: ({required String reportType, String? note}) async {
                  called = true;
                  return {'success': true};
                },
              ),
              child: const Text('Open'),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('report_type_OTHER')));
    await tester.pumpAndSettle();

    // Empty / whitespace / <5 chars should show inline error and keep dialog open
    await tester.enterText(find.byKey(const ValueKey('report_note_field')), '  abc ');
    await tester.tap(find.byKey(const ValueKey('report_submit_btn')));
    await tester.pumpAndSettle();

    expect(called, isFalse);
    expect(find.text(tr('report_other_note_required')), findsOneWidget);

    // Valid >=5 chars should submit
    await tester.enterText(find.byKey(const ValueKey('report_note_field')), 'Quán lấn chiếm vỉa hè');
    await tester.tap(find.byKey(const ValueKey('report_submit_btn')));
    await tester.pumpAndSettle();

    expect(called, isTrue);
  });

  testWidgets('supports English localization and cancel closes safely', (tester) async {
    AppLanguage.instance.setLocale(const Locale('en'));
    bool called = false;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => ElevatedButton(
              onPressed: () => showReportRestaurantDialog(
                context: context,
                restaurant: sampleRestaurant,
                api: api,
                onSubmit: ({required String reportType, String? note}) async {
                  called = true;
                  return {'success': true};
                },
              ),
              child: const Text('Open'),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();

    expect(find.text('Report Restaurant'), findsOneWidget);
    expect(find.text('Food safety / Hygiene issue'), findsOneWidget);

    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();

    expect(called, isFalse);
    expect(find.text('Report Restaurant'), findsNothing);
  });
}
