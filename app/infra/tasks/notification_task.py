"""Celery task: send claim status notification to claimant."""

import structlog

from app.infra.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(name="tasks.send_claim_notification", bind=True, max_retries=3)
def send_claim_notification(  # type: ignore[misc]
    self, claim_id: str, event_type: str
) -> dict:
    """Celery task that delegates to NotificationAgent.

    Args:
        claim_id: UUID string of the claim.
        event_type: One of APPROVED, REJECTED, ESCALATED.

    Returns:
        Dict with ``status`` and ``claim_id`` keys.
    """
    import asyncio  # noqa: PLC0415

    logger.info(
        "task.send_claim_notification.start",
        claim_id=claim_id,
        event_type=event_type,
    )
    try:
        result = asyncio.run(_run_notification(claim_id, event_type))
        logger.info("task.send_claim_notification.done", claim_id=claim_id)
        return result
    except Exception as exc:
        logger.error(
            "task.send_claim_notification.error",
            claim_id=claim_id,
            error=str(exc),
        )
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc


async def _run_notification(claim_id: str, event_type: str) -> dict:
    """Async helper: run the NotificationAgent."""
    from app.agents.notification import NotificationAgent  # noqa: PLC0415
    from app.agents.base import AgentInput  # noqa: PLC0415
    from app.infra.db.session import AsyncSessionLocal  # noqa: PLC0415

    async with AsyncSessionLocal() as session:
        agent = NotificationAgent(session=session)
        result = await agent.run(
            AgentInput(claim_id=claim_id, state={"event_type": event_type})
        )
        await session.commit()
    return {"status": "ok" if result.success else "error", "claim_id": claim_id}
