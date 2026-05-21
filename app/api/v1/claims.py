"""Claims v1 API: submit claims and retrieve status."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_claim_service, get_current_user_id, get_insurer_id
from app.exceptions import ClaimNotFoundError
from app.services.claim_service import ClaimCreateRequest, ClaimService

router = APIRouter(prefix="/claims", tags=["claims"])


class ClaimResponse(BaseModel):
    """Response model for a claim record."""

    id: str
    insurer_id: str
    policy_number: str
    claimant_name: str
    claim_type: str
    status: str
    claim_amount: float
    approved_amount: float | None
    fraud_score: float | None
    reasoning_chain: list[str]
    created_at: str

    model_config = {"from_attributes": True}


class ClaimSubmitRequest(BaseModel):
    """Request body for submitting a new claim."""

    policy_number: str
    claimant_name: str
    claimant_phone: str
    claim_type: str
    claim_amount: float
    source_url: str | None = None


@router.post("", response_model=ClaimResponse, status_code=201)
async def submit_claim(
    body: ClaimSubmitRequest,
    insurer_id: str = Depends(get_insurer_id),
    submitted_by: str = Depends(get_current_user_id),
    service: ClaimService = Depends(get_claim_service),
) -> ClaimResponse:
    """Submit a new insurance claim and trigger the processing pipeline."""
    request = ClaimCreateRequest(
        insurer_id=insurer_id,
        policy_number=body.policy_number,
        claimant_name=body.claimant_name,
        claimant_phone=body.claimant_phone,
        claim_type=body.claim_type,
        claim_amount=body.claim_amount,
        submitted_by=submitted_by,
        source_url=body.source_url,
    )
    claim = await service.create_claim(request)
    return _to_claim_response(claim)


@router.get("/{claim_id}", response_model=ClaimResponse)
async def get_claim(
    claim_id: UUID,
    insurer_id: str = Depends(get_insurer_id),
    service: ClaimService = Depends(get_claim_service),
) -> ClaimResponse:
    """Retrieve a single claim by ID."""
    try:
        claim = await service.get_claim(claim_id)
    except ClaimNotFoundError:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found.")
    if claim.insurer_id != insurer_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    return _to_claim_response(claim)


@router.get("", response_model=list[ClaimResponse])
async def list_claims(
    limit: int = 50,
    offset: int = 0,
    insurer_id: str = Depends(get_insurer_id),
    service: ClaimService = Depends(get_claim_service),
) -> list[ClaimResponse]:
    """List claims for the authenticated insurer with pagination."""
    claims = await service.list_claims(insurer_id=insurer_id, limit=limit, offset=offset)
    return [_to_claim_response(c) for c in claims]


@router.get("/{claim_id}/status")
async def get_claim_status(
    claim_id: UUID,
    insurer_id: str = Depends(get_insurer_id),
    service: ClaimService = Depends(get_claim_service),
) -> dict:
    """Return the current processing status of a claim."""
    try:
        claim = await service.get_claim(claim_id)
    except ClaimNotFoundError:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found.")
    if claim.insurer_id != insurer_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    return {"claim_id": str(claim_id), "status": claim.status}


def _to_claim_response(claim: object) -> ClaimResponse:
    """Convert a ClaimORM row to a ClaimResponse."""
    return ClaimResponse(
        id=str(claim.id),  # type: ignore[attr-defined]
        insurer_id=claim.insurer_id,  # type: ignore[attr-defined]
        policy_number=claim.policy_number,  # type: ignore[attr-defined]
        claimant_name=claim.claimant_name,  # type: ignore[attr-defined]
        claim_type=claim.claim_type,  # type: ignore[attr-defined]
        status=claim.status,  # type: ignore[attr-defined]
        claim_amount=float(claim.claim_amount),  # type: ignore[attr-defined]
        approved_amount=float(claim.approved_amount) if claim.approved_amount else None,  # type: ignore[attr-defined]
        fraud_score=float(claim.fraud_score) if claim.fraud_score else None,  # type: ignore[attr-defined]
        reasoning_chain=claim.reasoning_chain or [],  # type: ignore[attr-defined]
        created_at=claim.created_at.isoformat(),  # type: ignore[attr-defined]
    )
