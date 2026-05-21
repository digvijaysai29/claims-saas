"""FastAPI application factory for the Claims SaaS backend.

Registers all middleware in correct order (audit wraps auth wraps everything),
mounts the v1 router, and configures structured logging on startup.
"""

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware.audit import IRDAIAuditMiddleware
from app.api.middleware.auth import JWTAuthMiddleware
from app.api.v1.router import router as v1_router
from app.config import get_settings


def _configure_structlog() -> None:
    """Wire structlog with JSON renderer for production-grade log output."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(20),  # INFO+
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def create_app() -> FastAPI:
    """Build and configure the FastAPI application.

    Returns:
        Configured FastAPI instance ready to be served.
    """
    settings = get_settings()

    _configure_structlog()

    app = FastAPI(
        title="Claims SaaS API",
        description=(
            "IRDAI-compliant insurance claims automation SaaS for the Indian market."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        redirect_slashes=False,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    # Restricted to localhost:3000 in dev; override CORS_ORIGINS env var for prod.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Auth middleware (sets request.state.user) ──────────────────────────
    app.add_middleware(JWTAuthMiddleware)

    # ── IRDAI audit middleware (runs after auth so actor_id is available) ──
    app.add_middleware(IRDAIAuditMiddleware)

    # ── API routes ─────────────────────────────────────────────────────────
    app.include_router(v1_router, prefix="/api/v1")

    # ── Health check (unauthenticated; excluded from audit paths) ──────────
    @app.get("/health", tags=["ops"])
    async def health() -> dict:
        """Return service liveness status."""
        return {"status": "ok"}

    log = structlog.get_logger(__name__)
    log.info(
        "app.created",
        max_claim_auto_approve=settings.MAX_CLAIM_AMOUNT_AUTO_APPROVE,
        data_retention_years=settings.DATA_RETENTION_YEARS,
    )

    return app


app = create_app()
