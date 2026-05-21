"""Repository for policy lookup including pgvector similarity search."""

from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import PolicyNotFoundError
from app.infra.db.models import PolicyORM

logger = structlog.get_logger(__name__)


class PolicyRepository:
    """Data-access layer for the ``policies`` table."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialise with an injected async session."""
        self._session = session

    async def get_by_policy_number(self, policy_number: str) -> PolicyORM:
        """Fetch a policy by its unique policy number."""
        result = await self._session.execute(
            select(PolicyORM).where(PolicyORM.policy_number == policy_number)
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise PolicyNotFoundError(f"Policy '{policy_number}' not found.")
        return row

    async def get_by_id(self, policy_id: UUID) -> PolicyORM:
        """Fetch a policy by primary key."""
        result = await self._session.execute(
            select(PolicyORM).where(PolicyORM.id == policy_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise PolicyNotFoundError(f"Policy with ID {policy_id} not found.")
        return row

    async def similarity_search(
        self, embedding: list[float], limit: int = 3
    ) -> list[PolicyORM]:
        """Return the top-N policies by cosine similarity to a query embedding.

        Falls back to an empty list if pgvector is not available (e.g. test SQLite).
        """
        try:
            from sqlalchemy import text  # noqa: PLC0415

            sql = text(
                "SELECT id FROM policies "
                "ORDER BY claim_embedding <=> CAST(:emb AS vector) "
                "LIMIT :lim"
            )
            result = await self._session.execute(
                sql, {"emb": str(embedding), "lim": limit}
            )
            ids = [row[0] for row in result.fetchall()]
            policies = []
            for pid in ids:
                policies.append(await self.get_by_id(pid))
            return policies
        except Exception as exc:
            logger.warning("policy.similarity_search_failed", error=str(exc))
            return []
