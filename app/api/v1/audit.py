"""Audit v1 API: query the IRDAI-compliant immutable audit log."""

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_audit_service
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditEntryResponse(BaseModel):
    """Response model for an audit log entry."""

    id: str
    claim_id: str
    agent_name: str
    action: str
    actor_id: str
    actor_type: str
    reasoning_chain: list[str]
    input_snapshot: dict
    output_snapshot: dict
    created_at: str

    model_config = {"from_attributes": True}


@router.get("", response_model=list[AuditEntryResponse])
async def query_audit_log(
    claim_id: UUID | None = None,
    agent_name: str | None = None,
    limit: int = 100,
    service: AuditService = Depends(get_audit_service),
) -> list[AuditEntryResponse]:
    """Query audit entries with optional filters.

    Filters:
        claim_id: Filter by specific claim UUID.
        agent_name: Filter by agent name (e.g. FraudScoringAgent).
        limit: Maximum results (default 100, max 500).
    """
    effective_limit = min(limit, 500)
    entries = await service.query(
        claim_id=claim_id, agent_name=agent_name, limit=effective_limit
    )
    return [_to_audit_response(e) for e in entries]


@router.get("/{claim_id}/export", response_model=list[AuditEntryResponse])
async def export_claim_audit(
    claim_id: UUID,
    service: AuditService = Depends(get_audit_service),
) -> list[AuditEntryResponse]:
    """Export the full audit trail for a claim in chronological order.

    Used for IRDAI compliance audits and adjudicator review packs.
    """
    entries = await service.export_for_claim(claim_id)
    return [_to_audit_response(e) for e in entries]


def _to_audit_response(entry: object) -> AuditEntryResponse:
    """Convert AuditEntryORM to AuditEntryResponse."""
    return AuditEntryResponse(
        id=str(entry.id),  # type: ignore[attr-defined]
        claim_id=str(entry.claim_id),  # type: ignore[attr-defined]
        agent_name=entry.agent_name,  # type: ignore[attr-defined]
        action=entry.action,  # type: ignore[attr-defined]
        actor_id=entry.actor_id,  # type: ignore[attr-defined]
        actor_type=entry.actor_type,  # type: ignore[attr-defined]
        reasoning_chain=entry.reasoning_chain or [],  # type: ignore[attr-defined]
        input_snapshot=entry.input_snapshot or {},  # type: ignore[attr-defined]
        output_snapshot=entry.output_snapshot or {},  # type: ignore[attr-defined]
        created_at=entry.created_at.isoformat(),  # type: ignore[attr-defined]
    )
