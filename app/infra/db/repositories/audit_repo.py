"""INSERT-only repository for the immutable audit_entries table.

IRDAI compliance: update() and delete() raise NotImplementedError unconditionally.
"""

from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.db.models import AuditEntryORM

logger = structlog.get_logger(__name__)


class AuditRepository:
    """INSERT-only data-access layer for ``audit_entries``.

    The audit log is immutable by design.  Calling ``update()`` or
    ``delete()`` raises :class:`NotImplementedError` to enforce this at
    the Python level in addition to DB-level constraints.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with an injected async session."""
        self._session = session

    async def insert(self, entry: AuditEntryORM) -> AuditEntryORM:
        """Insert a new audit entry.  This is the ONLY mutation allowed."""
        self._session.add(entry)
        await self._session.flush()
        logger.info(
            "audit.inserted",
            audit_id=str(entry.id),
            claim_id=str(entry.claim_id),
            agent=entry.agent_name,
        )
        return entry

    def update(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        """Forbidden — the audit log is immutable. IRDAI compliance."""
        raise NotImplementedError("Audit log is immutable. IRDAI compliance.")

    def delete(self, *args: object, **kwargs: object) -> None:  # type: ignore[override]
        """Forbidden — the audit log is immutable. IRDAI compliance."""
        raise NotImplementedError("Audit log is immutable. IRDAI compliance.")

    async def query(
        self,
        claim_id: UUID | None = None,
        agent_name: str | None = None,
        limit: int = 100,
    ) -> list[AuditEntryORM]:
        """Query audit entries with optional filters."""
        stmt = select(AuditEntryORM).order_by(AuditEntryORM.created_at.desc()).limit(limit)
        if claim_id is not None:
            stmt = stmt.where(AuditEntryORM.claim_id == claim_id)
        if agent_name is not None:
            stmt = stmt.where(AuditEntryORM.agent_name == agent_name)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def export_for_claim(self, claim_id: UUID) -> list[AuditEntryORM]:
        """Return all audit entries for a claim ordered chronologically (IRDAI export)."""
        result = await self._session.execute(
            select(AuditEntryORM)
            .where(AuditEntryORM.claim_id == claim_id)
            .order_by(AuditEntryORM.created_at.asc())
        )
        return list(result.scalars().all())
