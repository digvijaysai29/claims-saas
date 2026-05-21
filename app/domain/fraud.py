"""Domain models: FraudScore and FraudSignal.

Rule-based fraud scoring is implemented in FraudScoringAgent.
These domain types carry the result without any framework dependency.

Zero framework imports — pure Python dataclasses and enums.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class FraudSignalType(str, Enum):
    """Enumeration of rule-based fraud signal identifiers."""

    HIGH_BILL_RATIO = "HIGH_BILL_RATIO"
    UNKNOWN_HOSPITAL = "UNKNOWN_HOSPITAL"
    EARLY_CLAIM = "EARLY_CLAIM"
    DUPLICATE_LINE_ITEMS = "DUPLICATE_LINE_ITEMS"
    FREQUENT_CLAIMANT = "FREQUENT_CLAIMANT"
    MISSING_DISCHARGE_SUMMARY = "MISSING_DISCHARGE_SUMMARY"


# Weight assigned to each signal when it fires.
SIGNAL_WEIGHTS: dict[FraudSignalType, float] = {
    FraudSignalType.HIGH_BILL_RATIO: 0.30,
    FraudSignalType.UNKNOWN_HOSPITAL: 0.20,
    FraudSignalType.EARLY_CLAIM: 0.25,
    FraudSignalType.DUPLICATE_LINE_ITEMS: 0.35,
    FraudSignalType.FREQUENT_CLAIMANT: 0.20,
    FraudSignalType.MISSING_DISCHARGE_SUMMARY: 0.15,
}


@dataclass
class FraudSignal:
    """A single fraud indicator that fired during scoring.

    ``human_readable`` is written verbatim into the claim's
    ``reasoning_chain`` so adjudicators understand why a signal fired.
    """

    signal_type: FraudSignalType = FraudSignalType.HIGH_BILL_RATIO
    fired: bool = False
    weight: float = 0.0
    human_readable: str = ""
    evidence: dict[str, object] = field(default_factory=dict)


@dataclass
class FraudScore:
    """Aggregate fraud assessment for a claim.

    ``score`` is clamped to [0.0, 1.0] and rounded to 2 decimal places.
    ``signals`` contains one entry per rule checked, whether or not it fired.
    """

    score: float = 0.0
    signals: list[FraudSignal] = field(default_factory=list)

    @classmethod
    def compute(cls, signals: list[FraudSignal]) -> "FraudScore":
        """Build a FraudScore by summing weights of all fired signals."""
        raw = sum(s.weight for s in signals if s.fired)
        return cls(score=round(min(raw, 1.0), 2), signals=signals)

    @property
    def risk_label(self) -> str:
        """Human-readable risk tier for the score."""
        if self.score < 0.15:
            return "LOW"
        if self.score <= 0.50:
            return "MEDIUM"
        return "HIGH"
