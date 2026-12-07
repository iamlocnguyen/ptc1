import 'disposable_controller.dart';

/// OCP contract for an onboarding survey step.
/// Adding a new step requires creating a new [SurveyStepSpec] without modifying controller logic.
abstract interface class SurveyStepSpec {
  String get id;
  String? validate(OnboardingSurveyState state);
}

/// Immutable snapshot of onboarding physical & preference fields.
class OnboardingSurveyState {
  final double? heightCm;
  final double? weightKg;
  final String? gender;
  final int? birthYear;
  final String? goal;
  final String? budgetRange;

  const OnboardingSurveyState({
    this.heightCm,
    this.weightKg,
    this.gender,
    this.birthYear,
    this.goal,
    this.budgetRange,
  });

  double? get bmi {
    if (heightCm == null || weightKg == null) return null;
    if (heightCm! < 50 || heightCm! > 260 || weightKg! < 10 || weightKg! > 300) {
      return null;
    }
    final hMeters = heightCm! / 100.0;
    return weightKg! / (hMeters * hMeters);
  }

  OnboardingSurveyState copyWith({
    double? heightCm,
    double? weightKg,
    String? gender,
    int? birthYear,
    String? goal,
    String? budgetRange,
  }) {
    return OnboardingSurveyState(
      heightCm: heightCm ?? this.heightCm,
      weightKg: weightKg ?? this.weightKg,
      gender: gender ?? this.gender,
      birthYear: birthYear ?? this.birthYear,
      goal: goal ?? this.goal,
      budgetRange: budgetRange ?? this.budgetRange,
    );
  }
}

/// Validates physical body metrics (MOB-004 boundaries: 50..260 cm, 10..300 kg).
class BodyMetricsSurveyStep implements SurveyStepSpec {
  const BodyMetricsSurveyStep();

  @override
  String get id => 'body_metrics';

  @override
  String? validate(OnboardingSurveyState state) {
    final h = state.heightCm;
    final w = state.weightKg;
    if (h == null || !h.isFinite || h < 50.0 || h > 260.0) {
      return 'Chiều cao hợp lệ từ 50 đến 260 cm';
    }
    if (w == null || !w.isFinite || w < 10.0 || w > 300.0) {
      return 'Cân nặng hợp lệ từ 10 đến 300 kg';
    }
    return null;
  }
}

/// Validates nutrition goal selection.
class GoalSurveyStep implements SurveyStepSpec {
  const GoalSurveyStep();

  @override
  String get id => 'goal';

  @override
  String? validate(OnboardingSurveyState state) {
    if (state.goal == null || state.goal!.trim().isEmpty) {
      return 'Vui lòng chọn mục tiêu dinh dưỡng';
    }
    return null;
  }
}

/// Pure Dart SRP/OCP controller for onboarding survey progression & live validation.
class OnboardingSurveyController extends SafeChangeNotifier {
  final List<SurveyStepSpec> _steps;
  OnboardingSurveyState _state;
  int _currentIndex = 0;

  OnboardingSurveyController({
    List<SurveyStepSpec>? steps,
    OnboardingSurveyState initialState = const OnboardingSurveyState(),
  })  : _steps = List.unmodifiable(
          steps ?? const [BodyMetricsSurveyStep(), GoalSurveyStep()],
        ),
        _state = initialState {
    if (_steps.isEmpty) {
      throw ArgumentError('OnboardingSurveyController requires at least one SurveyStepSpec');
    }
  }

  List<SurveyStepSpec> get steps => _steps;
  int get currentIndex => _currentIndex;
  SurveyStepSpec get currentStep => _steps[_currentIndex];
  OnboardingSurveyState get state => _state;
  bool get isFirstStep => _currentIndex == 0;
  bool get isLastStep => _currentIndex == _steps.length - 1;
  String? get currentError => currentStep.validate(_state);

  void updateState(OnboardingSurveyState next) {
    _state = next;
    safeNotifyListeners();
  }

  bool nextStep() {
    if (currentError != null || isLastStep) {
      return false;
    }
    _currentIndex += 1;
    safeNotifyListeners();
    return true;
  }

  bool previousStep() {
    if (isFirstStep) {
      return false;
    }
    _currentIndex -= 1;
    safeNotifyListeners();
    return true;
  }
}
