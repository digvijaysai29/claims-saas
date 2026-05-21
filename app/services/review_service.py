"""ReviewService: orchestrates the human review queue and adjudicator decisions."""

from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.human_review import HumanReviewAgent
from app.exceptions import ClaimNotFoundError
from app.infra.db.models import ReviewQueueORM

logger = structlog.get_logger(__name__)


class ReviewService:
    """Manages the adjudicator review queue and processes claim decisions."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with injected async session."""
        self._session = session
        self._agent = HumanReviewAgent(session)

    async def list_queue(
        self,
        assigned_to: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ReviewQueueORM]:
        """List claims pending review, sorted by priority (1 = most urgent).

        Args:
            assigned_to: Filter by assigned adjudicator ID (optional).
            limit: Page size (max 100).
            offset: Pagination offset.

        Returns:
            List of ReviewQueueORM ordered by priority asc, assigned_at asc.
        """
        effective_limit = min(limit, 100)
        stmt = (
            select(ReviewQueueORM)
            .order_by(ReviewQueueORM.priority.asc(), ReviewQueueORM.assigned_at.asc())
            .limit(effective_limit)
            .offset(offset)
        )
        if assigned_to:
            stmt = stmt.where(ReviewQueueORM.assigned_to == assigned_to)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def assign_claim(self, claim_id: UUID, adjudicator_id: str) -> ReviewQueueORM:
        """Assign a queued claim to a specific adjudicator.

        Args:
            claim_id: UUID of the claim to assign.
            adjudicator_id: ID of the adjudicator.

        Returns:
            Updated ReviewQueueORM row.

        Raises:
            ClaimNotFoundError: If the claim is not in the review queue.
        """
        result = await self._session.execute(
            select(ReviewQueueORM).where(ReviewQueueORM.claim_id == claim_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise ClaimNotFoundError(f"Claim {claim_id} is not in the review queue.")
        row.assigned_to = adjudicator_id
        await self._session.flush()
        logger.info(
            "review_service.assigned",
            claim_id=str(claim_id),
            adjudicator_id=adjudicator_id,
        )
        return row

    async def submit_decision(
        self,
        claim_id: str,
        adjudicator_id: str,
        decision: str,
        notes: str,
        approved_amount: float | None = None,
    ) -> dict:
        """Submit an adjudicator decision for a claim.

        Delegates to HumanReviewAgent.process_decision() — the ONLY code path
        authorised to set claim status to APPROVED or REJECTED.

        Args:
            claim_id: UUID string of the claim.
            adjudicator_id: ID of the adjudicator making the decision.
            decision: APPROVED, REJECTED, or ESCALATED.
            notes: Adjudicator notes (stored in audit log).
            approved_amount: Approved payout (required for APPROVED decision).

        Returns:
            Dict with decision, approved_amount, adjudicator_id.
        """
        result = await self._agent.process_decision(
            claim_id=claim_id,
            adjudicator_id=adjudicator_id,
            decision=decision,
            notes=notes,
            approved_amount=approved_amount,
        )
        logger.info(
            "review_service.decision_submitted",
            claim_id=claim_id,
            decision=decision,
            adjudicator_id=adjudicator_id,
        )
        return result.output
