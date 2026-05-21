"""FraudScoringAgent: rule-based fraud detection for claim v1.

Six signals are checked.  Every signal — triggered or not — is recorded in
the reasoning_chain so adjudicators and IRDAI auditors have a full picture.
"""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.infra.db.models import ClaimORM

logger = structlog.get_logger(__name__)

_SIGNAL_DUPLICATE_LINES = 0.35
_SIGNAL_EARLY_CLAIM = 0.25
_SIGNAL_HIGH_BILLING = 0.30
_SIGNAL_UNKNOWN_HOSPITAL = 0.20
_SIGNAL_REPEAT_CLAIMANT = 0.20
_SIGNAL_NO_DISCHARGE_SUMMARY = 0.15

# Placeholder list — in production this would come from a DB table.
_KNOWN_HOSPITALS: frozenset[str] = frozenset(
    [
        "aiims delhi",
        "apollo hospitals",
        "fortis healthcare",
        "max healthcare",
        "manipal hospitals",
        "kokilaben dhirubhai ambani hospital",
        "lilavati hospital",
        "medanta the medicity",
        "narayana health",
        "tata memorial hospital",
    ]
)


class FraudScoringAgent(BaseAgent):
    """Runs rule-based fraud signals and aggregates a score in [0.0, 1.0]."""

    name = "FraudScoringAgent"

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with DB session for historical claim lookups."""
        super().__init__(session)

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Check all six fraud signals and compute composite score."""
        claim_id = UUID(agent_input.claim_id)
        state = agent_input.state
        reasoning: list[str] = []
        signals_fired: list[str] = []
        score = 0.0

        extracted = state.get("extracted_fields", {})
        total_billed: float = float(extracted.get("total_billed", 0))
        hospital_name: str = str(extracted.get("hospital_name", "")).lower().strip()
        itemised_charges: list = extracted.get("itemised_charges", [])
        discharge_present: bool = bool(extracted.get("discharge_summary_present", True))
        diagnosis_code: str = str(extracted.get("diagnosis_code", ""))

        claim = await self._session.get(ClaimORM, claim_id)
        policy_number = claim.policy_number if claim else ""
        claim_created = claim.created_at if claim else datetime.now(tz=timezone.utc)
        claimant_phone = claim.claimant_phone if claim else ""

        score += _check_high_billing(total_billed, diagnosis_code, reasoning, signals_fired)
        score += _check_unknown_hospital(hospital_name, reasoning, signals_fired)
        score += await _check_early_claim(
            self._session, policy_number, claim_created, reasoning, signals_fired
        )
        score += _check_duplicate_line_items(itemised_charges, reasoning, signals_fired)
        score += await _check_repeat_claimant(
            self._session, claimant_phone, claim_id, reasoning, signals_fired
        )
        score += _check_no_discharge_summary(discharge_present, reasoning, signals_fired)

        score = round(min(score, 1.0), 2)
        reasoning.append(
            f"[{self.name}] Final fraud score: {score}. "
            f"Signals fired: {signals_fired or ['none']}"
        )

        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={
                "fraud_score": score,
                "fraud_signals": signals_fired,
            },
        )


def _check_high_billing(
    total_billed: float,
    diagnosis_code: str,
    reasoning: list[str],
    signals_fired: list[str],
) -> float:
    """Signal 1: total_billed > 3x median for same diagnosis (₹500,000 threshold for v1)."""
    threshold = 500_000.0
    if total_billed > threshold:
        reasoning.append(
            f"[FraudScoringAgent] SIGNAL_FIRED high_billing: ₹{total_billed:,.0f} exceeds "
            f"₹{threshold:,.0f} (diagnosis: {diagnosis_code or 'unknown'}). +{_SIGNAL_HIGH_BILLING}"
        )
        signals_fired.append(f"Billed amount ₹{total_billed:,.0f} exceeds high-billing threshold.")
        return _SIGNAL_HIGH_BILLING
    reasoning.append(
        f"[FraudScoringAgent] signal_skipped high_billing: "
        f"₹{total_billed:,.0f} <= threshold ₹{threshold:,.0f}"
    )
    return 0.0


def _check_unknown_hospital(
    hospital_name: str,
    reasoning: list[str],
    signals_fired: list[str],
) -> float:
    """Signal 2: hospital not in known_hospitals set."""
    known = any(known in hospital_name for known in _KNOWN_HOSPITALS)
    if not known:
        reasoning.append(
            f"[FraudScoringAgent] SIGNAL_FIRED unknown_hospital: "
            f"'{hospital_name}' not in known hospital list. +{_SIGNAL_UNKNOWN_HOSPITAL}"
        )
        signals_fired.append(f"Hospital '{hospital_name}' not in verified hospital list.")
        return _SIGNAL_UNKNOWN_HOSPITAL
    reasoning.append(
        f"[FraudScoringAgent] signal_skipped unknown_hospital: '{hospital_name}' recognised."
    )
    return 0.0


