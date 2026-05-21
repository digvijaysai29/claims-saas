"""JWTAuthMiddleware: validates Bearer tokens on protected API paths.

Sets ``request.state.user`` to the decoded JWT payload on success.
Returns 401 for missing or invalid tokens on protected paths.
Public paths (health check, docs) are excluded from authentication.
"""

import structlog
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import get_settings

logger = structlog.get_logger(__name__)

_PUBLIC_PATHS = frozenset({"/", "/health", "/docs", "/openapi.json", "/redoc"})
_PUBLIC_PREFIXES = ("/api/v1/auth/",)
_PROTECTED_PREFIXES = ("/api/v1/",)


class JWTAuthMiddleware(BaseHTTPMiddleware):
    """Validates JWT Bearer tokens; populates request.state.user on success."""

    async def dispatch(self, request: Request, call_next: object) -> Response:
        """Check JWT on protected paths; pass through public paths unchanged."""
        if not _is_protected(request.url.path):
            return await call_next(request)  # type: ignore[operator]

        token = _extract_bearer(request)
        if token is None:
            return JSONResponse(
                {"detail": "Missing or malformed Authorization header."},
                status_code=401,
            )

        settings = get_settings()
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
            )
            request.state.user = payload
        except JWTError as exc:
            logger.warning("auth.jwt_invalid", error=str(exc), path=request.url.path)
            return JSONResponse({"detail": "Invalid or expired token."}, status_code=401)

        return await call_next(request)  # type: ignore[operator]


def _is_protected(path: str) -> bool:
    """Return True if path requires authentication."""
    if path in _PUBLIC_PATHS:
        return False
    if any(path.startswith(prefix) for prefix in _PUBLIC_PREFIXES):
        return False
    return any(path.startswith(prefix) for prefix in _PROTECTED_PREFIXES)


def _extract_bearer(request: Request) -> str | None:
    """Extract Bearer token value from Authorization header."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return None
