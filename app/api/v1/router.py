"""v1 API router: mounts all sub-routers under /api/v1."""

from fastapi import APIRouter

from app.api.v1 import audit, auth, claims, documents, review

router = APIRouter()

router.include_router(auth.router)
router.include_router(claims.router)
router.include_router(review.router)
router.include_router(documents.router)
router.include_router(audit.router)
