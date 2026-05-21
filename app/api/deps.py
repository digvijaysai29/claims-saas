"""Shared FastAPI dependencies: DB session, current user, service factories."""

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.db.session import get_db
from app.services.audit_service import AuditService
from app.services.claim_service import ClaimService
from app.services.document_service import DocumentService
from app.services.review_service import ReviewService


def get_current_user(request: Request) -> dict:
    """Extract the authenticated user payload set by JWTAuthMiddleware.

    Returns:
        Decoded JWT payload dict with ``sub``, ``insurer_id``, etc.

    Raises:
        HTTPException 401: If user is not authenticated.
    """
    user = getattr(request.state, "user", None)
    if not user or not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def get_current_user_id(user: dict = Depends(get_current_user)) -> str:
    """Return the subject (user ID) from the JWT payload."""
    return str(user.get("sub", "unknown"))


def get_insurer_id(user: dict = Depends(get_current_user)) -> str:
    """Return the insurer_id claim from the JWT payload.

    Raises:
        HTTPException 403: If insurer_id is not in the token.
    """
    insurer_id = user.get("insurer_id")
    if not insurer_id:
        raise HTTPException(status_code=403, detail="insurer_id not found in token.")
    return str(insurer_id)


async def get_claim_service(session: AsyncSession = Depends(get_db)) -> ClaimService:
    """Provide a ClaimService instance scoped to the current request session."""
    return ClaimService(session)


async def get_document_service(session: AsyncSession = Depends(get_db)) -> DocumentService:
    """Provide a DocumentService instance scoped to the current request session."""
    return DocumentService(session)


async def get_review_service(session: AsyncSession = Depends(get_db)) -> ReviewService:
    """Provide a ReviewService instance scoped to the current request session."""
    return ReviewService(session)


async def get_audit_service(session: AsyncSession = Depends(get_db)) -> AuditService:
    """Provide an AuditService instance scoped to the current request session."""
    return AuditService(session)
