import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:mobile/controllers/map_route_controller.dart';
import 'package:mobile/controllers/onboarding_survey_controller.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api/domain_apis.dart';
import 'package:mobile/services/api/http_transport.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/contracts/service_contracts.dart';

class _FakeHttpTransport implements HttpTransport {
  final Future<http.Response> Function(String baseUrl) _handler;
  int callCount = 0;

  _FakeHttpTransport(this._handler);

  @override
  Map<String, String> buildHeaders([String? token]) => {
        'Content-Type': 'application/json',
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      };

  @override
  Future<http.Response> sendWithFallback(
    Future<http.Response> Function(String baseUrl, http.Client client) makeRequest,
  ) async {
    callCount += 1;
    return _handler('http://fake.local/api/v1');
  }
}

class _CustomBudgetSurveyStep implements SurveyStepSpec {
  const _CustomBudgetSurveyStep();

  @override
  String get id => 'budget';

  @override
  String? validate(OnboardingSurveyState state) {
    if (state.budgetRange == null || state.budgetRange!.isEmpty) {
      return 'Vui lòng chọn ngân sách';
    }
    return null;
  }
}

Restaurant _sampleRestaurant(int id) => Restaurant(
      id: id,
      name: 'Quán $id',
      address: 'Gia Lâm, Hà Nội',
      latitude: 21.005,
      longitude: 105.932,
      rating: 4.5,
      reviewsCount: 12,
      isSponsor: false,
    );

void main() {
  group('Mobile SOLID: HttpTransport & Domain APIs (DIP/ISP/LSP)', () {
    test('RestaurantApi parses valid JSON and ApiService delegates via DI transport', () async {
      final transport = _FakeHttpTransport(
        (_) async => http.Response(
          jsonEncode([
            {
              'id': 1,
              'name': 'Phở Bò 10',
              'address': 'Trâu Quỳ',
              'latitude': 21.005,
              'longitude': 105.932,
              'rating': 4.8,
              'reviews_count': 25,
              'is_sponsor': true,
            }
          ]),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        ),
      );

      final RestaurantApiPort api = ApiService(transport: transport);
      final list = await api.getRestaurants(skip: 0, limit: 10);
      expect(list.length, 1);
      expect(list.first.name, 'Phở Bò 10');
      expect(transport.callCount, 1);
    });

    test('S1/S2/S6: RestaurantApi rejects invalid args, malformed JSON, and HTTP 500', () async {
      final transport = _FakeHttpTransport((_) async => http.Response('{"not":"a list"}', 200));
      final api = RestaurantApi(transport);

      // S2: invalid pagination & coordinates rejected before transport call
      expect(() => api.getRestaurants(skip: -1, limit: 10), throwsArgumentError);
      expect(() => api.getRestaurants(skip: 0, limit: 0), throwsArgumentError);
      expect(
        () => api.getNearbyRestaurants(lat: 91, lon: 105),
        throwsArgumentError,
      );
      expect(
        () => api.getNearbyRestaurants(lat: 21, lon: 105, radiusKm: 0),
        throwsArgumentError,
      );
      expect(transport.callCount, 0);

      // S1/S2: malformed JSON type throws FormatException
      await expectLater(api.getRestaurants(), throwsFormatException);

      // S6: HTTP 500 throws Exception
      final errApi = RestaurantApi(_FakeHttpTransport((_) async => http.Response('error', 500)));
      await expectLater(errApi.getRestaurants(), throwsException);
    });

    test('S4: DefaultHttpTransport invokes onUnauthorized for 401 outside /auth/', () async {
      var unauthorizedTriggered = 0;
      final mockClient = MockClient((req) async => http.Response('Unauthorized', 401, request: req));
      final transport = DefaultHttpTransport(
        client: mockClient,
        onUnauthorizedProvider: () => () => unauthorizedTriggered += 1,
      );

      await transport.sendWithFallback(
        (base, client) => client.get(Uri.parse('$base/restaurants')),
      );
      expect(unauthorizedTriggered, 1);

      // /auth/ 401 must NOT trigger session-expired modal
      await transport.sendWithFallback(
        (base, client) => client.get(Uri.parse('$base/auth/login')),
      );
      expect(unauthorizedTriggered, 1);
    });
  });

  group('Mobile SOLID: OnboardingSurveyController (SRP/OCP/S2/S5)', () {
    test('supports OCP custom step and enforces MOB-004 boundaries', () {
      final controller = OnboardingSurveyController(
        steps: const [
          BodyMetricsSurveyStep(),
          GoalSurveyStep(),
          _CustomBudgetSurveyStep(),
        ],
      );

      // S2: out-of-range height/weight blocked from advancing
      controller.updateState(const OnboardingSurveyState(heightCm: 49.9, weightKg: 60));
      expect(controller.currentError, isNotNull);
      expect(controller.nextStep(), isFalse);
      expect(controller.currentIndex, 0);

      controller.updateState(const OnboardingSurveyState(heightCm: 170, weightKg: 301));
      expect(controller.currentError, isNotNull);
      expect(controller.nextStep(), isFalse);

      // Valid body metrics -> advances to Goal step
      controller.updateState(const OnboardingSurveyState(heightCm: 170, weightKg: 65));
      expect(controller.currentError, isNull);
      expect(controller.state.bmi, closeTo(22.49, 0.02));
      expect(controller.nextStep(), isTrue);
      expect(controller.currentStep.id, 'goal');

      // Goal empty -> blocked
      expect(controller.nextStep(), isFalse);
      controller.updateState(controller.state.copyWith(goal: 'maintain'));
      expect(controller.nextStep(), isTrue);
      expect(controller.currentStep.id, 'budget');

      // S5: safe dispose prevents notifyListeners crash
      controller.dispose();
      expect(controller.isDisposed, isTrue);
      expect(() => controller.updateState(controller.state.copyWith(budgetRange: 'budget')), returnsNormally);
    });

    test('S1: empty steps list throws ArgumentError', () {
      expect(() => OnboardingSurveyController(steps: const []), throwsArgumentError);
    });
  });

  group('Mobile SOLID: MapRouteController (SRP/S5/S7)', () {
    test('S7: stale async route responses are ignored after newer request or reset', () {
      final ctrl = MapRouteController();
      final r1 = _sampleRestaurant(1);
      final r2 = _sampleRestaurant(2);

      final nonce1 = ctrl.beginRouteRequest(r1);
      final nonce2 = ctrl.beginRouteRequest(r2);

      // Stale response from nonce1 must be discarded
      expect(ctrl.completeRouteRequest(nonce1), isFalse);
      expect(ctrl.isLoadingRoute, isTrue);
      expect(ctrl.selectedRestaurant?.id, 2);

      // Matching response succeeds
      expect(ctrl.completeRouteRequest(nonce2), isTrue);
      expect(ctrl.isLoadingRoute, isFalse);

      // Reset (e.g. logout) clears state and invalidates active nonce
      final nonce3 = ctrl.beginRouteRequest(r1);
      ctrl.resetRouteState();
      expect(ctrl.selectedRestaurant, isNull);
      expect(ctrl.completeRouteRequest(nonce3), isFalse);

      // Dispose safety
      ctrl.dispose();
      expect(() => ctrl.resetRouteState(), returnsNormally);
    });
  });
}
