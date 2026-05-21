"""ClaimService: orchestrates claim creation, retrieval, and pipeline dispatch.

All mutations run inside a DB transaction.  Pipeline is dispatched via Celery
so the HTTP response returns immediately after persisting the claim.
"""

from uuid import UUID

import structlog
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ClaimNotFoundError
from app.infra.db.models import ClaimORM
from app.infra.db.repositories.claim_repo import ClaimRepository

logger = structlog.get_logger(__name__)


class ClaimCreateRequest(BaseModel):
    """Input model for creating a new claim."""

    insurer_id: str
    policy_number: str
    claimant_name: str
    claimant_phone: str
    claim_type: str
    claim_amount: float
    submitted_by: str
    source_url: str | None = None


class ClaimService:
    """Orchestrates claim creation, retrieval, and pipeline dispatch."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with injected async session."""
        self._repo = ClaimRepository(session)
        self._session = session

    async def create_claim(self, request: ClaimCreateRequest) -> ClaimORM:
        """Create a new claim record and dispatch the processing pipeline.

        Args:
            request: Validated claim creation payload.

        Returns:
            Persisted ClaimORM with generated UUID.
        """
        claim = ClaimORM(
            insurer_id=request.insurer_id,
            policy_number=request.policy_number,
            claimant_name=request.claimant_name,
            claimant_phone=request.claimant_phone,
            claim_type=request.claim_type,
            claim_amount=request.claim_amount,
            submitted_by=request.submitted_by,
            status="SUBMITTED",
        )
        async with self._session.begin():
            created = await self._repo.create(claim)

        logger.info("claim_service.created", claim_id=str(created.id))
        _dispatch_pipeline(str(created.id), source_url=request.source_url)
        return created

    async def get_claim(self, claim_id: UUID) -> ClaimORM:
        """Retrieve a claim by primary key.

        Args:
            claim_id: UUID of the claim.

        Returns:
            ClaimORM row.

        Raises:
            ClaimNotFoundError: If the claim does not exist.
        """
        return await self._repo.get_by_id(claim_id)

    async def list_claims(
        self, insurer_id: str, limit: int = 50, offset: int = 0
    ) -> list[ClaimORM]:
        """List claims for a given insurer with pagination.

        Args:
            insurer_id: Insurer identifier to filter by.
            limit: Page size (max 100).
            offset: Pagination offset.

        Returns:
            List of ClaimORM ordered by created_at descending.
        """
        effective_limit = min(limit, 100)
        return await self._repo.list_by_insurer(insurer_id, effective_limit, offset)

    async def get_status(self, claim_id: UUID) -> str:
        """Return the current processing status of a claim.

        Args:
            claim_id: UUID of the claim.

        Returns:
            Status string (e.g. SUBMITTED, PENDING_REVIEW, APPROVED).

        Raises:
            ClaimNotFoundError: If the claim does not exist.
        """
        claim = await self._repo.get_by_id(claim_id)
        return claim.status


def _dispatch_pipeline(claim_id: str, source_url: str | None = None) -> None:
    """Fire the full Celery pipeline task (non-blocking fire-and-forget)."""
    try:
        from app.infra.tasks.ingest_task import run_claim_pipeline  # noqa: PLC0415

        run_claim_pipeline.delay(claim_id=claim_id, source_url=source_url)
        logger.info("claim_service.pipeline_dispatched", claim_id=claim_id)
    except Exception as exc:
        logger.error("claim_service.dispatch_failed", claim_id=claim_id, error=str(exc))
