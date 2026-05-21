"""Celery task: run the full LangGraph claims pipeline for a claim."""

import structlog

from app.infra.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(name="tasks.run_claim_pipeline", bind=True, max_retries=3)
def run_claim_pipeline(  # type: ignore[misc]
    self, claim_id: str, source_url: str | None = None
) -> dict:
    """Run the complete agent pipeline: ingestion → extraction → fraud → recommendation → queue.

    Args:
        claim_id: UUID string of the claim to process.
        source_url: Optional public URL to download the document from (bypasses S3).

    Returns:
        Dict with ``claim_id``, ``status``, and ``fraud_score``.
    """
    import asyncio  # noqa: PLC0415

    logger.info("task.run_claim_pipeline.start", claim_id=claim_id, has_url=bool(source_url))
    try:
        result = asyncio.run(_run_pipeline(claim_id, source_url))
        logger.info("task.run_claim_pipeline.done", claim_id=claim_id, status=result.get("status"))
        return result
    except Exception as exc:
        logger.error("task.run_claim_pipeline.error", claim_id=claim_id, error=str(exc))
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc


async def _run_pipeline(claim_id: str, source_url: str | None) -> dict:
    """Async helper: build session and invoke the LangGraph orchestrator."""
    from app.agents.orchestrator import run_claim_pipeline as _orchestrate  # noqa: PLC0415
    from app.infra.db.session import AsyncSessionLocal  # noqa: PLC0415

    async with AsyncSessionLocal() as session:
        final_state = await _orchestrate(claim_id, session, source_url=source_url)
        await session.commit()

    return {
        "claim_id": claim_id,
        "status": final_state.get("status"),
        "fraud_score": final_state.get("fraud_score"),
    }


# Aliases for backward compatibility
process_claim_pipeline = run_claim_pipeline
ingest_claim_documents = run_claim_pipeline
