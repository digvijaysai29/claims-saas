"""Celery application factory wired to Redis broker."""

from celery import Celery

from app.config import get_settings


def create_celery_app() -> Celery:
    """Create and configure the Celery application instance."""
    settings = get_settings()
    app = Celery(
        "claims_saas",
        broker=settings.REDIS_URL,
        backend=settings.REDIS_URL,
    )
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        task_routes={
            "tasks.run_claim_pipeline": {"queue": "claims_pipeline"},
            "tasks.send_claim_notification": {"queue": "notifications"},
        },
    )
    app.conf.include = [
        "app.infra.tasks.ingest_task",
        "app.infra.tasks.notification_task",
    ]
    return app


celery_app: Celery = create_celery_app()
