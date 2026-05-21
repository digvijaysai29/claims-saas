"""Repository for claim CRUD and status transitions."""

from uuid import UUID

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ClaimNotFoundError
from app.infra.db.models import ClaimORM

logger = structlog.get_logger(__name__)


class ClaimRepository:
    """Data-access layer for the ``claims`` table."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with an injected async session."""
        self._session = session

    async def create(self, claim: ClaimORM) -> ClaimORM:
        """Persist a new claim row and return it with the generated PK."""
        self._session.add(claim)
        await self._session.flush()
        logger.info("claim.created", claim_id=str(claim.id))
        return claim

    async def get_by_id(self, claim_id: UUID) -> ClaimORM:
        """Fetch a claim by primary key; raises ClaimNotFoundError if missing."""
        result = await self._session.execute(
            select(ClaimORM).where(ClaimORM.id == claim_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise ClaimNotFoundError(f"Claim {claim_id} not found.")
        return row

    async def list_by_insurer(
        self, insurer_id: str, limit: int = 50, offset: int = 0
    ) -> list[ClaimORM]:
        """List claims for a given insurer with pagination."""
        result = await self._session.execute(
            select(ClaimORM)
            .where(ClaimORM.insurer_id == insurer_id)
            .order_by(ClaimORM.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update_status(self, claim_id: UUID, new_status: str) -> ClaimORM:
        """Update claim status; raises ClaimNotFoundError if missing."""
        await self._session.execute(
            update(ClaimORM)
            .where(ClaimORM.id == claim_id)
            .values(status=new_status)
        )
        logger.info("claim.status_updated", claim_id=str(claim_id), new_status=new_status)
        return await self.get_by_id(claim_id)

    async def update_fraud_score(
        self, claim_id: UUID, fraud_score: float, reasoning_chain: list[str]
    ) -> ClaimORM:
        """Persist fraud score and append reasoning chain entries."""
        row = await self.get_by_id(claim_id)
        updated_chain = (row.reasoning_chain or []) + reasoning_chain
        await self._session.execute(
            update(ClaimORM)
            .where(ClaimORM.id == claim_id)
            .values(fraud_score=fraud_score, reasoning_chain=updated_chain)
        )
        return await self.get_by_id(claim_id)

    async def update_approved_amount(
        self, claim_id: UUID, approved_amount: float
    ) -> ClaimORM:
        """Set the approved_amount field on a claim."""
        await self._session.execute(
            update(ClaimORM)
            .where(ClaimORM.id == claim_id)
            .values(approved_amount=approved_amount)
        )
        return await self.get_by_id(claim_id)
