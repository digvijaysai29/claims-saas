"""AuditService: read interface for the INSERT-only audit log.

Writes are performed only by agents via AuditRepository.insert().
This service provides query and export operations for the API layer.
"""

from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.db.models import AuditEntryORM
from app.infra.db.repositories.audit_repo import AuditRepository

logger = structlog.get_logger(__name__)


class AuditService:
    """Orchestrates audit log queries for API endpoints and compliance exports."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with injected async session."""
        self._repo = AuditRepository(session)

    async def query(
        self,
        claim_id: UUID | None = None,
        agent_name: str | None = None,
        limit: int = 100,
    ) -> list[AuditEntryORM]:
        """Query audit entries with optional filters.

        Args:
            claim_id: Filter by claim UUID.
            agent_name: Filter by agent name.
            limit: Maximum number of results (default 100).

        Returns:
            List of AuditEntryORM ordered by created_at descending.
        """
        logger.info(
            "audit_service.query",
            claim_id=str(claim_id) if claim_id else None,
            agent_name=agent_name,
            limit=limit,
        )
        return await self._repo.query(claim_id=claim_id, agent_name=agent_name, limit=limit)

    async def export_for_claim(self, claim_id: UUID) -> list[AuditEntryORM]:
        """Export all audit entries for a claim in chronological order.

        Used for IRDAI compliance audits and adjudicator review packs.

        Args:
            claim_id: UUID of the claim to export.

        Returns:
            All audit entries for the claim, oldest first.
        """
        logger.info("audit_service.export", claim_id=str(claim_id))
        return await self._repo.export_for_claim(claim_id)
