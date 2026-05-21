"""Base agent types: AgentInput, AgentResult, and BaseAgent ABC.

Every agent MUST:
- Emit structured log events at start, end, and on error.
- Write an AuditEntry to the audit log on every invocation (even failures).
- Include a reasoning_chain in its output.
"""

from abc import ABC, abstractmethod
from uuid import UUID

import structlog
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.audit import ActorType, AuditEntry
from app.infra.db.models import AuditEntryORM
from app.infra.db.repositories.audit_repo import AuditRepository

logger = structlog.get_logger(__name__)


class AgentInput(BaseModel):
    """Standard input envelope for every agent."""

    claim_id: str
    state: dict


class AgentResult(BaseModel):
    """Standard output envelope for every agent."""

    success: bool
    reasoning_chain: list[str]
    output: dict
    error: str | None = None


class BaseAgent(ABC):
    """Abstract base class for all claims processing agents.

    Subclasses MUST define ``name`` as a class-level constant and implement
    ``_execute()``.  The ``run()`` method is final — it wraps ``_execute()``
    with audit logging and error handling.
    """

    name: str = "BaseAgent"

    def __init__(self, session: AsyncSession) -> None:
        """Inject the DB session for audit writes."""
        self._session = session
        self._audit_repo = AuditRepository(session)

    async def run(self, agent_input: AgentInput) -> AgentResult:
        """Execute the agent, writing an AuditEntry regardless of success/failure."""
        log = logger.bind(agent=self.name, claim_id=agent_input.claim_id)
        log.info("agent.start")
        result: AgentResult | None = None
        try:
            result = await self._execute(agent_input)
            log.info("agent.done", success=result.success)
            return result
        except Exception as exc:
            log.error("agent.error", error=str(exc))
            result = AgentResult(
                success=False,
                reasoning_chain=[f"[{self.name}:ERROR] {exc}"],
                output={},
                error=str(exc),
            )
            return result
        finally:
            await self._write_audit(agent_input, result)

    async def _write_audit(
        self, agent_input: AgentInput, result: AgentResult | None
    ) -> None:
        """Write an AuditEntry — called even on failure."""
        try:
            entry = AuditEntryORM(
                claim_id=UUID(agent_input.claim_id),
                agent_name=self.name,
                action=f"{self.name}.run",
                actor_type=ActorType.AGENT.value,
                input_snapshot={"state_keys": list(agent_input.state.keys())},
                output_snapshot=result.output if result else {},
                reasoning_chain=result.reasoning_chain if result else [],
            )
            await self._audit_repo.insert(entry)
            await self._session.flush()
        except Exception as audit_exc:
            logger.error("agent.audit_write_failed", agent=self.name, error=str(audit_exc))

    @abstractmethod
    async def _execute(self, agent_input: AgentInput) -> AgentResult:
        """Subclasses implement all agent logic here."""
