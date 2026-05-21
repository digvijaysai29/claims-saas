"""HumanReviewAgent: enqueues claims for adjudicator review and processes decisions.

This is the ONLY agent authorised to transition a claim to APPROVED or REJECTED.
All other agents produce DRAFT outputs only.
"""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import structlog
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentInput, AgentResult, BaseAgent
from app.domain.audit import ActorType
from app.exceptions import ReviewDecisionError
from app.infra.db.models import AuditEntryORM, ClaimORM, ReviewQueueORM

logger = structlog.get_logger(__name__)

_VALID_DECISIONS = frozenset({"APPROVED", "REJECTED", "ESCALATED"})
_REVIEW_DEADLINE_DAYS = 3


class HumanReviewAgent(BaseAgent):
    """Manages the human review queue and adjudicator decisions."""

    name = "HumanReviewAgent"

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with DB session."""
        super().__init__(session)

    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Insert claim into review_queue; update claim status to PENDING_REVIEW."""
        claim_id = UUID(agent_input.claim_id)
        state = agent_input.state
        reasoning: list[str] = []

        fraud_score: float = float(state.get("fraud_score") or 0.0)
        priority = _derive_priority(fraud_score)
        deadline = datetime.now(tz=timezone.utc) + timedelta(days=_REVIEW_DEADLINE_DAYS)

        await _upsert_review_queue(self._session, claim_id, priority, deadline)
        await _update_claim_status(self._session, claim_id, "PENDING_REVIEW")

        reasoning.append(
            f"[{self.name}] Claim {claim_id} enqueued for human review. "
            f"Priority: {priority} (fraud_score={fraud_score:.2f}). "
            f"Deadline: {deadline.isoformat()}."
        )

        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={
                "status": "PENDING_REVIEW",
                "priority": priority,
                "deadline": deadline.isoformat(),
            },
        )

    async def process_decision(
        self,
        claim_id: str,
        adjudicator_id: str,
        decision: str,
        notes: str,
        approved_amount: float | None = None,
    ) -> AgentResult:
        """Process a human adjudicator decision on a claim.

        This is the ONLY code path that may set claim status to APPROVED or REJECTED.

        Args:
            claim_id: UUID string of the claim.
            adjudicator_id: ID of the adjudicator making the decision.
            decision: One of APPROVED, REJECTED, ESCALATED.
            notes: Human-readable notes from the adjudicator.
            approved_amount: Payout amount (required for APPROVED).

        Returns:
            AgentResult with decision outcome.

        Raises:
            ReviewDecisionError: If decision is invalid or business rules are violated.
        """
        cid = UUID(claim_id)
        reasoning: list[str] = []

        _validate_decision(decision, approved_amount)

        await _apply_decision(self._session, cid, decision, approved_amount)
        await _remove_from_queue(self._session, cid)
        audit_entry = _build_audit_entry(cid, adjudicator_id, decision, notes, approved_amount)
        self._session.add(audit_entry)
        await self._session.flush()

        reasoning.append(
            f"[{self.name}] Claim reviewed by adjudicator '{adjudicator_id}' "
            f"at {datetime.now(tz=timezone.utc).isoformat()}. "
            f"Decision: {decision}. Notes: {notes}"
        )

        _trigger_notification(claim_id, decision, approved_amount)

        logger.info(
            "human_review.decision",
            claim_id=claim_id,
            decision=decision,
            adjudicator_id=adjudicator_id,
        )

        return AgentResult(
            success=True,
            reasoning_chain=reasoning,
            output={
                "decision": decision,
                "approved_amount": approved_amount,
                "adjudicator_id": adjudicator_id,
            },
        )


def _derive_priority(fraud_score: float) -> int:
    """Map fraud score to queue priority (1 = highest urgency, 5 = lowest)."""
    if fraud_score > 0.5:
        return 1
    if fraud_score < 0.15:
        return 5
    return 3


async def _upsert_review_queue(
    session: AsyncSession, claim_id: UUID, priority: int, deadline: datetime
) -> None:
    """Insert into review_queue; update priority if already present."""
    existing = await session.execute(
        select(ReviewQueueORM).where(ReviewQueueORM.claim_id == claim_id)
    )
    row = existing.scalar_one_or_none()
    if row is None:
        session.add(
            ReviewQueueORM(
                claim_id=claim_id,
                priority=priority,
                assigned_at=datetime.now(tz=timezone.utc),
                deadline=deadline,
            )
        )
    else:
        row.priority = priority
        row.deadline = deadline
    await session.flush()


async def _update_claim_status(
    session: AsyncSession, claim_id: UUID, status: str
) -> None:
    """Update the claim status field."""
    await session.execute(
        update(ClaimORM).where(ClaimORM.id == claim_id).values(status=status)
    )
    await session.flush()


def _validate_decision(decision: str, approved_amount: float | None) -> None:
    """Validate decision value and IRDAI business rules."""
    if decision not in _VALID_DECISIONS:
        raise ReviewDecisionError(
            f"Invalid decision '{decision}'. Must be one of: {sorted(_VALID_DECISIONS)}"
        )
    if decision == "APPROVED" and (approved_amount is None or approved_amount <= 0):
        raise ReviewDecisionError(
            "approved_amount must be a positive value when decision is APPROVED."
        )


async def _apply_decision(
    session: AsyncSession,
    claim_id: UUID,
    decision: str,
    approved_amount: float | None,
) -> None:
    """Apply decision to the claim record."""
    values: dict = {"status": decision}
    if decision == "APPROVED" and approved_amount is not None:
        values["approved_amount"] = approved_amount
    await session.execute(update(ClaimORM).where(ClaimORM.id == claim_id).values(**values))
    await session.flush()


async def _remove_from_queue(session: AsyncSession, claim_id: UUID) -> None:
    """Remove claim from review_queue after decision is processed."""
    await session.execute(
        delete(ReviewQueueORM).where(ReviewQueueORM.claim_id == claim_id)
    )
    await session.flush()


def _build_audit_entry(
    claim_id: UUID,
    adjudicator_id: str,
    decision: str,
    notes: str,
    approved_amount: float | None,
) -> AuditEntryORM:
    """Build an AuditEntryORM for the human decision."""
    return AuditEntryORM(
        claim_id=claim_id,
        agent_name=HumanReviewAgent.name,
        action=f"human_review.{decision.lower()}",
        actor_type=ActorType.HUMAN.value,
        actor_id=adjudicator_id,
        input_snapshot={"decision": decision, "notes": notes},
        output_snapshot={"approved_amount": approved_amount},
        reasoning_chain=[
            f"Adjudicator '{adjudicator_id}' decided {decision} at "
            f"{datetime.now(tz=timezone.utc).isoformat()}. Notes: {notes}"
        ],
    )


def _trigger_notification(
    claim_id: str, decision: str, approved_amount: float | None
) -> None:
    """Fire Celery notification task asynchronously (non-blocking fire-and-forget)."""
    try:
        from app.infra.tasks.notification_task import send_status_notification  # noqa: PLC0415

        send_status_notification.delay(
            claim_id=claim_id,
            decision=decision,
            approved_amount=approved_amount,
        )
    except Exception as exc:
        logger.warning("human_review.notification_task_failed", error=str(exc))
