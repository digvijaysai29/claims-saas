"""Review v1 API: human adjudicator queue and decision endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_current_user_id, get_review_service
from app.exceptions import ClaimNotFoundError, ReviewDecisionError
from app.services.review_service import ReviewService

router = APIRouter(prefix="/review", tags=["review"])


class QueueItemResponse(BaseModel):
    """Response model for a review queue entry."""

    id: str
    claim_id: str
    assigned_to: str | None
    priority: int
    assigned_at: str | None
    deadline: str | None

    model_config = {"from_attributes": True}


class DecisionRequest(BaseModel):
    """Request body for submitting an adjudicator decision."""

    decision: str
    notes: str
    approved_amount: float | None = None


@router.get("/queue", response_model=list[QueueItemResponse])
async def list_review_queue(
    limit: int = 50,
    offset: int = 0,
    assigned_to: str | None = None,
    service: ReviewService = Depends(get_review_service),
) -> list[QueueItemResponse]:
    """List claims pending human review, ordered by priority (1 = most urgent)."""
    items = await service.list_queue(assigned_to=assigned_to, limit=limit, offset=offset)
    return [_to_queue_response(item) for item in items]


@router.post("/queue/{claim_id}/assign")
async def assign_claim(
    claim_id: UUID,
    adjudicator_id: str = Depends(get_current_user_id),
    service: ReviewService = Depends(get_review_service),
) -> dict:
    """Assign a queued claim to the requesting adjudicator."""
    try:
        row = await service.assign_claim(claim_id, adjudicator_id)
    except ClaimNotFoundError:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not in review queue.")
    return {"claim_id": str(claim_id), "assigned_to": row.assigned_to}


@router.post("/queue/{claim_id}/decision")
async def submit_decision(
    claim_id: UUID,
    body: DecisionRequest,
    adjudicator_id: str = Depends(get_current_user_id),
    service: ReviewService = Depends(get_review_service),
) -> dict:
    """Submit a final adjudicator decision (APPROVED, REJECTED, or ESCALATED).

    This is the only endpoint authorised to approve or reject a claim.
    The underlying HumanReviewAgent enforces IRDAI rules.
    """
    try:
        result = await service.submit_decision(
            claim_id=str(claim_id),
            adjudicator_id=adjudicator_id,
            decision=body.decision,
            notes=body.notes,
            approved_amount=body.approved_amount,
        )
    except ReviewDecisionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except ClaimNotFoundError:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found.")
    return result


def _to_queue_response(item: object) -> QueueItemResponse:
    """Convert ReviewQueueORM to QueueItemResponse."""
    return QueueItemResponse(
        id=str(item.id),  # type: ignore[attr-defined]
        claim_id=str(item.claim_id),  # type: ignore[attr-defined]
        assigned_to=item.assigned_to,  # type: ignore[attr-defined]
        priority=item.priority,  # type: ignore[attr-defined]
        assigned_at=item.assigned_at.isoformat() if item.assigned_at else None,  # type: ignore[attr-defined]
        deadline=item.deadline.isoformat() if item.deadline else None,  # type: ignore[attr-defined]
    )
