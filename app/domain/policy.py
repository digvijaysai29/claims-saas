"""Domain models: Policy, Coverage, and Exclusion.

Zero framework imports — pure Python dataclasses and enums.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum


class CoverageType(str, Enum):
    """Broad coverage categories that a policy can provide."""

    INDIVIDUAL_HEALTH = "INDIVIDUAL_HEALTH"
    FAMILY_FLOATER = "FAMILY_FLOATER"
    CRITICAL_ILLNESS = "CRITICAL_ILLNESS"
    COMPREHENSIVE_MOTOR = "COMPREHENSIVE_MOTOR"
    THIRD_PARTY_MOTOR = "THIRD_PARTY_MOTOR"
    FIRE = "FIRE"
    BURGLARY = "BURGLARY"
    OTHER = "OTHER"


@dataclass
class Exclusion:
    """A single exclusion clause within a policy.

    ``clause_number`` is used by PolicyMatchAgent when citing specific clauses
    in the reasoning chain (IRDAI requirement).
    """

    clause_number: str = ""
    description: str = ""
    diagnosis_codes: list[str] = field(default_factory=list)
    condition: str = ""


@dataclass
class Coverage:
    """A coverage line-item within a policy."""

    coverage_type: CoverageType = CoverageType.OTHER
    sum_insured: float = 0.0
    deductible: float = 0.0
    co_payment_percent: float = 0.0
    room_rent_limit: float | None = None
    description: str = ""


@dataclass
class Policy:
    """Core domain entity representing an insurance policy.

    Loaded by PolicyMatchAgent to verify eligibility, check exclusions,
    and compute the applicable benefit amount.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    insurer_id: str = ""
    policy_number: str = ""
    holder_name: str = ""
    coverage_type: CoverageType = CoverageType.INDIVIDUAL_HEALTH
    sum_insured: float = 0.0
    deductible: float = 0.0
    exclusions: list[Exclusion] = field(default_factory=list)
    valid_from: date = field(default_factory=date.today)
    valid_until: date = field(default_factory=date.today)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_active_on(self, check_date: date) -> bool:
        """Return True if the policy is in-force on *check_date*."""
        return self.valid_from <= check_date <= self.valid_until

    def is_diagnosis_excluded(self, icd_code: str) -> tuple[bool, str]:
        """Return (excluded, clause_number) for an ICD-10 diagnosis code."""
        for excl in self.exclusions:
            if icd_code in excl.diagnosis_codes:
                return True, excl.clause_number
        return False, ""

    def applicable_amount(self, total_billed: float) -> float:
        """Compute reimbursable amount after deductible, capped at sum_insured."""
        after_deductible = max(0.0, total_billed - self.deductible)
        return min(after_deductible, self.sum_insured)
