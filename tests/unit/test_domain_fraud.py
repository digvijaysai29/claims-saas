"""Unit tests for domain/fraud.py: FraudScore computation and risk labels.

Caller: pytest discovers this file via testpaths=["tests"] in pyproject.toml.
No existing test file for domain/fraud.py (Glob confirmed zero test_*.py files).
No data files read/written — synthetic in-memory objects only.
User instruction: "continue the task where it was left off"
"""

from app.domain.fraud import SIGNAL_WEIGHTS, FraudScore, FraudSignal, FraudSignalType


class TestFraudScoreCompute:
    """Verify FraudScore.compute sums fired signal weights and clamps to 1.0."""

    def _make_signal(self, signal_type: FraudSignalType, fired: bool) -> FraudSignal:
        return FraudSignal(
            signal_type=signal_type,
            fired=fired,
            weight=SIGNAL_WEIGHTS[signal_type],
            human_readable=signal_type.value,
        )

    def test_no_signals_fired_gives_zero_score(self) -> None:
        signals = [
            self._make_signal(FraudSignalType.HIGH_BILL_RATIO, False),
            self._make_signal(FraudSignalType.EARLY_CLAIM, False),
        ]
        score = FraudScore.compute(signals)
        assert score.score == 0.0

    def test_single_signal_score_equals_weight(self) -> None:
        signals = [self._make_signal(FraudSignalType.HIGH_BILL_RATIO, True)]
        score = FraudScore.compute(signals)
        expected = round(SIGNAL_WEIGHTS[FraudSignalType.HIGH_BILL_RATIO], 2)
        assert score.score == expected

    def test_score_clamped_to_one_when_all_signals_fire(self) -> None:
        signals = [self._make_signal(t, True) for t in FraudSignalType]
        score = FraudScore.compute(signals)
        assert score.score <= 1.0

    def test_score_rounded_to_two_decimal_places(self) -> None:
        signals = [
            self._make_signal(FraudSignalType.HIGH_BILL_RATIO, True),
            self._make_signal(FraudSignalType.EARLY_CLAIM, True),
        ]
        score = FraudScore.compute(signals)
        assert score.score == round(score.score, 2)

    def test_only_fired_signals_contribute_to_score(self) -> None:
        signals = [
            self._make_signal(FraudSignalType.UNKNOWN_HOSPITAL, True),
            self._make_signal(FraudSignalType.EARLY_CLAIM, False),
        ]
        score = FraudScore.compute(signals)
        assert score.score == round(SIGNAL_WEIGHTS[FraudSignalType.UNKNOWN_HOSPITAL], 2)


class TestFraudScoreRiskLabel:
    """Verify risk label thresholds."""

    def test_low_risk_below_threshold(self) -> None:
        fraud = FraudScore(score=0.10)
        assert fraud.risk_label == "LOW"

    def test_medium_risk_at_lower_boundary(self) -> None:
        fraud = FraudScore(score=0.15)
        assert fraud.risk_label == "MEDIUM"

    def test_medium_risk_at_upper_boundary(self) -> None:
        fraud = FraudScore(score=0.50)
        assert fraud.risk_label == "MEDIUM"

    def test_high_risk_above_threshold(self) -> None:
        fraud = FraudScore(score=0.51)
        assert fraud.risk_label == "HIGH"

    def test_perfect_score_is_high(self) -> None:
        fraud = FraudScore(score=1.0)
        assert fraud.risk_label == "HIGH"
