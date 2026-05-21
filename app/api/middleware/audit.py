"""IRDAIAuditMiddleware: logs every HTTP request touching claim data.

Every request on an audited path is structured-logged with method, path,
status_code, actor_id, and elapsed_ms.  This is IRDAI mandatory.
"""

import time

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = structlog.get_logger(__name__)

_AUDITED_PATH_PREFIXES = (
    "/api/v1/claims",
    "/api/v1/review",
    "/api/v1/documents",
    "/api/v1/audit",
)


class IRDAIAuditMiddleware(BaseHTTPMiddleware):
    """Middleware that emits a structured audit log event for every request on claim paths."""

    async def dispatch(self, request: Request, call_next: object) -> Response:
        """Process request; log to structured audit stream if path is audited."""
        should_audit = any(
            request.url.path.startswith(prefix) for prefix in _AUDITED_PATH_PREFIXES
        )
        start = time.monotonic()
        response: Response = await call_next(request)  # type: ignore[operator]
        elapsed_ms = int((time.monotonic() - start) * 1000)

        if should_audit:
            actor_id = _extract_actor(request)
            logger.info(
                "irdai.http_audit",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                actor_id=actor_id,
                elapsed_ms=elapsed_ms,
            )

        return response


def _extract_actor(request: Request) -> str:
    """Extract actor ID from JWT state set by JWTAuthMiddleware (fallback: anonymous)."""
    user = getattr(request.state, "user", None)
    if user and isinstance(user, dict):
        return user.get("sub", "anonymous")
    return "anonymous"