async def _check_early_claim(
    session: AsyncSession,
    policy_number: str,
    claim_created: datetime,
    reasoning: list[str],
    signals_fired: list[str],
) -> float:
    """Signal 3: claim submitted within 30 days of policy start."""
    if not policy_number:
        reasoning.append("[FraudScoringAgent] signal_skipped early_claim: no policy number.")
        return 0.0

    from app.infra.db.models import PolicyORM  # noqa: PLC0415

    result = await session.execute(
        select(PolicyORM).where(PolicyORM.policy_number == policy_number)
    )
    policy = result.scalar_one_or_none()
    if policy is None:
        reasoning.append("[FraudScoringAgent] signal_skipped early_claim: policy not found.")
        return 0.0

    policy_start = policy.valid_from
    if policy_start.tzinfo is None:
        policy_start = policy_start.replace(tzinfo=timezone.utc)
    if claim_created.tzinfo is None:
        claim_created = claim_created.replace(tzinfo=timezone.utc)

    days_since_start = (claim_created - policy_start).days
    if days_since_start < 30:
        reasoning.append(
            f"[FraudScoringAgent] SIGNAL_FIRED early_claim: "
            f"claim {days_since_start} days after policy start. +{_SIGNAL_EARLY_CLAIM}"
        )
        signals_fired.append(
            f"Claim submitted {days_since_start} days after policy inception (< 30 days)."
        )
        return _SIGNAL_EARLY_CLAIM
    reasoning.append(
        f"[FraudScoringAgent] signal_skipped early_claim: "
        f"{days_since_start} days since policy start."
    )
    return 0.0


def _check_duplicate_line_items(
    itemised_charges: list,
    reasoning: list[str],
    signals_fired: list[str],
) -> float:
    """Signal 4: itemised_charges contain duplicate line items."""
    if not itemised_charges:
        reasoning.append("[FraudScoringAgent] signal_skipped duplicate_lines: no line items.")
        return 0.0

    descriptions = [str(item.get("description", "")).strip().lower() for item in itemised_charges]
    if len(descriptions) != len(set(descriptions)):
        reasoning.append(
            f"[FraudScoringAgent] SIGNAL_FIRED duplicate_lines: "
            f"{len(descriptions)} items with {len(set(descriptions))} unique. +{_SIGNAL_DUPLICATE_LINES}"
        )
        signals_fired.append("Duplicate line items found in itemised charges.")
        return _SIGNAL_DUPLICATE_LINES
    reasoning.append(
        f"[FraudScoringAgent] signal_skipped duplicate_lines: "
        f"all {len(descriptions)} line items are unique."
    )
    return 0.0


async def _check_repeat_claimant(
    session: AsyncSession,
    claimant_phone: str,
    current_claim_id: UUID,
    reasoning: list[str],
    signals_fired: list[str],
) -> float:
    """Signal 5: claimant has >2 claims in past 12 months."""
    if not claimant_phone:
        reasoning.append("[FraudScoringAgent] signal_skipped repeat_claimant: no phone.")
        return 0.0

    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=365)
    result = await session.execute(
        select(func.count(ClaimORM.id)).where(
            ClaimORM.claimant_phone == claimant_phone,
            ClaimORM.created_at >= cutoff,
            ClaimORM.id != current_claim_id,
        )
    )
    prior_count: int = result.scalar_one()
    if prior_count > 2:
        reasoning.append(
            f"[FraudScoringAgent] SIGNAL_FIRED repeat_claimant: "
            f"{prior_count} prior claims in 12 months. +{_SIGNAL_REPEAT_CLAIMANT}"
        )
        signals_fired.append(f"Claimant has {prior_count} other claims in the past 12 months.")
        return _SIGNAL_REPEAT_CLAIMANT
    reasoning.append(
        f"[FraudScoringAgent] signal_skipped repeat_claimant: "
        f"{prior_count} prior claims in 12 months."
    )
    return 0.0


def _check_no_discharge_summary(
    discharge_present: bool,
    reasoning: list[str],
    signals_fired: list[str],
) -> float:
    """Signal 6: discharge_summary_present is False."""
    if not discharge_present:
        reasoning.append(
            f"[FraudScoringAgent] SIGNAL_FIRED no_discharge_summary: "
            f"discharge summary absent. +{_SIGNAL_NO_DISCHARGE_SUMMARY}"
        )
        signals_fired.append("Discharge summary is missing from submitted documents.")
        return _SIGNAL_NO_DISCHARGE_SUMMARY
    reasoning.append(
        "[FraudScoringAgent] signal_skipped no_discharge_summary: discharge summary present."
    )
    return 0.0
